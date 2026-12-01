import { api } from "../../api/client.js";
import { escapeHtml, icons, toast } from "../../utils/dom.js";
import { formatDateTime } from "../../utils/format.js";

export async function renderTeacherLessons(root) {
  let lessons = [];
  let selectedId = null;
  let showCreateForm = false;

  const load = async () => {
    try {
      const res = await api.getLessons();
      lessons = res.items || [];
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки занятий</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const renderDetailEdit = (lesson) => {
    const dtValue = (lesson.scheduled_at || "").replace("Z", "").slice(0, 16);

    root.innerHTML = `
      <div class="stack-md">
        <div class="detail-topbar">
          <button type="button" class="btn btn-secondary btn-sm" id="t-lesson-back">
            ${icons.arrowLeft(15)}<span>К списку занятий</span>
          </button>
          <button type="button" class="btn btn-danger btn-sm" id="t-lesson-delete">
            ${icons.trash(15)}<span>Удалить занятие</span>
          </button>
        </div>

        <article class="detail-panel">
          <h2>Редактирование занятия</h2>
          <form id="edit-lesson-form" class="form-grid">
            <div class="field">
              <label for="ed-ls-subject">Предмет</label>
              <input id="ed-ls-subject" name="subject" class="input" required value="${escapeHtml(lesson.subject)}" />
            </div>
            <div class="field">
              <label for="ed-ls-teacher">Преподаватель</label>
              <input id="ed-ls-teacher" name="teacher_name" class="input" required value="${escapeHtml(lesson.teacher_name)}" />
            </div>
            <div class="field form-grid-full">
              <label for="ed-ls-topic">Тема занятия</label>
              <input id="ed-ls-topic" name="topic" class="input" required value="${escapeHtml(lesson.topic)}" />
            </div>
            <div class="field form-grid-full">
              <label for="ed-ls-url">Ссылка на Телемост</label>
              <input id="ed-ls-url" name="telemost_url" class="input" type="url" required value="${escapeHtml(lesson.telemost_url)}" />
            </div>
            <div class="field">
              <label for="ed-ls-time">Дата и время начала</label>
              <input id="ed-ls-time" name="scheduled_at" class="input" type="datetime-local" required value="${escapeHtml(dtValue)}" />
            </div>
            <div class="field">
              <label for="ed-ls-dur">Длительность (мин)</label>
              <input id="ed-ls-dur" name="duration_min" class="input" type="number" min="15" max="300" required value="${lesson.duration_min}" />
            </div>
            <div class="field">
              <label for="ed-ls-status">Статус</label>
              <select id="ed-ls-status" name="status" class="select">
                <option value="live" ${lesson.status === "live" ? "selected" : ""}>Идёт сейчас (в эфире)</option>
                <option value="upcoming" ${lesson.status === "upcoming" ? "selected" : ""}>Запланировано</option>
                <option value="finished" ${lesson.status === "finished" ? "selected" : ""}>Завершено</option>
              </select>
            </div>
            <div class="field form-grid-full">
              <label for="ed-ls-notes">Комментарий ученикам</label>
              <textarea id="ed-ls-notes" name="notes" class="textarea">${escapeHtml(lesson.notes)}</textarea>
            </div>
            <div class="form-grid-full" style="display:flex; justify-content:flex-end; gap:10px;">
              <button type="submit" class="btn btn-primary" id="save-lesson-btn">
                ${icons.check(16)}<span>Сохранить изменения</span>
              </button>
            </div>
          </form>
        </article>
      </div>
    `;

    root.querySelector("#t-lesson-back")?.addEventListener("click", () => {
      selectedId = null;
      draw();
    });

    root.querySelector("#t-lesson-delete")?.addEventListener("click", async () => {
      try {
        await api.deleteLesson(lesson.id);
        selectedId = null;
        toast("Занятие удалено");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    root.querySelector("#edit-lesson-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.currentTarget);
      const payload = Object.fromEntries(fd.entries());
      payload.duration_min = Number(payload.duration_min || 60);
      try {
        await api.updateLesson(lesson.id, payload);
        toast("Занятие обновлено", "success");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  };

  const draw = () => {
    if (selectedId !== null) {
      const found = lessons.find((l) => l.id === selectedId);
      if (found) {
        renderDetailEdit(found);
        return;
      }
      selectedId = null;
    }

    const defaultDate = new Date(Date.now() + 3600 * 1000).toISOString().slice(0, 16);

    root.innerHTML = `
      <div class="toolbar">
        <span class="field-hint">Нажмите на карточку занятия, чтобы отредактировать тему, ссылку, время или статус.</span>
        <button type="button" class="btn btn-primary btn-sm" id="toggle-create-lesson">
          ${icons.plus(15)}<span>${showCreateForm ? "Скрыть форму" : "Новое занятие"}</span>
        </button>
      </div>

      ${
        showCreateForm
          ? `
        <section class="card stack-md">
          <h2>Добавить занятие (Яндекс Телемост)</h2>
          <form id="create-lesson-form" class="form-grid">
            <div class="field">
              <label for="ls-subject">Предмет</label>
              <input id="ls-subject" name="subject" class="input" required placeholder="Например, Математика (ЕГЭ профиль)" />
            </div>
            <div class="field">
              <label for="ls-teacher">Преподаватель</label>
              <input id="ls-teacher" name="teacher_name" class="input" value="Анна Сергеевна Волкова" />
            </div>
            <div class="field form-grid-full">
              <label for="ls-topic">Тема занятия</label>
              <input id="ls-topic" name="topic" class="input" required placeholder="Например, Экономические задачи №16" />
            </div>
            <div class="field form-grid-full">
              <label for="ls-url">Ссылка на Телемост</label>
              <input id="ls-url" name="telemost_url" class="input" type="url" required placeholder="https://telemost.yandex.ru/j/..." />
            </div>
            <div class="field">
              <label for="ls-time">Дата и время начала</label>
              <input id="ls-time" name="scheduled_at" class="input" type="datetime-local" required value="${defaultDate}" />
            </div>
            <div class="field">
              <label for="ls-dur">Длительность (мин)</label>
              <input id="ls-dur" name="duration_min" class="input" type="number" min="15" max="300" value="60" />
            </div>
            <div class="field">
              <label for="ls-status">Статус</label>
              <select id="ls-status" name="status" class="select">
                <option value="live">Идёт сейчас (показать главным)</option>
                <option value="upcoming" selected>Запланировано</option>
                <option value="finished">Завершено</option>
              </select>
            </div>
            <div class="field form-grid-full">
              <label for="ls-notes">Комментарий ученикам</label>
              <input id="ls-notes" name="notes" class="input" placeholder="Что подготовить к занятию" />
            </div>
            <div class="form-grid-full" style="display:flex; justify-content:flex-end;">
              <button type="submit" class="btn btn-primary">${icons.plus(16)}<span>Добавить занятие</span></button>
            </div>
          </form>
        </section>
      `
          : ""
      }

      ${
        lessons.length === 0
          ? `<div class="empty-state"><p>Список занятий пока пуст.</p></div>`
          : `
        <div class="cards-grid">
          ${lessons
            .map((l) => {
              const isLive = l.status === "live";
              const statusLabel = isLive ? "Идёт сейчас" : l.status === "upcoming" ? "Скоро" : "Завершено";
              const badgeClass = isLive ? "badge-accent" : l.status === "upcoming" ? "badge-warning" : "badge-neutral";
              return `
                <button type="button" class="entity-card ${isLive ? "entity-card--live" : ""}" data-edit-lesson="${l.id}">
                  <div class="entity-card-top">
                    <span class="entity-index">${icons.video(14)}<span>${escapeHtml(l.subject)}</span></span>
                    <span class="badge ${badgeClass}">${statusLabel}</span>
                  </div>
                  <div class="entity-card-title">${escapeHtml(l.topic)}</div>
                  <div class="entity-card-foot">
                    <span class="tabular">${escapeHtml(formatDateTime(l.scheduled_at))}</span>
                    <span class="entity-card-arrow"><span>Редактировать</span>${icons.arrowRight(14)}</span>
                  </div>
                </button>
              `;
            })
            .join("")}
        </div>
      `
      }
    `;

    root.querySelector("#toggle-create-lesson")?.addEventListener("click", () => {
      showCreateForm = !showCreateForm;
      draw();
    });

    root.querySelector("#create-lesson-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.currentTarget);
      const payload = Object.fromEntries(fd.entries());
      payload.duration_min = Number(payload.duration_min || 60);
      try {
        await api.createLesson(payload);
        showCreateForm = false;
        toast("Занятие добавлено", "success");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    root.querySelectorAll("[data-edit-lesson]").forEach((card) => {
      card.addEventListener("click", () => {
        selectedId = Number(card.getAttribute("data-edit-lesson"));
        draw();
      });
    });
  };

  await load();
}
