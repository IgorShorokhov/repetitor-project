"""Idempotent seed data and sample PDFs for immediate testing and demo."""

from datetime import datetime, timedelta
import json

from backend.config import Config
from backend.db.connection import get_connection, init_db
from backend.utils.pdf_gen import generate_lecture_pdf


def seed_demo_data(config: Config, force: bool = False) -> bool:
    """Populate database and storage with realistic Russian tutoring data if empty."""
    init_db(config)

    with get_connection(config.db_path) as conn:
        existing_lessons = conn.execute("SELECT COUNT(*) FROM lessons").fetchone()[0]
        if existing_lessons > 0 and not force:
            return False

        if force:
            conn.executescript(
                """
                DELETE FROM exam_attempts;
                DELETE FROM exam_questions;
                DELETE FROM exam_variants;
                DELETE FROM homework_submissions;
                DELETE FROM homeworks;
                DELETE FROM lesson_archives;
                DELETE FROM lessons;
                """
            )

        now = datetime.now()
        today_live = (now + timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M")
        in_two_days = (now + timedelta(days=2)).strftime("%Y-%m-%dT18:00")
        yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%dT17:00")

        # 1. Lessons (Telemost)
        lessons = [
            (
                "Математика (ЕГЭ профиль)",
                "Параметры в уравнениях с модулем и графический метод в плоскости xOa",
                "Анна Сергеевна Волкова",
                "https://telemost.yandex.ru/j/84920174528391",
                today_live,
                90,
                "live",
                "Подготовьте тетрадь в клетку и разбор варианта 4 с прошлого занятия.",
            ),
            (
                "Математика (ОГЭ)",
                "Геометрия второй части: окружности, касательные и подобие треугольников",
                "Анна Сергеевна Волкова",
                "https://telemost.yandex.ru/j/39201847561204",
                in_two_days,
                60,
                "upcoming",
                "Решим задания №23 и №24 из банка ФИПИ.",
            ),
            (
                "Физика (ЕГЭ)",
                "Законы сохранения импульса и энергии при неупругом соударении",
                "Анна Сергеевна Волкова",
                "https://telemost.yandex.ru/j/10293847561029",
                yesterday,
                75,
                "finished",
                "Занятие проведено, конспект выложен в архив PDF.",
            ),
        ]
        conn.executemany(
            """
            INSERT INTO lessons (subject, topic, teacher_name, telemost_url, scheduled_at, duration_min, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            lessons,
        )

        # 2. Lesson PDF Archives (create real multi-page PDF files)
        pdf_specs = [
            {
                "title": "Занятие 14. Логарифмические неравенства и метод рационализации",
                "subject": "Математика (ЕГЭ)",
                "lesson_date": (now - timedelta(days=3)).strftime("%Y-%m-%d"),
                "summary": "Полный разбор условий ОДЗ, переход к рациональному неравенству и типовые ловушки на границе интервалов.",
                "file_name": "lesson_14_logarithms_rationalization.pdf",
                "page_count": 2,
                "header": "Lesson 14: Logarithmic Inequalities & Rationalization",
                "subtitle": "EGE Profile Mathematics | Tutor: Anna Volkova",
                "sections": [
                    [
                        "## 1. Domain Constraints (ODZ)",
                        "For log_a(f(x)) > log_a(g(x)) with variable base a = h(x):",
                        "  1) h(x) > 0 and h(x) != 1",
                        "  2) f(x) > 0 and g(x) > 0",
                        "---",
                        "## 2. Rationalization Formula",
                        "Sign of (log_h(f) - log_h(g)) matches sign of (h - 1)(f - g)",
                        "on the domain where all functions are defined.",
                        "Example: log_(x-1)(x+2) >= 1",
                        "Rewrite 1 as log_(x-1)(x-1), then apply:",
                        "  (x - 1 - 1) * ((x + 2) - (x - 1)) >= 0  =>  (x - 2) * 3 >= 0",
                    ],
                    [
                        "## 3. Common Exam Traps",
                        "- Never cancel factors containing x without checking roots.",
                        "- Always mark excluded points as hollow circles on the axis.",
                        "- Check boundary points from h(x) = 1 separately.",
                        "---",
                        "## 4. Practice Problems for Home",
                        "Task A: log_(x+3)(x^2 - 4) <= 0",
                        "Task B: (log_2(x) - 3) / (x^2 - 5x + 6) >= 0",
                    ],
                ],
            },
            {
                "title": "Занятие 13. Задачи с параметром в плоскости xOa",
                "subject": "Математика (ЕГЭ)",
                "lesson_date": (now - timedelta(days=7)).strftime("%Y-%m-%d"),
                "summary": "Построение областей на координатной плоскости, считывание числа решений горизонтальной прямой a = const.",
                "file_name": "lesson_13_parameter_xoa.pdf",
                "page_count": 2,
                "header": "Lesson 13: Parameter Problems in the xOa Plane",
                "subtitle": "EGE Profile Task #18 | Coordinate Method",
                "sections": [
                    [
                        "## 1. Core Idea of the xOa Method",
                        "Express parameter a as a function a(x) or draw curves F(x, a) = 0.",
                        "Each horizontal line a = c intersects the graph at points",
                        "whose x-coordinates are the roots of the equation.",
                        "---",
                        "## 2. Typical Curves",
                        "- Circle: (x - x0)^2 + (a - a0)^2 = R^2",
                        "- Rhombus / Corner: |x - x0| + |a - a0| = R",
                        "- Parabola vertex trace: a = x^2 - 4x + 5",
                    ],
                    [
                        "## 3. Tangency Condition",
                        "When line a = kx + b touches circle, distance from center",
                        "to the line equals radius R: |kx0 - a0 + b| / sqrt(k^2 + 1) = R.",
                        "Check endpoint inclusion carefully when intervals are bounded.",
                    ],
                ],
            },
            {
                "title": "Занятие 11. Окружности и подобие треугольников (№23–24 ОГЭ)",
                "subject": "Математика (ОГЭ)",
                "lesson_date": (now - timedelta(days=10)).strftime("%Y-%m-%d"),
                "summary": "Теоремы о касательной и секущей, свойство вписанного четырёхугольника и оформление доказательств.",
                "file_name": "lesson_11_oge_geometry_circles.pdf",
                "page_count": 1,
                "header": "Lesson 11: Circles & Triangle Similarity (OGE Part 2)",
                "subtitle": "OGE Mathematics | Tasks 23 & 24",
                "sections": [
                    [
                        "## 1. Key Theorems",
                        "- Tangent-secant: AB^2 = AC * AD",
                        "- Intersecting chords: AM * MB = CM * MD",
                        "- Inscribed quadrilateral: opposite angles sum to 180 deg",
                        "---",
                        "## 2. Proof Checklist",
                        "1) Name equal angles explicitly (vertical, alternate, inscribed).",
                        "2) State the similarity criterion (AA, SAS, SSS).",
                        "3) Write the ratio of corresponding sides in matching order.",
                    ]
                ],
            },
            {
                "title": "Занятие 9. Динамика и законы сохранения в механике",
                "subject": "Физика (ЕГЭ)",
                "lesson_date": (now - timedelta(days=14)).strftime("%Y-%m-%d"),
                "summary": "Алгоритм выбора инерциальной системы отсчёта, проекции сил, импульс при разрыве и упругом ударе.",
                "file_name": "lesson_09_physics_conservation.pdf",
                "page_count": 1,
                "header": "Lesson 09: Dynamics & Conservation Laws",
                "subtitle": "EGE Physics | Mechanics Summary",
                "sections": [
                    [
                        "## 1. Momentum Conservation",
                        "Total vector momentum p = sum(m_i * v_i) stays constant",
                        "when net external force impulse F_ext * dt = 0.",
                        "---",
                        "## 2. Mechanical Energy",
                        "E = mv^2 / 2 + mgh + kx^2 / 2",
                        "Work of non-conservative forces: A_nc = E_2 - E_1.",
                    ]
                ],
            },
        ]

        for spec in pdf_specs:
            dest = config.archives_dir / spec["file_name"]
            size = generate_lecture_pdf(dest, spec["header"], spec["subtitle"], spec["sections"])
            conn.execute(
                """
                INSERT INTO lesson_archives (title, subject, lesson_date, summary, file_name, file_path, file_size, page_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    spec["title"],
                    spec["subject"],
                    spec["lesson_date"],
                    spec["summary"],
                    spec["file_name"],
                    spec["file_name"],
                    size,
                    spec["page_count"],
                ),
            )

        # 3. Homeworks (2 actual, 2 past)
        hw_rows = [
            (
                "ДЗ №14: Логарифмические неравенства (метод рационализации)",
                "Математика (ЕГЭ)",
                "Решите 5 неравенств из методички (страница 2, задачи А и Б обязательны). Распишите ограничения ОДЗ и нанесите точки на числовую прямую. Решение прикрепите фотографиями тетради или одним PDF-файлом.",
                (now + timedelta(days=3)).strftime("%Y-%m-%dT21:00"),
                12,
                "Опора на конспект занятия №14",
                0,
            ),
            (
                "ДЗ №15: Планиметрия ОГЭ (задачи на доказательство)",
                "Математика (ОГЭ)",
                "Оформите полное доказательство двух задач из блока окружностей. Обязательно укажите, на какую теорему опираетесь в каждом шаге.",
                (now + timedelta(days=5)).strftime("%Y-%m-%dT20:00"),
                8,
                "Можно загрузить скан тетради",
                0,
            ),
            (
                "ДЗ №12: Тригонометрические уравнения и отбор корней на окружности",
                "Математика (ЕГЭ)",
                "Выполните пункты а) и б) для трёх уравнений. На тригонометрической окружности обязательно подпишите границы дуги.",
                (now - timedelta(days=4)).strftime("%Y-%m-%dT21:00"),
                10,
                "Срок сдачи завершён",
                0,
            ),
            (
                "ДЗ №10: Закон сохранения энергии при движении по наклонной плоскости",
                "Физика (ЕГЭ)",
                "Решите 4 задачи на переход кинетической энергии в работу силы трения.",
                (now - timedelta(days=10)).strftime("%Y-%m-%dT19:00"),
                10,
                "Архивное задание",
                1,
            ),
        ]
        conn.executemany(
            """
            INSERT INTO homeworks (title, subject, description, due_at, max_score, attachment_note, is_archived)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            hw_rows,
        )

        # Sample submissions with real PDF attachments (photos/PDF only, no markdown text answers)
        hw12_id = conn.execute("SELECT id FROM homeworks WHERE title LIKE 'ДЗ №12%'").fetchone()[0]
        hw15_id = conn.execute("SELECT id FROM homeworks WHERE title LIKE 'ДЗ №15%'").fetchone()[0]

        sub1_name = "ivan_dz12_trigonometry.pdf"
        sub1_size = generate_lecture_pdf(
            config.submissions_dir / sub1_name,
            "Student Homework #12 - Ivan Petrov",
            "Trigonometric Equations",
            [["## Solution Scan", "a) x = pi/6 + 2pi*k; 5pi/6 + 2pi*k", "b) Roots on [-2pi; -pi/2]: -7pi/6"]],
        )
        sub2_name = "maria_dz15_geometry.pdf"
        sub2_size = generate_lecture_pdf(
            config.submissions_dir / sub2_name,
            "Student Homework #15 - Maria Sokolova",
            "OGE Planimetry Proofs",
            [["## Proof Scan", "Angles ABD and ACD subtend the same arc AD => triangles ABM ~ DCM."]],
        )

        conn.execute(
            """
            INSERT INTO homework_submissions (homework_id, student_name, answer_text, file_name, file_path, file_size, attachments_json, status, score, teacher_comment, reviewed_at)
            VALUES (?, ?, '', ?, ?, ?, ?, 'reviewed', 9, 'Отличный отбор корней на окружности! Сняла 1 балл за пропущенную запись k ∈ Z в первом уравнении.', strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
            """,
            (
                hw12_id,
                "Иван Петров",
                sub1_name,
                sub1_name,
                sub1_size,
                json.dumps([{"file_name": sub1_name, "file_path": sub1_name, "file_size": sub1_size}], ensure_ascii=False),
            ),
        )
        conn.execute(
            """
            INSERT INTO homework_submissions (homework_id, student_name, answer_text, file_name, file_path, file_size, attachments_json, status)
            VALUES (?, ?, '', ?, ?, ?, ?, 'submitted')
            """,
            (
                hw15_id,
                "Мария Соколова",
                sub2_name,
                sub2_name,
                sub2_size,
                json.dumps([{"file_name": sub2_name, "file_path": sub2_name, "file_size": sub2_size}], ensure_ascii=False),
            ),
        )

        # 4. Practice Exams (ОГЭ, ЕГЭ, Проверочная)
        cur_ege = conn.execute(
            """
            INSERT INTO exam_variants (title, exam_type, subject, description, duration_min, is_published)
            VALUES (?, 'ЕГЭ', 'Математика (профиль)', ?, 60, 1)
            """,
            (
                "Тренировочный вариант №4 (первая часть + неравенство)",
                "Подборка по алгебре, теории вероятностей и логарифмическому неравенству уровня ЕГЭ.",
            ),
        )
        ege_id = cur_ege.lastrowid

        ege_questions = [
            (
                ege_id,
                1,
                "short_answer",
                "Решите уравнение: log₂(4 - x) = 5. В ответе запишите корень уравнения.",
                "[]",
                "-28",
                1,
                "4 - x = 2^5 = 32, откуда x = 4 - 32 = -28. Проверка ОДЗ: 4 - (-28) = 32 > 0.",
            ),
            (
                ege_id,
                2,
                "single_choice",
                "В группе 20 учеников, из них 6 сдают физику. Преподаватель случайным образом вызывает одного ученика к доске. Какова вероятность, что он сдаёт физику?",
                json.dumps(["0.25", "0.3", "0.35", "0.6"], ensure_ascii=False),
                "0.3",
                1,
                "Благоприятных исходов 6, всего 20: P = 6 / 20 = 0.3.",
            ),
            (
                ege_id,
                3,
                "short_answer",
                "Найдите точку максимума функции y = x³ - 12x + 7.",
                "[]",
                "-2",
                1,
                "y' = 3x² - 12 = 0 => x = ±2. Знак производной меняется с + на - в точке x = -2.",
            ),
            (
                ege_id,
                4,
                "detailed",
                "Задание 15 (развёрнутый ответ): Решите неравенство log₃(x² - 4) <= log₃(3x). Приведите полное решение и интервал ответа.",
                "[]",
                "x ∈ (2; 4]",
                2,
                "ОДЗ: x > 2. Тогда x² - 3x - 4 <= 0 => x ∈ [-1; 4]. Пересечение с ОДЗ даёт (2; 4].",
            ),
        ]
        conn.executemany(
            """
            INSERT INTO exam_questions (variant_id, order_index, question_type, prompt, options_json, correct_answer, points, explanation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ege_questions,
        )

        cur_oge = conn.execute(
            """
            INSERT INTO exam_variants (title, exam_type, subject, description, duration_min, is_published)
            VALUES (?, 'ОГЭ', 'Математика', ?, 40, 1)
            """,
            (
                "Вариант ОГЭ: алгебра, графики и геометрия",
                "Базовая тренировка первой части ОГЭ (задания на вычисления, уравнения и углы).",
            ),
        )
        oge_id = cur_oge.lastrowid

        oge_questions = [
            (
                oge_id,
                1,
                "short_answer",
                "Найдите значение выражения: (3/4 + 1/5) * 20.",
                "[]",
                "19",
                1,
                "(3/4 + 1/5) * 20 = 15 + 4 = 19.",
            ),
            (
                oge_id,
                2,
                "single_choice",
                "Угол A вписанного в окружность четырёхугольника ABCD равен 58°. Найдите угол C.",
                json.dumps(["58°", "112°", "122°", "132°"], ensure_ascii=False),
                "122°",
                1,
                "Сумма противоположных углов вписанного четырёхугольника равна 180°: 180 - 58 = 122°.",
            ),
            (
                oge_id,
                3,
                "short_answer",
                "Решите квадратное уравнение x² - 7x + 12 = 0. Если корней несколько, укажите меньший из них.",
                "[]",
                "3",
                1,
                "По теореме Виета корни 3 и 4. Меньший равен 3.",
            ),
        ]
        conn.executemany(
            """
            INSERT INTO exam_questions (variant_id, order_index, question_type, prompt, options_json, correct_answer, points, explanation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            oge_questions,
        )

        cur_quiz = conn.execute(
            """
            INSERT INTO exam_variants (title, exam_type, subject, description, duration_min, is_published)
            VALUES (?, 'Проверочная', 'Физика (ЕГЭ)', ?, 20, 1)
            """,
            (
                "Экспресс-проверка: кинематика и законы Ньютона",
                "Короткий срез на 20 минут перед началом новой темы.",
            ),
        )
        quiz_id = cur_quiz.lastrowid

        quiz_questions = [
            (
                quiz_id,
                1,
                "short_answer",
                "Автомобиль разгоняется с постоянным ускорением 2 м/с² из состояния покоя. Какой путь (в метрах) он пройдёт за 5 секунд?",
                "[]",
                "25",
                1,
                "S = a * t² / 2 = 2 * 25 / 2 = 25 м.",
            ),
            (
                quiz_id,
                2,
                "single_choice",
                "Какая физическая величина измеряется в ньютон-секундах (Н·с)?",
                json.dumps(["Работа силы", "Импульс тела", "Мощность", "Ускорение"], ensure_ascii=False),
                "Импульс тела",
                1,
                "Из второго закона Ньютона F·Δt = Δp, значит Н·с совпадает с размерностью импульса кг·м/с.",
            ),
        ]
        conn.executemany(
            """
            INSERT INTO exam_questions (variant_id, order_index, question_type, prompt, options_json, correct_answer, points, explanation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            quiz_questions,
        )

        # Sample finished attempt on OGE variant using actual question IDs
        oge_q_rows = conn.execute(
            "SELECT id, order_index, correct_answer FROM exam_questions WHERE variant_id = ? ORDER BY order_index",
            (oge_id,),
        ).fetchall()
        sample_answers = {str(r["id"]): r["correct_answer"] for r in oge_q_rows}
        conn.execute(
            """
            INSERT INTO exam_attempts (variant_id, student_name, answers_json, auto_score, manual_score, max_score, status, teacher_comment)
            VALUES (?, ?, ?, 3, 0, 3, 'completed', 'Все задания первой части решены без ошибок.')
            """,
            (
                oge_id,
                "Иван Петров",
                json.dumps(sample_answers, ensure_ascii=False),
            ),
        )

    return True
