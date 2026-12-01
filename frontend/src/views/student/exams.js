import { api } from "../../api/client.js";
import { renderExamRunner } from "../../components/examRunner.js";
import { getState, setViewContext } from "../../state/store.js";
import { escapeHtml, icons } from "../../utils/dom.js";
import { formatDateOnly, formatDateTime, pluralize } from "../../utils/format.js";

export async function renderStudentExams(root) {
  let variants = [];
  let attempts = [];
  let selectedVariantId = null;
  let runningVariantId = null;

  const load = async () => {
    try {
      const { studentName } = getState();
      const [vRes, aRes] = await Promise.all([
        api.getExams("student"),
        api.getAttempts({ studentName }),
      ]);
      variants = vRes.items || [];
      attempts = aRes.items || [];
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки вариантов</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const renderDetail = (variant) => {
    setViewContext("Тренировочные варианты", `открыт вариант «${variant.title}» (${variant.exam_type})`);
    const variantAttempts = attempts.filter((a) => a.variant_id === variant.id);

    root.innerHTML = `
      <div class="stack-md">
        <div class="detail-topbar">
          <button type="button" class="btn btn-secondary btn-sm" id="exam-back-btn">
            ${icons.arrowLeft(15)}<span>К списку вариантов</span>
          </button>
        </div>

        <article class="detail-panel">
          <div style="display:flex; align-items:center; flex-wrap:wrap; gap:8px;">
            <span class="badge badge-gold">${escapeHtml(variant.exam_type)}</span>
            <span class="badge badge-neutral">${escapeHtml(variant.subject)}</span>
          </div>

          <h2>${escapeHtml(variant.title)}</h2>

          <div class="param-grid">
            <div class="param-item">
              <span class="param-label">Формат</span>
              <span class="param-value">${escapeHtml(variant.exam_type)}</span>
            </div>
            <div class="param-item">
              <span class="param-label">Заданий</span>
              <span class="param-value tabular">${pluralize(variant.question_count, "задание", "задания", "заданий")}</span>
            </div>
            <div class="param-item">
              <span class="param-label">Максимум баллов</span>
              <span class="param-value tabular">${variant.total_points} б.</span>
            </div>
            <div class="param-item">
              <span class="param-label">Время</span>
              <span class="param-value tabular">${variant.duration_min} мин</span>
            </div>
          </div>

          ${variant.description ? `<p style="color:var(--ink-secondary);">${escapeHtml(variant.description)}</p>` : ""}

          <div>
            <button
              type="button"
              class="btn btn-primary"
              id="start-variant-btn"
              ${variant.question_count === 0 ? "disabled" : ""}
            >
              ${icons.exam(16)}
              <span>${variant.question_count === 0 ? "Задания ещё добавляются" : "Начать выполнение варианта"}</span>
            </button>
          </div>
        </article>

        ${
          variantAttempts.length > 0
            ? `
          <section class="card stack-sm">
            <h3>Ваши попытки по этому варианту</h3>
            ${variantAttempts
              .map(
                (a) => `
              <div class="list-row">
                <div>
                  <div class="tabular" style="font-weight:600;">${escapeHtml(formatDateTime(a.submitted_at))}</div>
                  ${a.teacher_comment ? `<div class="field-hint">${escapeHtml(a.teacher_comment)}</div>` : ""}
                </div>
                <span class="badge ${a.status === "pending_review" ? "badge-warning" : "badge-success"} tabular">
                  ${a.total_score} / ${a.max_score} б.
                </span>
              </div>
            `
              )
              .join("")}
          </section>
        `
            : ""
        }
      </div>
    `;

    root.querySelector("#exam-back-btn")?.addEventListener("click", () => {
      selectedVariantId = null;
      draw();
    });

    root.querySelector("#start-variant-btn")?.addEventListener("click", () => {
      runningVariantId = variant.id;
      draw();
    });
  };

  const draw = () => {
    if (runningVariantId !== null) {
      const activeVar = variants.find((v) => v.id === runningVariantId);
      setViewContext("Тренировочные варианты", `прохождение теста «${activeVar?.title || runningVariantId}»`);
      renderExamRunner(root, runningVariantId, () => {
        runningVariantId = null;
        selectedVariantId = null;
        load();
      });
      return;
    }

    if (selectedVariantId !== null) {
      const found = variants.find((v) => v.id === selectedVariantId);
      if (found) {
        renderDetail(found);
        return;
      }
      selectedVariantId = null;
    }
    setViewContext("Тренировочные варианты", "список вариантов");

    if (variants.length === 0) {
      root.innerHTML = `
        <div class="empty-state">
          <h3>Вариантов пока нет</h3>
          <p>Когда преподаватель опубликует тренировочный вариант или проверочную работу, карточка появится здесь.</p>
        </div>
      `;
      return;
    }

    root.innerHTML = `
      <div class="cards-grid">
        ${variants
          .map((v, idx) => {
            const typeBadgeClass =
              v.exam_type === "ЕГЭ" ? "badge-gold" : v.exam_type === "ОГЭ" ? "badge-accent" : "badge-success";
            const doneCount = attempts.filter((a) => a.variant_id === v.id).length;
            return `
              <button type="button" class="entity-card" data-open-variant="${v.id}">
                <div class="entity-card-top">
                  <span class="entity-index">№ ${String(idx + 1).padStart(2, "0")}</span>
                  <span class="badge ${typeBadgeClass}">${escapeHtml(v.exam_type)}</span>
                </div>
                <div class="entity-card-title">${escapeHtml(v.title)}</div>
                <div class="entity-card-foot">
                  <span class="tabular">${doneCount > 0 ? `Пройдено: ${doneCount}` : escapeHtml(formatDateOnly(v.created_at))}</span>
                  <span class="entity-card-arrow"><span>Открыть</span>${icons.arrowRight(14)}</span>
                </div>
              </button>
            `;
          })
          .join("")}
      </div>
    `;

    root.querySelectorAll("[data-open-variant]").forEach((card) => {
      card.addEventListener("click", () => {
        selectedVariantId = Number(card.getAttribute("data-open-variant"));
        draw();
      });
    });
  };

  await load();
}
