import { api } from "../api/client.js";
import { getState } from "../state/store.js";
import { escapeHtml, icons, toast } from "../utils/dom.js";

export async function renderExamRunner(root, variantId, onExit) {
  root.innerHTML = `<div class="card-subtle" role="status">Открытие варианта...</div>`;

  let detail;
  try {
    detail = await api.getExamDetail(variantId, "student");
  } catch (err) {
    root.innerHTML = `
      <div class="empty-state">
        <h3>Не удалось загрузить вариант</h3>
        <p>${escapeHtml(err.message)}</p>
        <button type="button" class="btn btn-secondary" id="runner-back-err">Вернуться к списку</button>
      </div>
    `;
    root.querySelector("#runner-back-err")?.addEventListener("click", onExit);
    return;
  }

  let remainingSec = (detail.duration_min || 45) * 60;
  let timerId = null;
  let resultData = null;

  const formatTimer = (sec) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  };

  const stopTimer = () => {
    if (timerId) {
      clearInterval(timerId);
      timerId = null;
    }
  };

  const renderForm = () => {
    const { studentName } = getState();
    const questions = detail.questions || [];

    root.innerHTML = `
      <div class="stack-md">
        <div class="card" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:16px;">
          <div>
            <div style="display:flex; gap:8px; align-items:center; margin-bottom:6px;">
              <span class="badge badge-gold">${escapeHtml(detail.exam_type)}</span>
              <span class="badge badge-neutral">${escapeHtml(detail.subject)}</span>
            </div>
            <h2>${escapeHtml(detail.title)}</h2>
            ${detail.description ? `<p class="section-desc">${escapeHtml(detail.description)}</p>` : ""}
          </div>
          <div style="display:flex; align-items:center; gap:12px;">
            <div class="stat-chip">
              ${icons.clock(16)}
              <span class="stat-chip-val tabular" id="exam-timer">${formatTimer(remainingSec)}</span>
            </div>
            <button type="button" class="btn btn-secondary btn-sm" id="runner-exit-btn">Выйти</button>
          </div>
        </div>

        ${
          questions.length === 0
            ? `<div class="empty-state"><p>Преподаватель ещё не добавил задания в этот вариант.</p></div>`
            : `
          <form id="exam-attempt-form" class="stack-md">
            <div class="card">
              <div class="field" style="max-width: 340px;">
                <label for="runner-student-name">Имя ученика</label>
                <input id="runner-student-name" class="input" required value="${escapeHtml(studentName)}" />
              </div>
            </div>

            ${questions
              .map((q, idx) => {
                const qName = `q_${q.id}`;
                let inputHtml = "";
                if (q.question_type === "single_choice") {
                  inputHtml = `
                    <div class="stack-sm">
                      ${(q.options || [])
                        .map(
                          (opt) => `
                        <label class="option-label">
                          <input type="radio" name="${qName}" value="${escapeHtml(opt)}" />
                          <span>${escapeHtml(opt)}</span>
                        </label>
                      `
                        )
                        .join("")}
                    </div>
                  `;
                } else if (q.question_type === "short_answer") {
                  inputHtml = `
                    <div class="field" style="max-width: 320px;">
                      <label for="input_${q.id}">Краткий ответ</label>
                      <input id="input_${q.id}" name="${qName}" class="input" placeholder="Число или слово" />
                    </div>
                  `;
                } else {
                  inputHtml = `
                    <div class="field">
                      <label for="input_${q.id}">Развёрнутое решение (проверяет преподаватель)</label>
                      <textarea id="input_${q.id}" name="${qName}" class="textarea" placeholder="Приведите ход решения и ответ"></textarea>
                    </div>
                  `;
                }

                return `
                  <article class="question-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; gap:12px;">
                      <strong>Задание ${idx + 1}</strong>
                      <span class="badge badge-neutral tabular">Макс. ${q.points} б.</span>
                    </div>
                    <p>${escapeHtml(q.prompt)}</p>
                    ${inputHtml}
                  </article>
                `;
              })
              .join("")}

            <div style="display:flex; justify-content:flex-end; gap:12px;">
              <button type="submit" class="btn btn-primary" id="submit-exam-btn">
                Завершить и отправить ответы
              </button>
            </div>
          </form>
        `
        }
      </div>
    `;

    root.querySelector("#runner-exit-btn")?.addEventListener("click", () => {
      stopTimer();
      onExit();
    });

    const timerEl = root.querySelector("#exam-timer");
    if (questions.length > 0 && !timerId) {
      timerId = setInterval(() => {
        if (remainingSec > 0) {
          remainingSec -= 1;
          if (timerEl) timerEl.textContent = formatTimer(remainingSec);
        } else {
          stopTimer();
        }
      }, 1000);
    }

    root.querySelector("#exam-attempt-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const form = e.currentTarget;
      const submitBtn = form.querySelector("#submit-exam-btn");
      submitBtn.disabled = true;

      const answers = {};
      for (const q of questions) {
        const el = form.elements[`q_${q.id}`];
        if (!el) {
          answers[String(q.id)] = "";
        } else if (el instanceof RadioNodeList) {
          answers[String(q.id)] = el.value || "";
        } else {
          answers[String(q.id)] = el.value || "";
        }
      }

      const nameVal = form.querySelector("#runner-student-name")?.value?.trim() || studentName;

      try {
        resultData = await api.submitAttempt(detail.id, {
          student_name: nameVal,
          answers,
        });
        stopTimer();
        toast("Ответы отправлены", "success");
        renderResult();
      } catch (err) {
        submitBtn.disabled = false;
        toast(err.message, "error");
      }
    });
  };

  const renderResult = () => {
    const breakdown = resultData.breakdown || [];
    const pendingManual = resultData.status === "pending_review";

    root.innerHTML = `
      <div class="stack-md">
        <div class="card">
          <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:16px;">
            <div>
              <div style="display:flex; gap:8px; margin-bottom:8px;">
                <span class="badge ${pendingManual ? "badge-warning" : "badge-success"}">
                  ${pendingManual ? "Тестовая часть проверена · развёрнутые задания проверит преподаватель" : "Вариант проверен"}
                </span>
              </div>
              <h2>${escapeHtml(detail.title)}</h2>
              <p class="section-desc">
                ${pendingManual ? "Предварительный результат:" : "Набрано баллов:"} <strong class="tabular">${resultData.auto_score} из ${resultData.max_score}</strong>.
              </p>
            </div>
            <button type="button" class="btn btn-primary" id="result-done-btn">К списку вариантов</button>
          </div>
        </div>

        <div class="stack-sm">
          ${breakdown
            .map((item, idx) => {
              let badgeClass = "badge-neutral";
              let statusLabel = "На проверке у преподавателя";
              if (item.is_correct === true) {
                badgeClass = "badge-success";
                statusLabel = `Верно (${item.earned_points}/${item.max_points} б.)`;
              } else if (item.is_correct === false) {
                badgeClass = "badge-danger";
                statusLabel = `Ошибка (0/${item.max_points} б.)`;
              }
              return `
                <article class="question-card">
                  <div style="display:flex; justify-content:space-between; align-items:center; gap:12px;">
                    <strong>Задание ${idx + 1}</strong>
                    <span class="badge ${badgeClass}">${statusLabel}</span>
                  </div>
                  <p>${escapeHtml(item.prompt)}</p>
                  <div style="font-size:0.9rem; color: var(--ink-secondary);">
                    <div>Ваш ответ: <strong>${escapeHtml(item.student_answer || "— не указан —")}</strong></div>
                    ${
                      item.correct_answer
                        ? `<div>Эталон: <strong class="tabular">${escapeHtml(item.correct_answer)}</strong></div>`
                        : ""
                    }
                    ${
                      item.explanation
                        ? `<div style="margin-top:6px; padding-top:6px; border-top:1px solid var(--border-subtle);">Разбор: ${escapeHtml(item.explanation)}</div>`
                        : ""
                    }
                  </div>
                </article>
              `;
            })
            .join("")}
        </div>
      </div>
    `;

    root.querySelector("#result-done-btn")?.addEventListener("click", onExit);
  };

  renderForm();
}
