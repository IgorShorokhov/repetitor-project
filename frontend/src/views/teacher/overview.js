import { api } from "../../api/client.js";
import { setActiveTab, setBadges } from "../../state/store.js";
import { escapeHtml, icons } from "../../utils/dom.js";
import { formatDateTime } from "../../utils/format.js";

export async function renderTeacherOverview(root) {
  try {
    const [lessonsData, hwData, subsRes, archivesRes, examsRes, attemptsRes] = await Promise.all([
      api.getLessons(),
      api.getHomeworks(),
      api.getSubmissions({ status: "submitted" }),
      api.getArchives(),
      api.getExams("teacher"),
      api.getAttempts(),
    ]);

    const pendingSubs = subsRes.items || [];
    const pendingExams = (attemptsRes.items || []).filter((a) => a.status === "pending_review");
    setBadges({ pendingSubmissions: pendingSubs.length });

    const current = lessonsData.current;

    root.innerHTML = `
      <section class="stat-strip" aria-label="Сводка преподавателя">
        <div class="stat-chip">
          <span class="stat-chip-val">${pendingSubs.length}</span>
          <span class="stat-chip-label">ДЗ ждут проверки</span>
        </div>
        <div class="stat-chip">
          <span class="stat-chip-val">${pendingExams.length}</span>
          <span class="stat-chip-label">вариантов на проверке</span>
        </div>
        <div class="stat-chip">
          <span class="stat-chip-val">${(archivesRes.items || []).length}</span>
          <span class="stat-chip-label">PDF-конспектов</span>
        </div>
        <div class="stat-chip">
          <span class="stat-chip-val">${(examsRes.items || []).length}</span>
          <span class="stat-chip-label">экзаменационных вариантов</span>
        </div>
      </section>

      ${
        current
          ? `
        <article class="telemost-card">
          <div>
            <div class="telemost-meta">
              <span class="badge ${current.status === "live" ? "badge-accent" : "badge-neutral"}">
                ${current.status === "live" ? '<span class="live-dot" aria-hidden="true"></span>Идёт сейчас' : "Ближайший урок"}
              </span>
              <span class="badge badge-neutral">${escapeHtml(current.subject)}</span>
              <span class="tabular field-hint">${escapeHtml(formatDateTime(current.scheduled_at))}</span>
            </div>
            <h2 class="telemost-topic">${escapeHtml(current.topic)}</h2>
            <p class="telemost-notes">${escapeHtml(current.telemost_url)}</p>
          </div>
          <div class="telemost-actions">
            <button type="button" class="btn btn-primary" id="ov-manage-lessons">
              ${icons.video(16)}<span>Управлять занятиями</span>
            </button>
          </div>
        </article>
      `
          : ""
      }

      <div class="grid-2">
        <section class="card stack-sm">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <h2>Новые ответы на ДЗ</h2>
            <button type="button" class="btn btn-secondary btn-sm" id="ov-goto-hw">Проверить</button>
          </div>
          ${
            pendingSubs.length === 0
              ? `<p class="section-desc">Все присланные домашние задания уже проверены.</p>`
              : pendingSubs
                  .slice(0, 4)
                  .map(
                    (s) => `
                  <div class="list-row">
                    <div>
                      <div style="font-weight:600;">${escapeHtml(s.student_name)}</div>
                      <div class="field-hint">${escapeHtml(s.homework_title)}</div>
                    </div>
                    <span class="badge badge-warning">Ждёт оценки</span>
                  </div>
                `
                  )
                  .join("")
          }
        </section>

        <section class="card stack-sm">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <h2>Быстрые действия</h2>
          </div>
          <div class="stack-sm">
            <button type="button" class="btn btn-secondary" id="ov-add-lesson">${icons.video(16)}<span>Обновить ссылку Телемоста и тему урока</span></button>
            <button type="button" class="btn btn-secondary" id="ov-add-pdf">${icons.upload(16)}<span>Загрузить PDF-конспект в архив</span></button>
            <button type="button" class="btn btn-secondary" id="ov-add-exam">${icons.exam(16)}<span>Настроить вариант ОГЭ / ЕГЭ</span></button>
          </div>
        </section>
      </div>
    `;

    root.querySelector("#ov-manage-lessons")?.addEventListener("click", () => setActiveTab("lessons"));
    root.querySelector("#ov-add-lesson")?.addEventListener("click", () => setActiveTab("lessons"));
    root.querySelector("#ov-add-pdf")?.addEventListener("click", () => setActiveTab("archives"));
    root.querySelector("#ov-goto-hw")?.addEventListener("click", () => setActiveTab("homeworks"));
    root.querySelector("#ov-add-exam")?.addEventListener("click", () => setActiveTab("exams"));
  } catch (err) {
    root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки</h3><p>${escapeHtml(err.message)}</p></div>`;
  }
}
