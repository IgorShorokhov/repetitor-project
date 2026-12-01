"""Extensive real headless Google Chrome E2E tests covering all student and teacher user journeys."""

import json
from pathlib import Path
import tempfile
import threading
import unittest

from backend.app import create_server
from backend.config import Config
from backend.db.seed import seed_demo_data
from tests.cdp_browser import CDPBrowser, CHROME_PATH
from tests.test_assistant import _start_mock_llm_server


TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\xf8\x0f\x00"
    b"\x01\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)
VALID_PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


@unittest.skipUnless(Path(CHROME_PATH).exists(), "Google Chrome binary is required for browser UI E2E tests")
class BrowserUIE2ETestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        storage = Path(self.tmp_dir.name) / "storage"
        self.config = Config(
            base_dir=Path(__file__).resolve().parent.parent,
            frontend_dir=Path(__file__).resolve().parent.parent / "frontend",
            storage_dir=storage,
            db_path=storage / "ui_test.db",
            archives_dir=storage / "uploads" / "archives",
            submissions_dir=storage / "uploads" / "submissions",
            host="127.0.0.1",
            port=0,
            max_upload_bytes=10 * 1024 * 1024,
        )
        seed_demo_data(self.config, force=True)
        self.server, _ = create_server(self.config)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmp_dir.cleanup()

    def _assert_clean_browser(self, browser: CDPBrowser) -> None:
        self.assertEqual(browser.page_errors, [], f"Uncaught JS exceptions: {browser.page_errors}")
        self.assertEqual(browser.console_errors, [], f"Console errors: {browser.console_errors}")
        self.assertFalse(
            browser.eval("document.documentElement.scrollWidth > window.innerWidth"),
            "Horizontal overflow detected",
        )

    def test_01_role_gate_and_role_switching(self) -> None:
        with CDPBrowser() as browser:
            browser.navigate(self.base_url)
            browser.wait_for("document.querySelector('#enter-student-btn')")
            self.assertIn("Ученик", browser.eval("document.body.innerText"))
            self.assertIn("Преподаватель", browser.eval("document.body.innerText"))

            browser.set_value("#gate-student-name", "Дарья Орлова")
            browser.click("#enter-student-btn")
            browser.wait_for("document.querySelector('.role-pill-value')")
            self.assertEqual(browser.eval("document.querySelector('.role-pill-value').textContent"), "Ученик: Дарья Орлова")

            # Switch to teacher and back to role gate
            browser.click("#switch-role-btn")
            browser.wait_for("document.querySelector('#enter-teacher-btn')")
            browser.click("#enter-teacher-btn")
            browser.wait_for("document.querySelector('.role-pill-value')")
            self.assertEqual(browser.eval("document.querySelector('.role-pill-value').textContent"), "Преподаватель")
            self._assert_clean_browser(browser)

    def test_02_sidebar_toggle_desktop_and_mobile(self) -> None:
        with CDPBrowser() as browser:
            browser.navigate(self.base_url)
            browser.click("#enter-student-btn")
            browser.wait_for("document.querySelector('[data-open-lesson]')")

            # Desktop collapse/expand toggle must not crash or lose view
            browser.click("#sidebar-toggle-btn")
            self.assertTrue(browser.eval("document.querySelector('#app-shell').classList.contains('is-collapsed')"))
            self.assertIsNotNone(browser.eval("document.querySelector('[data-open-lesson]')"))
            browser.click("#sidebar-toggle-btn")
            self.assertFalse(browser.eval("document.querySelector('#app-shell').classList.contains('is-collapsed')"))

            # Mobile drawer open & backdrop close
            browser.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
            browser.click("#sidebar-toggle-btn")
            self.assertTrue(browser.eval("document.querySelector('#app-sidebar').classList.contains('is-open')"))
            self._assert_clean_browser(browser)
            browser.click("#sidebar-backdrop")
            self.assertFalse(browser.eval("document.querySelector('#app-sidebar').classList.contains('is-open')"))
            browser.send("Emulation.clearDeviceMetricsOverride")
            self._assert_clean_browser(browser)

    def test_03_student_lessons_only_and_card_drilldown(self) -> None:
        with CDPBrowser() as browser:
            browser.navigate(self.base_url)
            browser.click("#enter-student-btn")
            browser.wait_for("document.querySelector('[data-open-lesson]')")

            # Only ONE current lesson card (no past/finished clutter, no overview)
            self.assertEqual(browser.eval("document.querySelector('.topbar h1').textContent"), "Занятие")
            self.assertIsNone(browser.eval("document.querySelector('.stat-strip')"))
            self.assertEqual(browser.eval("document.querySelectorAll('[data-open-lesson]').length"), 1)
            self.assertIsNotNone(browser.eval("document.querySelector('#goto-archive-btn')"))

            # Click current lesson card -> drill into detail
            browser.click("[data-open-lesson]")
            browser.wait_for("document.querySelector('#lesson-back-btn')")
            detail_text = browser.eval("document.body.innerText")
            self.assertIn("Подключиться к Телемосту", detail_text)
            href = browser.eval("document.querySelector('a.btn-primary').getAttribute('href')")
            self.assertIn("telemost.yandex.ru", href)

            browser.click("#lesson-back-btn")
            browser.wait_for("document.querySelector('[data-open-lesson]')")

            # Bottom "Перейти в архив" button opens Архив
            browser.click("#goto-archive-btn")
            browser.wait_for("document.querySelector('[data-open-archive]')")
            self.assertEqual(browser.eval("document.querySelector('.topbar h1').textContent"), "Архив")
            self._assert_clean_browser(browser)

    def test_04_student_archives_filter_search_and_inline_pdf(self) -> None:
        with CDPBrowser() as browser:
            browser.navigate(self.base_url)
            browser.click("#enter-student-btn")
            browser.wait_for("document.querySelector('[data-nav-tab=\"archives\"]')")
            browser.click('[data-nav-tab="archives"]')
            browser.wait_for("document.querySelector('[data-open-archive]')")

            initial_count = browser.eval("document.querySelectorAll('[data-open-archive]').length")
            self.assertEqual(initial_count, 4)

            # Filter by subject
            browser.click('[data-subj="Физика (ЕГЭ)"]')
            self.assertEqual(browser.eval("document.querySelectorAll('[data-open-archive]').length"), 1)
            browser.click('[data-subj="Все"]')

            # Search query + empty state
            browser.set_value("#archive-search", "Логарифм")
            self.assertEqual(browser.eval("document.querySelectorAll('[data-open-archive]').length"), 1)
            browser.set_value("#archive-search", "несуществующий_запрос")
            self.assertIn("не найдено", browser.eval("document.body.innerText"))
            browser.set_value("#archive-search", "")

            # Open PDF card detail -> inline iframe
            browser.click("[data-open-archive]")
            browser.wait_for("document.querySelector('.pdf-inline-frame')")
            self.assertIn("Скачать PDF", browser.eval("document.body.innerText"))
            browser.click("#archive-back-btn")
            browser.wait_for("document.querySelector('[data-open-archive]')")
            self._assert_clean_browser(browser)

    def test_05_student_homeworks_cards_no_markdown_photo_and_pdf_upload(self) -> None:
        photo_file = Path(self.tmp_dir.name) / "notebook_photo.png"
        photo_file.write_bytes(TINY_PNG)
        pdf_file = Path(self.tmp_dir.name) / "notebook_scan.pdf"
        pdf_file.write_bytes(VALID_PDF)

        with CDPBrowser() as browser:
            browser.navigate(self.base_url)
            browser.set_value("#gate-student-name", "Мария Тестова")
            browser.click("#enter-student-btn")
            browser.wait_for("document.querySelector('[data-nav-tab=\"homeworks\"]')")
            browser.click('[data-nav-tab="homeworks"]')
            browser.wait_for("document.querySelector('[data-open-hw]')")

            # Cards must only show number + title + compact status
            card_text = browser.eval("document.querySelector('[data-open-hw]').innerText")
            self.assertIn("ДЗ №14", card_text)
            self.assertNotIn("Опора на конспект", card_text)

            # Switch to Не актуальные and back
            browser.click('[data-hw-tab="past"]')
            self.assertEqual(browser.eval("document.querySelectorAll('[data-open-hw]').length"), 2)
            browser.click('[data-hw-tab="actual"]')
            self.assertEqual(browser.eval("document.querySelectorAll('[data-open-hw]').length"), 2)

            # Drill down into ДЗ №14
            browser.click("[data-open-hw]")
            browser.wait_for("document.querySelector('#hw-detail-submit-form')")

            # Confirm NO markdown editor / text answer input exists for student
            self.assertIsNone(browser.eval("document.querySelector('#hw-md-input')"))
            self.assertIsNone(browser.eval("document.querySelector('textarea[name=\"answer_text\"]')"))

            # Attach photo + PDF and submit
            browser.set_files("#hw-files-input", [photo_file, pdf_file])
            browser.click("#hw-submit-btn")
            browser.wait_for("document.querySelector('.feedback-box--pending')")
            self.assertIsNotNone(browser.eval("document.querySelector('.attachment-thumb img')"))
            self.assertIn("notebook_scan.pdf", browser.eval("document.querySelector('.feedback-box--pending').innerText"))

            browser.click("#hw-back-btn")
            browser.wait_for("document.querySelector('[data-open-hw]')")
            self.assertIn("Сдано", browser.eval("document.querySelector('[data-open-hw]').innerText"))
            self._assert_clean_browser(browser)

    def test_06_student_exams_chronological_no_switcher_and_both_runners(self) -> None:
        with CDPBrowser() as browser:
            browser.navigate(self.base_url)
            browser.click("#enter-student-btn")
            browser.wait_for("document.querySelector('[data-nav-tab=\"exams\"]')")
            browser.click('[data-nav-tab="exams"]')
            browser.wait_for("document.querySelector('[data-open-variant]')")

            # No top filter switcher
            self.assertIsNone(browser.eval("document.querySelector('.segmented')"))
            self.assertEqual(browser.eval("document.querySelectorAll('[data-open-variant]').length"), 3)

            # Chronological numbering
            indices = browser.eval("Array.from(document.querySelectorAll('.entity-index')).map(e => e.textContent.trim())")
            self.assertEqual(indices, ["№ 01", "№ 02", "№ 03"])

            # Complete OGE variant (№ 02)
            browser.eval("document.querySelectorAll('[data-open-variant]')[1].click()")
            browser.wait_for("document.querySelector('#start-variant-btn')")
            browser.click("#start-variant-btn")
            browser.wait_for("document.querySelector('#exam-attempt-form')")

            browser.eval("""(() => {
                const form = document.querySelector('#exam-attempt-form');
                for (const el of form.querySelectorAll('input[name^="q_"]')) {
                    if (el.type === 'radio' && el.value === '122°') el.checked = true;
                    if (el.type !== 'radio' && el.id.startsWith('input_')) {
                        el.value = el.closest('.question-card').innerText.includes('20') ? '19' : '3';
                    }
                }
            })()""")
            browser.click("#submit-exam-btn")
            browser.wait_for("document.querySelector('#result-done-btn')")
            self.assertIn("3 из 3", browser.eval("document.body.innerText"))
            browser.click("#result-done-btn")

            # Complete EGE variant (№ 01) with detailed question -> pending_review
            browser.wait_for("document.querySelector('[data-open-variant]')")
            browser.eval("document.querySelectorAll('[data-open-variant]')[0].click()")
            browser.wait_for("document.querySelector('#start-variant-btn')")
            browser.click("#start-variant-btn")
            browser.wait_for("document.querySelector('#exam-attempt-form')")
            browser.eval("""(() => {
                const form = document.querySelector('#exam-attempt-form');
                const cards = Array.from(form.querySelectorAll('.question-card'));
                cards[0].querySelector('input').value = '-28';
                cards[1].querySelector('input[value="0.3"]').checked = true;
                cards[2].querySelector('input').value = '-2';
                cards[3].querySelector('textarea').value = 'ОДЗ: x > 2, ответ (2; 4]';
            })()""")
            browser.click("#submit-exam-btn")
            browser.wait_for("document.querySelector('#result-done-btn')")
            self.assertIn("проверит преподаватель", browser.eval("document.body.innerText"))
            self._assert_clean_browser(browser)

    def test_07_teacher_end_to_end_management_and_grading(self) -> None:
        pdf_file = Path(self.tmp_dir.name) / "teacher_lecture.pdf"
        pdf_file.write_bytes(VALID_PDF)
        sub_pdf = Path(self.tmp_dir.name) / "student_work.pdf"
        sub_pdf.write_bytes(VALID_PDF)

        with CDPBrowser() as browser:
            # First student submits ДЗ №14 with PDF
            browser.navigate(self.base_url)
            browser.set_value("#gate-student-name", "Егор Соловьёв")
            browser.click("#enter-student-btn")
            browser.wait_for("document.querySelector('[data-nav-tab=\"homeworks\"]')")
            browser.click('[data-nav-tab="homeworks"]')
            browser.wait_for("document.querySelector('[data-open-hw]')")
            browser.click("[data-open-hw]")
            browser.wait_for("document.querySelector('#hw-files-input')")
            browser.set_files("#hw-files-input", [sub_pdf])
            browser.click("#hw-submit-btn")
            browser.wait_for("document.querySelector('.feedback-box--pending')")

            # Switch to Teacher
            browser.click("#switch-role-btn")
            browser.wait_for("document.querySelector('#enter-teacher-btn')")
            browser.click("#enter-teacher-btn")
            browser.wait_for("document.querySelector('[data-nav-tab=\"lessons\"]')")

            # 1) Create new live Telemost lesson
            browser.click('[data-nav-tab="lessons"]')
            browser.wait_for("document.querySelector('#toggle-create-lesson')")
            browser.click("#toggle-create-lesson")
            browser.wait_for("document.querySelector('#create-lesson-form')")
            browser.set_value("#ls-subject", "Информатика (ЕГЭ)")
            browser.set_value("#ls-topic", "Рекурсия и деревья решений")
            browser.set_value("#ls-url", "https://telemost.yandex.ru/j/555444333")
            browser.set_value("#ls-status", "live")
            browser.click('#create-lesson-form button[type="submit"]')
            browser.wait_for("document.body.innerText.includes('Рекурсия и деревья решений')")

            # 2) Upload a PDF archive
            browser.click('[data-nav-tab="archives"]')
            browser.wait_for("document.querySelector('#toggle-upload-arc')")
            browser.click("#toggle-upload-arc")
            browser.wait_for("document.querySelector('#upload-archive-form')")
            browser.set_value("#arc-title", "Занятие 16. Рекурсивные алгоритмы")
            browser.set_value("#arc-subject", "Информатика (ЕГЭ)")
            browser.set_files("#arc-file", [pdf_file])
            browser.click("#arc-upload-btn")
            browser.wait_for("document.body.innerText.includes('Занятие 16. Рекурсивные алгоритмы')")

            # 3) Grade Egor's homework submission
            browser.click('[data-nav-tab="homeworks"]')
            browser.wait_for("document.querySelector('[data-review-sub]')")
            egor_form_sel = browser.eval("""(() => {
                const cards = Array.from(document.querySelectorAll('.hw-card'));
                const target = cards.find(c => c.innerText.includes('Егор Соловьёв'));
                const form = target.querySelector('[data-review-sub]');
                return '[data-review-sub="' + form.getAttribute('data-review-sub') + '"]';
            })()""")
            browser.set_value(f"{egor_form_sel} input[name='score']", "12")
            browser.set_value(f"{egor_form_sel} input[name='teacher_comment']", "Безупречный скан!")
            browser.click(f"{egor_form_sel} button[type='submit']")
            browser.wait_for(f"document.querySelector({json.dumps(egor_form_sel)}).closest('.hw-card').innerText.includes('12/12')")

            # 4) Create new homework
            browser.click('[data-hw-admin-tab="manage"]')
            browser.wait_for("document.querySelector('#toggle-create-hw')")
            browser.click("#toggle-create-hw")
            browser.wait_for("document.querySelector('#create-hw-form')")
            browser.set_value("#hw-title", "ДЗ №17: Графы и матрицы смежности")
            browser.set_value("#hw-subj", "Информатика (ЕГЭ)")
            browser.set_value("#hw-desc", "Решите задачи №1 и №13.")
            browser.click('#create-hw-form button[type="submit"]')
            browser.wait_for("document.body.innerText.includes('ДЗ №17: Графы и матрицы смежности')")

            # 5) Create new exam variant & add question
            browser.click('[data-nav-tab="exams"]')
            browser.wait_for("document.querySelector('#toggle-create-variant')")
            browser.click("#toggle-create-variant")
            browser.wait_for("document.querySelector('#create-variant-form')")
            browser.set_value("#ex-title", "Проверочная по информатике №1")
            browser.set_value("#ex-type", "Проверочная")
            browser.set_value("#ex-subject", "Информатика")
            browser.click('#create-variant-form button[type="submit"]')
            browser.wait_for("document.querySelector('#add-question-form')")
            browser.set_value("#q-prompt", "Сколько бит в одном байте?")
            browser.set_value("#q-correct", "8")
            browser.click('#add-question-form button[type="submit"]')
            browser.wait_for("document.body.innerText.includes('Сколько бит в одном байте?')")

            # Verify Egor sees his 12/12 grade AND new live Telemost lesson
            browser.click("#switch-role-btn")
            browser.wait_for("document.querySelector('#enter-student-btn')")
            browser.click("#enter-student-btn")
            browser.wait_for("document.querySelector('[data-open-lesson]')")
            self.assertIn("Рекурсия и деревья решений", browser.eval("document.body.innerText"))

            browser.click('[data-nav-tab="homeworks"]')
            browser.wait_for("document.querySelector('[data-open-hw]')")
            self.assertIn("12/12", browser.eval("document.querySelector('[data-open-hw]').innerText"))
            self._assert_clean_browser(browser)

    def test_08_mobile_responsive_all_tabs(self) -> None:
        with CDPBrowser() as browser:
            for width, height in [(390, 844), (320, 640)]:
                browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 2, "mobile": True})
                browser.navigate(self.base_url)
                browser.wait_for("document.querySelector('#enter-student-btn')")
                self._assert_clean_browser(browser)

                browser.click("#enter-student-btn")
                for tab in ["overview", "archives", "homeworks", "exams", "messages"]:
                    browser.click("#sidebar-toggle-btn")
                    browser.click(f'[data-nav-tab="{tab}"]')
                    browser.wait_for("document.querySelector('#view-root')")
                    self._assert_clean_browser(browser)

                # Test floating assistant FAB & popover on mobile
                browser.click("#assistant-fab")
                browser.wait_for("document.querySelector('#assistant-popover')")
                self._assert_clean_browser(browser)
                browser.click("#ai-close-btn")

                # Test card drill-down on mobile (Homework detail)
                browser.click("#sidebar-toggle-btn")
                browser.click('[data-nav-tab="homeworks"]')
                browser.wait_for("document.querySelector('[data-open-hw]')")
                browser.click("[data-open-hw]")
                browser.wait_for("document.querySelector('#hw-back-btn')")
                self._assert_clean_browser(browser)

                browser.click("#sidebar-toggle-btn")
                browser.click("#switch-role-btn")
                browser.wait_for("document.querySelector('#enter-teacher-btn')")
                browser.click("#enter-teacher-btn")
                for tab in ["overview", "lessons", "archives", "homeworks", "exams", "messages", "assistant"]:
                    browser.click("#sidebar-toggle-btn")
                    browser.click(f'[data-nav-tab="{tab}"]')
                    browser.wait_for("document.querySelector('#view-root')")
                    self._assert_clean_browser(browser)

                browser.click("#sidebar-toggle-btn")
                browser.click("#switch-role-btn")

            browser.send("Emulation.clearDeviceMetricsOverride")

    def test_09_teacher_full_editing_all_cards_and_questions(self) -> None:
        with CDPBrowser() as browser:
            browser.navigate(self.base_url)
            browser.click("#enter-teacher-btn")
            browser.wait_for("document.querySelector('[data-nav-tab=\"lessons\"]')")

            # 1) Edit existing lesson card
            browser.click('[data-nav-tab="lessons"]')
            browser.wait_for("document.querySelector('[data-edit-lesson]')")
            browser.click("[data-edit-lesson]")
            browser.wait_for("document.querySelector('#edit-lesson-form')")
            browser.set_value("#ed-ls-topic", "Обновлённая тема Телемоста")
            browser.set_value("#ed-ls-dur", "120")
            browser.click("#save-lesson-btn")
            browser.wait_for("document.body.innerText.includes('Занятие обновлено')")
            browser.click("#t-lesson-back")
            browser.wait_for("document.body.innerText.includes('Обновлённая тема Телемоста')")

            # 2) Edit existing PDF archive card
            browser.click('[data-nav-tab="archives"]')
            browser.wait_for("document.querySelector('[data-edit-archive]')")
            browser.click("[data-edit-archive]")
            browser.wait_for("document.querySelector('#edit-archive-form')")
            browser.set_value("#ed-arc-title", "Конспект обновлённый (PDF)")
            browser.set_value("#ed-arc-pages", "5")
            browser.click("#save-archive-btn")
            browser.wait_for("document.body.innerText.includes('Конспект обновлён')")
            browser.click("#t-arc-back")
            browser.wait_for("document.body.innerText.includes('Конспект обновлённый (PDF)')")

            # 3) Edit existing homework card
            browser.click('[data-nav-tab="homeworks"]')
            browser.wait_for("document.querySelector('[data-hw-admin-tab=\"manage\"]')")
            browser.click('[data-hw-admin-tab="manage"]')
            browser.wait_for("document.querySelector('[data-edit-hw]')")
            browser.click("[data-edit-hw]")
            browser.wait_for("document.querySelector('#edit-hw-form')")
            browser.set_value("#ed-hw-title", "ДЗ №14: Неравенства (новая редакция)")
            browser.set_value("#ed-hw-max", "15")
            browser.click("#save-hw-btn")
            browser.wait_for("document.body.innerText.includes('Домашнее задание обновлено')")
            browser.click("#t-hw-back")
            browser.wait_for("document.body.innerText.includes('ДЗ №14: Неравенства (новая редакция)')")

            # 4) Edit existing exam variant AND edit a question inside it
            browser.click('[data-nav-tab="exams"]')
            browser.wait_for("document.querySelector('[data-open-builder]')")
            browser.click("[data-open-builder]")
            browser.wait_for("document.querySelector('#edit-variant-form')")
            browser.set_value("#ed-ex-title", "Вариант ЕГЭ (отредактированный)")
            browser.set_value("#ed-ex-dur", "90")
            browser.click("#save-variant-btn")
            browser.wait_for("document.body.innerText.includes('Параметры варианта сохранены')")

            browser.click("[data-edit-q]")
            browser.wait_for("document.querySelector('[data-edit-q-form]')")
            browser.set_value("[data-edit-q-form] textarea[name='prompt']", "Обновлённый вопрос №1: чему равен корень?")
            browser.set_value("[data-edit-q-form] input[name='points']", "4")
            browser.click("[data-save-q]")
            browser.wait_for("document.body.innerText.includes('Обновлённый вопрос №1: чему равен корень?')")

            # Switch to Student and verify all 4 edited entities appear cleanly
            browser.click("#switch-role-btn")
            browser.wait_for("document.querySelector('#enter-student-btn')")
            browser.click("#enter-student-btn")
            browser.wait_for("document.body.innerText.includes('Обновлённая тема Телемоста')")

            browser.click('[data-nav-tab="archives"]')
            browser.wait_for("document.body.innerText.includes('Конспект обновлённый (PDF)')")

            browser.click('[data-nav-tab="homeworks"]')
            browser.wait_for("document.body.innerText.includes('Неравенства (новая редакция)')")

            browser.click('[data-nav-tab="exams"]')
            browser.wait_for("document.body.innerText.includes('Вариант ЕГЭ (отредактированный)')")
            self._assert_clean_browser(browser)

    def test_10_ai_assistant_teacher_config_and_student_chat_in_browser(self) -> None:
        mock_llm, llm_state = _start_mock_llm_server()
        llm_url = f"http://127.0.0.1:{mock_llm.server_address[1]}/v1"
        try:
            with CDPBrowser() as browser:
                browser.navigate(self.base_url)
                browser.wait_for("document.querySelector('#enter-teacher-btn')")
                self.assertIn("Online Education", browser.eval("document.body.innerText"))

                # Teacher configures AI Assistant API
                browser.click("#enter-teacher-btn")
                browser.wait_for("document.querySelector('[data-nav-tab=\"assistant\"]')")
                browser.click('[data-nav-tab="assistant"]')
                browser.wait_for("document.querySelector('#ai-settings-form')")

                browser.set_value("#ai-base-url", llm_url)
                browser.set_value("#ai-model", "test-tutor-model")
                browser.set_value("#ai-api-key", "sk-ui-secret-9999")
                browser.set_value("#ai-extra", "Объясняй пошагово.")
                browser.click("#ai-save-settings-btn")
                browser.wait_for("document.body.innerText.includes('Настройки ИИ-помощника сохранены')")

                # Preview system prompt and confirm lazy-RAG instructions
                browser.click("#toggle-prompt-preview")
                browser.wait_for("document.querySelector('pre.md-code-block')")
                prompt_text = browser.eval("document.querySelector('pre.md-code-block').textContent")
                self.assertIn("read_archive_pdf", prompt_text)
                self.assertNotIn("Rationalization Formula", prompt_text)

                # Switch to Student: NO "assistant" nav item, instead bottom-right FAB everywhere
                browser.click("#switch-role-btn")
                browser.wait_for("document.querySelector('#enter-student-btn')")
                browser.set_value("#gate-student-name", "Иван Петров")
                browser.click("#enter-student-btn")
                browser.wait_for("document.querySelector('#assistant-fab')")
                self.assertIsNone(browser.eval("document.querySelector('[data-nav-tab=\"assistant\"]')"))

                # Navigate to Домашние задания -> drill into ДЗ №14 -> open bottom-right assistant FAB
                browser.click('[data-nav-tab="homeworks"]')
                browser.wait_for("document.querySelector('[data-open-hw]')")
                browser.click("[data-open-hw]")
                browser.wait_for("document.querySelector('#hw-detail-submit-form')")

                browser.click("#assistant-fab")
                browser.wait_for("document.querySelector('#assistant-popover')")
                # Student MUST NOT see internal debug strings like "Раздел:" or "API-ключ"
                popover_text = browser.eval("document.querySelector('#assistant-popover').innerText")
                self.assertNotIn("Раздел:", popover_text)
                self.assertNotIn("API-ключ", popover_text)

                browser.set_value("#ai-prompt-input", "Что есть в конспекте по логарифмам?")
                browser.click("#ai-send-btn")
                browser.wait_for("document.querySelector('.chat-bubble--assistant')")
                chat_text = browser.eval("document.querySelector('.chat-bubble--assistant').innerText")
                self.assertIn("Rationalization Formula", chat_text)
                self.assertNotIn("Изучено:", chat_text)

                # Verify LLM API still silently received the exact current page section context
                sys_sent = llm_state.requests[0]["body"]["messages"][0]["content"]
                self.assertIn("Домашние задания", sys_sent)
                self.assertIn("ДЗ №14", sys_sent)

                self._assert_clean_browser(browser)
        finally:
            mock_llm.shutdown()
            mock_llm.server_close()

    def test_11_messages_and_hw_ai_draft_hidden_from_student_browser(self) -> None:
        mock_llm, _ = _start_mock_llm_server()
        llm_url = f"http://127.0.0.1:{mock_llm.server_address[1]}/v1"
        sub_pdf = Path(self.tmp_dir.name) / "hw_solution.pdf"
        sub_pdf.write_bytes(VALID_PDF)
        try:
            with CDPBrowser() as browser:
                # 1) Configure AI API as Teacher
                browser.navigate(self.base_url)
                browser.click("#enter-teacher-btn")
                browser.wait_for("document.querySelector('[data-nav-tab=\"assistant\"]')")
                browser.click('[data-nav-tab="assistant"]')
                browser.wait_for("document.querySelector('#ai-settings-form')")
                browser.set_value("#ai-base-url", llm_url)
                browser.set_value("#ai-api-key", "sk-msg-hw-1234")
                browser.click("#ai-save-settings-btn")
                browser.wait_for("document.body.innerText.includes('Настройки ИИ-помощника сохранены')")

                # 2) Student sends message to Teacher AND submits homework PDF
                browser.click("#switch-role-btn")
                browser.wait_for("document.querySelector('#enter-student-btn')")
                browser.set_value("#gate-student-name", "София Крылова")
                browser.click("#enter-student-btn")
                browser.wait_for("document.querySelector('[data-nav-tab=\"messages\"]')")

                browser.click('[data-nav-tab="messages"]')
                browser.wait_for("document.querySelector('#student-msg-form')")
                browser.set_value("#st-msg-text", "Где лежит формула рационализации?")
                browser.click("#st-msg-send")
                browser.wait_for("document.querySelector('[data-student-msg-card]')")
                # Student MUST NOT see AI draft or any mention of AI
                st_msg_text = browser.eval("document.querySelector('[data-student-msg-card]').innerText")
                self.assertIn("Ожидает ответа", st_msg_text)
                self.assertNotIn("конспект №14", st_msg_text)

                browser.click('[data-nav-tab="homeworks"]')
                browser.wait_for("document.querySelector('[data-open-hw]')")
                browser.click("[data-open-hw]")
                browser.wait_for("document.querySelector('#hw-files-input')")
                browser.set_files("#hw-files-input", [sub_pdf])
                browser.click("#hw-submit-btn")
                browser.wait_for("document.querySelector('.feedback-box--pending')")
                # Student MUST NOT see AI suggested grade
                self.assertNotIn("11 из 12", browser.eval("document.body.innerText"))

                # 3) Teacher reviews AI draft in Сообщения, edits, and sends
                browser.click("#switch-role-btn")
                browser.wait_for("document.querySelector('#enter-teacher-btn')")
                browser.click("#enter-teacher-btn")
                browser.wait_for("document.querySelector('[data-nav-tab=\"messages\"]')")
                browser.click('[data-nav-tab="messages"]')
                browser.wait_for("document.querySelector('[data-open-t-msg]')")
                browser.click("[data-open-t-msg]")
                browser.wait_for("document.querySelector('#t-msg-reply-text')")

                draft_val = browser.eval("document.querySelector('#t-msg-reply-text').value")
                self.assertIn("рационализации", draft_val)
                browser.set_value("#t-msg-reply-text", "София, посмотрите конспект №14, страница 1.")
                browser.click("#t-msg-send-reply")
                browser.wait_for("document.body.innerText.includes('Ответ отправлен ученику')")

                # 4) Teacher sees pre-filled AI base grade & comment on Sofia's homework, edits to 12, and saves
                browser.click('[data-nav-tab="homeworks"]')
                browser.wait_for("document.querySelector('[data-review-sub]')")
                sofia_sel = browser.eval("""(() => {
                    const cards = Array.from(document.querySelectorAll('.hw-card'));
                    const target = cards.find(c => c.innerText.includes('София Крылова'));
                    const form = target.querySelector('[data-review-sub]');
                    return '[data-review-sub="' + form.getAttribute('data-review-sub') + '"]';
                })()""")
                prefill_score = browser.eval(f"document.querySelector({json.dumps(sofia_sel)} + ' input[name=\"score\"]').value")
                prefill_comment = browser.eval(f"document.querySelector({json.dumps(sofia_sel)} + ' input[name=\"teacher_comment\"]').value")
                self.assertEqual(prefill_score, "11")
                self.assertIn("11 из 12", prefill_comment)

                browser.set_value(f"{sofia_sel} input[name='score']", "12")
                browser.set_value(f"{sofia_sel} input[name='teacher_comment']", "Проверила лично — полный балл!")
                browser.click(f"{sofia_sel} button[type='submit']")
                browser.wait_for(f"document.querySelector({json.dumps(sofia_sel)}).closest('.hw-card').innerText.includes('12/12')")

                # 5) Student sees ONLY the teacher's final reply and final grade
                browser.click("#switch-role-btn")
                browser.wait_for("document.querySelector('#enter-student-btn')")
                browser.click("#enter-student-btn")
                browser.wait_for("document.querySelector('[data-nav-tab=\"messages\"]')")
                browser.click('[data-nav-tab="messages"]')
                browser.wait_for("document.body.innerText.includes('София, посмотрите конспект №14, страница 1.')")

                browser.click('[data-nav-tab="homeworks"]')
                browser.wait_for("document.querySelector('[data-open-hw]')")
                self.assertIn("12/12", browser.eval("document.querySelector('[data-open-hw]').innerText"))
                self._assert_clean_browser(browser)
        finally:
            mock_llm.shutdown()
            mock_llm.server_close()


if __name__ == "__main__":
    unittest.main()
