import { api } from "../../api/client.js";
import { getState, setActiveTab, setBadges, setViewContext } from "../../state/store.js";
import { escapeHtml, icons } from "../../utils/dom.js";
import { formatDateTime } from "../../utils/format.js";

export async function renderStudentDashboard(root) {
  let currentLesson = null;
  let showDetail = false;

  const load = async () => {
    try {
      const { studentName } = getState();
      const [lessonsData, hwData] = await Promise.all([
        api.getLessons(),
        api.getHomeworks(studentName),
      ]);
      currentLesson = lessonsData.current || null;
      setBadges({ actualHomeworks: hwData.counts?.actual ?? 0 });
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки занятия</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const renderDetail = (lesson) => {
    setViewContext("Занятие", `урок «${lesson.topic}» (${lesson.subject})`);
    const statusLabel =
      lesson.status === "live"
        ? "Идёт сейчас · Телемост"
        : "Ближайшее занятие";
    const badgeClass = lesson.status === "live" ? "badge-accent" : "badge-warning";

    root.innerHTML = `
      <div class="stack-md">
        <div class="detail-topbar">
          <button type="button" class="btn btn-secondary btn-sm" id="lesson-back-btn">
            ${icons.arrowLeft(15)}<span>Назад к занятию</span>
          </button>
        </div>

        <article class="detail-panel">
          <div style="display:flex; align-items:center; flex-wrap:wrap; gap:10px;">
            <span class="badge ${badgeClass}">
              ${lesson.status === "live" ? '<span class="live-dot" aria-hidden="true"></span>' : ""}
              ${statusLabel}
            </span>
            <span class="badge badge-neutral">${escapeHtml(lesson.subject)}</span>
          </div>

          <h2>${escapeHtml(lesson.topic)}</h2>

          <div class="param-grid">
            <div class="param-item">
              <span class="param-label">Дата и время</span>
              <span class="param-value tabular">${escapeHtml(formatDateTime(lesson.scheduled_at))}</span>
            </div>
            <div class="param-item">
              <span class="param-label">Длительность</span>
              <span class="param-value tabular">${lesson.duration_min} мин</span>
            </div>
            <div class="param-item">
              <span class="param-label">Преподаватель</span>
              <span class="param-value">${escapeHtml(lesson.teacher_name)}</span>
            </div>
          </div>

          ${
            lesson.notes
              ? `<div>
                  <h3 style="margin-bottom:6px;">Заметка к занятию</h3>
                  <p style="color:var(--ink-secondary);">${escapeHtml(lesson.notes)}</p>
                </div>`
              : ""
          }

          <div style="display:flex; align-items:center; flex-wrap:wrap; gap:14px; padding-top:8px; border-top:1px solid var(--border-subtle);">
            <a
              class="btn btn-primary"
              href="${escapeHtml(lesson.telemost_url)}"
              target="_blank"
              rel="noopener noreferrer"
            >
              ${icons.video(18)}
              <span>Подключиться к Телемосту</span>
              ${icons.external(15)}
            </a>
          </div>
        </article>

        <div>
          <button type="button" class="btn btn-secondary" id="goto-archive-btn">
            ${icons.pdf(16)}<span>Перейти в архив</span>
          </button>
        </div>
      </div>
    `;

    root.querySelector("#lesson-back-btn")?.addEventListener("click", () => {
      showDetail = false;
      draw();
    });

    root.querySelector("#goto-archive-btn")?.addEventListener("click", () => {
      setActiveTab("archives");
    });
  };

  const draw = () => {
    if (showDetail && currentLesson) {
      renderDetail(currentLesson);
      return;
    }
    setViewContext("Занятие", currentLesson ? `текущий урок: ${currentLesson.topic}` : "список");

    if (!currentLesson) {
      root.innerHTML = `
        <div class="stack-md">
          <div class="empty-state">
            <h3>Активного занятия сейчас нет</h3>
            <p>Новое занятие появится здесь, когда преподаватель опубликует ссылку. Конспекты прошлых уроков лежат в архиве.</p>
          </div>
          <div>
            <button type="button" class="btn btn-secondary" id="goto-archive-btn">
              ${icons.pdf(16)}<span>Перейти в архив</span>
            </button>
          </div>
        </div>
      `;
      root.querySelector("#goto-archive-btn")?.addEventListener("click", () => {
        setActiveTab("archives");
      });
      return;
    }

    const isLive = currentLesson.status === "live";
    const statusText = isLive ? "Идёт сейчас" : "Ближайшее";
    const badgeClass = isLive ? "badge-accent" : "badge-warning";

    root.innerHTML = `
      <div class="stack-md">
        <div style="max-width: 520px;">
          <button
            type="button"
            class="entity-card ${isLive ? "entity-card--live" : ""}"
            data-open-lesson="${currentLesson.id}"
          >
            <div class="entity-card-top">
              <span class="entity-index">${icons.video(14)}<span>${escapeHtml(currentLesson.subject)}</span></span>
              <span class="badge ${badgeClass}">
                ${isLive ? '<span class="live-dot" aria-hidden="true"></span>' : ""}
                ${statusText}
              </span>
            </div>
            <div class="entity-card-title">${escapeHtml(currentLesson.topic)}</div>
            <div class="entity-card-foot">
              <span class="tabular">${escapeHtml(formatDateTime(currentLesson.scheduled_at))}</span>
              <span class="entity-card-arrow"><span>Открыть</span>${icons.arrowRight(14)}</span>
            </div>
          </button>
        </div>

        <div>
          <button type="button" class="btn btn-secondary" id="goto-archive-btn">
            ${icons.pdf(16)}<span>Перейти в архив</span>
          </button>
        </div>
      </div>
    `;

    root.querySelector("[data-open-lesson]")?.addEventListener("click", () => {
      showDetail = true;
      draw();
    });

    root.querySelector("#goto-archive-btn")?.addEventListener("click", () => {
      setActiveTab("archives");
    });
  };

  await load();
}
