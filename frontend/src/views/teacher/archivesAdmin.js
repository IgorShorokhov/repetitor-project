import { api } from "../../api/client.js";
import { escapeHtml, icons, toast } from "../../utils/dom.js";
import { formatDateOnly, formatFileSize, pluralize } from "../../utils/format.js";

export async function renderTeacherArchives(root) {
  let items = [];
  let selectedId = null;
  let showCreateForm = false;

  const load = async () => {
    try {
      const res = await api.getArchives();
      items = res.items || [];
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки архива</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const renderDetailEdit = (item) => {
    const inlineUrl = `/api/v1/files/archives/${item.id}`;
    const downloadUrl = `/api/v1/files/archives/${item.id}?download=1`;

    root.innerHTML = `
      <div class="stack-md">
        <div class="detail-topbar">
          <button type="button" class="btn btn-secondary btn-sm" id="t-arc-back">
            ${icons.arrowLeft(15)}<span>К архиву PDF</span>
          </button>
          <div style="display:flex; gap:8px;">
            <a class="btn btn-secondary btn-sm" href="${downloadUrl}" download>
              ${icons.download(15)}<span>Скачать PDF</span>
            </a>
            <button type="button" class="btn btn-danger btn-sm" id="t-arc-delete">
              ${icons.trash(15)}<span>Удалить конспект</span>
            </button>
          </div>
        </div>

        <article class="detail-panel">
          <h2>Редактирование конспекта</h2>
          <form id="edit-archive-form" class="form-grid">
            <div class="field">
              <label for="ed-arc-title">Название конспекта</label>
              <input id="ed-arc-title" name="title" class="input" required value="${escapeHtml(item.title)}" />
            </div>
            <div class="field">
              <label for="ed-arc-subj">Предмет</label>
              <input id="ed-arc-subj" name="subject" class="input" required value="${escapeHtml(item.subject)}" />
            </div>
            <div class="field">
              <label for="ed-arc-date">Дата занятия</label>
              <input id="ed-arc-date" name="lesson_date" class="input" type="date" required value="${escapeHtml(item.lesson_date)}" />
            </div>
            <div class="field">
              <label for="ed-arc-pages">Страниц в PDF</label>
              <input id="ed-arc-pages" name="page_count" class="input" type="number" min="1" max="500" required value="${item.page_count}" />
            </div>
            <div class="field form-grid-full">
              <label for="ed-arc-summary">Краткое описание</label>
              <textarea id="ed-arc-summary" name="summary" class="textarea">${escapeHtml(item.summary)}</textarea>
            </div>
            <div class="field form-grid-full">
              <label for="ed-arc-file">Заменить PDF-файл (необязательно · сейчас ${escapeHtml(item.file_name)}, ${escapeHtml(formatFileSize(item.file_size))})</label>
              <input id="ed-arc-file" name="file" class="input" type="file" accept=".pdf,application/pdf" />
            </div>
            <div class="form-grid-full" style="display:flex; justify-content:flex-end;">
              <button type="submit" class="btn btn-primary" id="save-archive-btn">
                ${icons.check(16)}<span>Сохранить изменения</span>
              </button>
            </div>
          </form>

          <iframe class="pdf-inline-frame" src="${inlineUrl}" title="${escapeHtml(item.title)}"></iframe>
        </article>
      </div>
    `;

    root.querySelector("#t-arc-back")?.addEventListener("click", () => {
      selectedId = null;
      draw();
    });

    root.querySelector("#t-arc-delete")?.addEventListener("click", async () => {
      try {
        await api.deleteArchive(item.id);
        selectedId = null;
        toast("Конспект удалён");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    root.querySelector("#edit-archive-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const form = e.currentTarget;
      const fd = new FormData(form);
      const fileInput = form.querySelector("#ed-arc-file");
      const hasNewFile = Boolean(fileInput?.files && fileInput.files.length > 0);
      try {
        if (hasNewFile) {
          await api.updateArchive(item.id, fd);
        } else {
          await api.updateArchive(item.id, {
            title: fd.get("title"),
            subject: fd.get("subject"),
            lesson_date: fd.get("lesson_date"),
            page_count: Number(fd.get("page_count") || 1),
            summary: fd.get("summary"),
          });
        }
        toast("Конспект обновлён", "success");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  };

  const draw = () => {
    if (selectedId !== null) {
      const found = items.find((i) => i.id === selectedId);
      if (found) {
        renderDetailEdit(found);
        return;
      }
      selectedId = null;
    }

    const today = new Date().toISOString().slice(0, 10);

    root.innerHTML = `
      <div class="toolbar">
        <span class="field-hint">Нажмите на карточку конспекта для просмотра, редактирования или замены PDF.</span>
        <button type="button" class="btn btn-primary btn-sm" id="toggle-upload-arc">
          ${icons.plus(15)}<span>${showCreateForm ? "Скрыть форму" : "Загрузить PDF"}</span>
        </button>
      </div>

      ${
        showCreateForm
          ? `
        <section class="card stack-md">
          <h2>Выложить PDF-конспект занятия</h2>
          <form id="upload-archive-form" class="form-grid">
            <div class="field">
              <label for="arc-title">Название конспекта</label>
              <input id="arc-title" name="title" class="input" required placeholder="Например, Занятие 15. Стереометрия" />
            </div>
            <div class="field">
              <label for="arc-subject">Предмет</label>
              <input id="arc-subject" name="subject" class="input" required placeholder="Математика (ЕГЭ)" />
            </div>
            <div class="field">
              <label for="arc-date">Дата занятия</label>
              <input id="arc-date" name="lesson_date" class="input" type="date" required value="${today}" />
            </div>
            <div class="field">
              <label for="arc-pages">Страниц в PDF</label>
              <input id="arc-pages" name="page_count" class="input" type="number" min="1" max="500" value="2" />
            </div>
            <div class="field form-grid-full">
              <label for="arc-summary">Краткое описание</label>
              <textarea id="arc-summary" name="summary" class="textarea" placeholder="Какие формулы и задачи разобраны в файле"></textarea>
            </div>
            <div class="field form-grid-full">
              <label for="arc-file">PDF-файл конспекта</label>
              <input id="arc-file" name="file" class="input" type="file" accept=".pdf,application/pdf" required />
            </div>
            <div class="form-grid-full" style="display:flex; justify-content:flex-end;">
              <button type="submit" class="btn btn-primary" id="arc-upload-btn">
                ${icons.upload(16)}<span>Опубликовать PDF</span>
              </button>
            </div>
          </form>
        </section>
      `
          : ""
      }

      ${
        items.length === 0
          ? `<div class="empty-state"><p>В архиве ещё нет PDF-конспектов.</p></div>`
          : `
        <div class="cards-grid">
          ${items
            .map(
              (item) => `
            <button type="button" class="entity-card folio-card" data-edit-archive="${item.id}">
              <div class="folio-head" style="width:100%;">
                <span class="badge badge-accent">${escapeHtml(item.subject)}</span>
                <span class="entity-index">${icons.pdf(14)}<span>PDF · ${pluralize(item.page_count, "стр.", "стр.", "стр.")}</span></span>
              </div>
              <div class="folio-body" style="width:100%;">
                <div class="entity-card-title">${escapeHtml(item.title)}</div>
              </div>
              <div class="folio-foot" style="width:100%;">
                <span class="tabular">${escapeHtml(formatDateOnly(item.lesson_date))}</span>
                <span class="entity-card-arrow"><span>Редактировать</span>${icons.arrowRight(14)}</span>
              </div>
            </button>
          `
            )
            .join("")}
        </div>
      `
      }
    `;

    root.querySelector("#toggle-upload-arc")?.addEventListener("click", () => {
      showCreateForm = !showCreateForm;
      draw();
    });

    root.querySelector("#upload-archive-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = root.querySelector("#arc-upload-btn");
      btn.disabled = true;
      const fd = new FormData(e.currentTarget);
      try {
        await api.uploadArchive(fd);
        showCreateForm = false;
        toast("PDF-конспект добавлен в архив", "success");
        await load();
      } catch (err) {
        btn.disabled = false;
        toast(err.message, "error");
      }
    });

    root.querySelectorAll("[data-edit-archive]").forEach((card) => {
      card.addEventListener("click", () => {
        selectedId = Number(card.getAttribute("data-edit-archive"));
        draw();
      });
    });
  };

  await load();
}
