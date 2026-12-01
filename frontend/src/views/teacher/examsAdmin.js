import { api } from "../../api/client.js";
import { escapeHtml, icons, toast } from "../../utils/dom.js";
import { formatDateTime, pluralize } from "../../utils/format.js";

export async function renderTeacherExams(root) {
  let subTab = "variants"; // "variants" | "attempts"
  let selectedVariantId = null;
  let editingQuestionId = null;
  let showCreateVariant = false;
  let variants = [];
  let variantDetail = null;
  let attempts = [];

  const load = async () => {
    try {
      const [vRes, aRes] = await Promise.all([api.getExams("teacher"), api.getAttempts()]);
      variants = vRes.items || [];
      attempts = aRes.items || [];
      if (selectedVariantId !== null) {
        try {
          variantDetail = await api.getExamDetail(selectedVariantId, "teacher");
        } catch {
          selectedVariantId = null;
          variantDetail = null;
        }
      }
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки вариантов</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const renderVariantBuilder = () => {
    const qList = variantDetail.questions || [];

    return `
      <div class="stack-md">
        <div class="detail-topbar">
          <button type="button" class="btn btn-secondary btn-sm" id="back-to-variants">
            ${icons.arrowLeft(15)}<span>К списку вариантов</span>
          </button>
          <button type="button" class="btn btn-danger btn-sm" id="delete-variant-btn">
            ${icons.trash(15)}<span>Удалить вариант</span>
          </button>
        </div>

        <section class="card stack-md">
          <h2>Параметры варианта</h2>
          <form id="edit-variant-form" class="form-grid">
            <div class="field">
              <label for="ed-ex-title">Название варианта</label>
              <input id="ed-ex-title" name="title" class="input" required value="${escapeHtml(variantDetail.title)}" />
            </div>
            <div class="field">
              <label for="ed-ex-type">Формат работы</label>
              <select id="ed-ex-type" name="exam_type" class="select">
                <option value="ЕГЭ" ${variantDetail.exam_type === "ЕГЭ" ? "selected" : ""}>ЕГЭ</option>
                <option value="ОГЭ" ${variantDetail.exam_type === "ОГЭ" ? "selected" : ""}>ОГЭ</option>
                <option value="Проверочная" ${variantDetail.exam_type === "Проверочная" ? "selected" : ""}>Проверочная</option>
              </select>
            </div>
            <div class="field">
              <label for="ed-ex-subj">Предмет</label>
              <input id="ed-ex-subj" name="subject" class="input" required value="${escapeHtml(variantDetail.subject)}" />
            </div>
            <div class="field">
              <label for="ed-ex-dur">Время на выполнение (мин)</label>
              <input id="ed-ex-dur" name="duration_min" class="input" type="number" min="5" max="360" required value="${variantDetail.duration_min}" />
            </div>
            <div class="field">
              <label for="ed-ex-pub">Публикация</label>
              <select id="ed-ex-pub" name="is_published" class="select">
                <option value="1" ${variantDetail.is_published ? "selected" : ""}>Опубликован (виден ученикам)</option>
                <option value="0" ${!variantDetail.is_published ? "selected" : ""}>Скрыт (черновик)</option>
              </select>
            </div>
            <div class="field form-grid-full">
              <label for="ed-ex-desc">Описание для ученика</label>
              <input id="ed-ex-desc" name="description" class="input" value="${escapeHtml(variantDetail.description || "")}" />
            </div>
            <div class="form-grid-full" style="display:flex; justify-content:flex-end;">
              <button type="submit" class="btn btn-primary btn-sm" id="save-variant-btn">
                ${icons.check(15)}<span>Сохранить параметры варианта</span>
              </button>
            </div>
          </form>
        </section>

        <section class="stack-sm">
          <h3>Задания в варианте (${qList.length})</h3>
          ${
            qList.length === 0
              ? `<div class="empty-state"><p>Заданий пока нет. Добавьте первое ниже.</p></div>`
              : qList
                  .map((q, idx) => {
                    const isEditing = editingQuestionId === q.id;
                    if (isEditing) {
                      return `
                        <form class="card stack-md" data-edit-q-form="${q.id}">
                          <div style="display:flex; justify-content:space-between; align-items:center;">
                            <strong>Редактирование задания № ${q.order_index}</strong>
                            <button type="button" class="btn btn-ghost btn-sm" data-cancel-q="${q.id}">Отмена</button>
                          </div>
                          <div class="form-grid">
                            <div class="field">
                              <label for="eq-type-${q.id}">Тип задания</label>
                              <select id="eq-type-${q.id}" name="question_type" class="select" data-eq-type="${q.id}">
                                <option value="short_answer" ${q.question_type === "short_answer" ? "selected" : ""}>Краткий ответ</option>
                                <option value="single_choice" ${q.question_type === "single_choice" ? "selected" : ""}>Выбор ответа</option>
                                <option value="detailed" ${q.question_type === "detailed" ? "selected" : ""}>Развёрнутое решение</option>
                              </select>
                            </div>
                            <div class="field">
                              <label for="eq-order-${q.id}">Номер по порядку</label>
                              <input id="eq-order-${q.id}" name="order_index" class="input" type="number" min="1" max="500" value="${q.order_index}" />
                            </div>
                            <div class="field">
                              <label for="eq-points-${q.id}">Максимум баллов</label>
                              <input id="eq-points-${q.id}" name="points" class="input" type="number" min="1" max="20" value="${q.points}" />
                            </div>
                            <div class="field form-grid-full">
                              <label for="eq-prompt-${q.id}">Формулировка задания</label>
                              <textarea id="eq-prompt-${q.id}" name="prompt" class="textarea" required>${escapeHtml(q.prompt)}</textarea>
                            </div>
                            <div class="field form-grid-full" id="eq-opts-wrap-${q.id}" style="display:${q.question_type === "single_choice" ? "flex" : "none"};">
                              <label for="eq-opts-${q.id}">Варианты ответа (каждый с новой строки)</label>
                              <textarea id="eq-opts-${q.id}" name="options_raw" class="textarea">${escapeHtml((q.options || []).join("\n"))}</textarea>
                            </div>
                            <div class="field">
                              <label for="eq-correct-${q.id}">Правильный ответ / эталон</label>
                              <input id="eq-correct-${q.id}" name="correct_answer" class="input" value="${escapeHtml(q.correct_answer || "")}" />
                            </div>
                            <div class="field">
                              <label for="eq-expl-${q.id}">Пояснение</label>
                              <input id="eq-expl-${q.id}" name="explanation" class="input" value="${escapeHtml(q.explanation || "")}" />
                            </div>
                          </div>
                          <div style="display:flex; justify-content:space-between; gap:8px;">
                            <button type="button" class="btn btn-danger btn-sm" data-del-q="${q.id}">${icons.trash(14)}<span>Удалить</span></button>
                            <button type="submit" class="btn btn-primary btn-sm" data-save-q="${q.id}">${icons.check(14)}<span>Сохранить задание</span></button>
                          </div>
                        </form>
                      `;
                    }

                    return `
                      <article class="question-card">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:12px;">
                          <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
                            <strong>№ ${q.order_index || idx + 1}</strong>
                            <span class="badge badge-neutral">
                              ${q.question_type === "single_choice" ? "Выбор ответа" : q.question_type === "short_answer" ? "Краткий ответ" : "Развёрнутый"}
                            </span>
                            <span class="badge badge-neutral tabular">${q.points} б.</span>
                          </div>
                          <div style="display:flex; gap:6px;">
                            <button type="button" class="btn btn-secondary btn-sm" data-edit-q="${q.id}">Редактировать</button>
                            <button type="button" class="btn btn-danger btn-sm" data-del-q="${q.id}" aria-label="Удалить задание">${icons.trash(14)}</button>
                          </div>
                        </div>
                        <p>${escapeHtml(q.prompt)}</p>
                        ${q.options?.length ? `<p class="field-hint">Варианты: ${escapeHtml(q.options.join(" | "))}</p>` : ""}
                        ${q.correct_answer ? `<p class="field-hint">Эталон: <strong>${escapeHtml(q.correct_answer)}</strong></p>` : ""}
                      </article>
                    `;
                  })
                  .join("")
          }
        </section>

        <section class="card stack-md">
          <h3>Добавить новое задание</h3>
          <form id="add-question-form" class="form-grid">
            <div class="field">
              <label for="q-type">Тип задания</label>
              <select id="q-type" name="question_type" class="select">
                <option value="short_answer">Краткий ответ (автопроверка)</option>
                <option value="single_choice">Один вариант ответа (автопроверка)</option>
                <option value="detailed">Развёрнутое решение (проверка учителем)</option>
              </select>
            </div>
            <div class="field">
              <label for="q-points">Максимум баллов</label>
              <input id="q-points" name="points" class="input" type="number" min="1" max="20" value="1" />
            </div>
            <div class="field form-grid-full">
              <label for="q-prompt">Формулировка задания</label>
              <textarea id="q-prompt" name="prompt" class="textarea" required placeholder="Текст задачи или вопроса"></textarea>
            </div>
            <div class="field form-grid-full" id="q-options-wrap" style="display:none;">
              <label for="q-options">Варианты ответа (каждый с новой строки)</label>
              <textarea id="q-options" name="options_raw" class="textarea" placeholder="Вариант A&#10;Вариант B&#10;Вариант C&#10;Вариант D"></textarea>
            </div>
            <div class="field">
              <label for="q-correct">Правильный ответ / эталон</label>
              <input id="q-correct" name="correct_answer" class="input" placeholder="Для развёрнутой части можно указать критерий" />
            </div>
            <div class="field">
              <label for="q-expl">Пояснение (показывается после сдачи)</label>
              <input id="q-expl" name="explanation" class="input" placeholder="Короткий разбор решения" />
            </div>
            <div class="form-grid-full" style="display:flex; justify-content:flex-end;">
              <button type="submit" class="btn btn-primary btn-sm">${icons.plus(15)}<span>Добавить задание</span></button>
            </div>
          </form>
        </section>
      </div>
    `;
  };

  const renderVariantsList = () => `
    <div class="stack-lg">
      <div class="toolbar">
        <span class="field-hint">Нажмите на карточку варианта, чтобы редактировать его параметры и задания.</span>
        <button type="button" class="btn btn-primary btn-sm" id="toggle-create-variant">
          ${icons.plus(15)}<span>${showCreateVariant ? "Скрыть форму" : "Создать вариант"}</span>
        </button>
      </div>

      ${
        showCreateVariant
          ? `
        <section class="card stack-md">
          <h2>Новый тренировочный вариант</h2>
          <form id="create-variant-form" class="form-grid">
            <div class="field">
              <label for="ex-title">Название варианта</label>
              <input id="ex-title" name="title" class="input" required placeholder="Например, Вариант ЕГЭ №5" />
            </div>
            <div class="field">
              <label for="ex-type">Формат работы</label>
              <select id="ex-type" name="exam_type" class="select">
                <option value="ЕГЭ">ЕГЭ</option>
                <option value="ОГЭ">ОГЭ</option>
                <option value="Проверочная">Проверочная</option>
              </select>
            </div>
            <div class="field">
              <label for="ex-subject">Предмет</label>
              <input id="ex-subject" name="subject" class="input" required placeholder="Математика (профиль)" />
            </div>
            <div class="field">
              <label for="ex-dur">Время на выполнение (мин)</label>
              <input id="ex-dur" name="duration_min" class="input" type="number" min="5" max="360" value="45" />
            </div>
            <div class="field form-grid-full">
              <label for="ex-desc">Описание для ученика</label>
              <input id="ex-desc" name="description" class="input" placeholder="Темы, входящие в подборку" />
            </div>
            <div class="form-grid-full" style="display:flex; justify-content:flex-end;">
              <button type="submit" class="btn btn-primary">${icons.plus(16)}<span>Создать вариант</span></button>
            </div>
          </form>
        </section>
      `
          : ""
      }

      ${
        variants.length === 0
          ? `<div class="empty-state"><p>Варианты ещё не созданы.</p></div>`
          : `
        <div class="cards-grid">
          ${variants
            .map(
              (v) => `
            <button type="button" class="entity-card" data-open-builder="${v.id}">
              <div class="entity-card-top">
                <span class="badge badge-gold">${escapeHtml(v.exam_type)}</span>
                <span class="badge ${v.is_published ? "badge-success" : "badge-neutral"}">
                  ${v.is_published ? "Опубликован" : "Скрыт"}
                </span>
              </div>
              <div class="entity-card-title">${escapeHtml(v.title)}</div>
              <div class="entity-card-foot">
                <span class="tabular">${pluralize(v.question_count, "задание", "задания", "заданий")} · ${v.total_points} б.</span>
                <span class="entity-card-arrow"><span>Редактировать</span>${icons.arrowRight(14)}</span>
              </div>
            </button>
          `
            )
            .join("")}
        </div>
      `
      }
    </div>
  `;

  const renderAttemptsList = () => `
    <div class="stack-md">
      ${
        attempts.length === 0
          ? `<div class="empty-state"><h3>Попыток прохождения пока нет</h3><p>Результаты учеников появятся здесь сразу после завершения варианта.</p></div>`
          : attempts
              .map((a) => {
                const isPending = a.status === "pending_review";
                return `
                <article class="hw-card card">
                  <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:12px; margin-bottom:10px;">
                    <div>
                      <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:6px;">
                        <span class="badge badge-gold">${escapeHtml(a.exam_type)}</span>
                        <span class="badge ${isPending ? "badge-warning" : "badge-success"}">
                          ${isPending ? "Ждёт проверки 2-й части" : "Проверено"}
                        </span>
                        <span class="badge badge-neutral tabular">Итого: ${a.total_score} / ${a.max_score} б.</span>
                      </div>
                      <h3>${escapeHtml(a.student_name)} · ${escapeHtml(a.variant_title)}</h3>
                    </div>
                    <span class="field-hint tabular">${escapeHtml(formatDateTime(a.submitted_at))}</span>
                  </div>

                  <div class="field-hint" style="margin-bottom:10px;">
                    Автопроверка: <strong class="tabular">${a.auto_score} б.</strong> · Ручная оценка: <strong class="tabular">${a.manual_score} б.</strong>
                  </div>

                  <form class="hw-submit-box" data-review-attempt="${a.id}">
                    <div class="form-grid">
                      <div class="field">
                        <label for="att-manual-${a.id}">Дополнительные баллы (за развёрнутую часть)</label>
                        <input id="att-manual-${a.id}" name="manual_score" class="input" type="number" min="0" max="${a.max_score}" value="${a.manual_score}" />
                      </div>
                      <div class="field">
                        <label for="att-comment-${a.id}">Комментарий преподавателя</label>
                        <input id="att-comment-${a.id}" name="teacher_comment" class="input" value="${escapeHtml(a.teacher_comment)}" placeholder="Разбор ошибок или похвала" />
                      </div>
                    </div>
                    <div style="display:flex; justify-content:flex-end;">
                      <button type="submit" class="btn btn-primary btn-sm">${icons.check(15)}<span>Сохранить оценку</span></button>
                    </div>
                  </form>
                </article>
              `;
              })
              .join("")
      }
    </div>
  `;

  const draw = () => {
    if (selectedVariantId !== null && variantDetail) {
      root.innerHTML = renderVariantBuilder();

      root.querySelector("#back-to-variants")?.addEventListener("click", () => {
        selectedVariantId = null;
        editingQuestionId = null;
        variantDetail = null;
        load();
      });

      root.querySelector("#delete-variant-btn")?.addEventListener("click", async () => {
        try {
          await api.deleteExam(selectedVariantId);
          selectedVariantId = null;
          editingQuestionId = null;
          variantDetail = null;
          toast("Вариант удалён");
          await load();
        } catch (err) {
          toast(err.message, "error");
        }
      });

      root.querySelector("#edit-variant-form")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        const fd = new FormData(e.currentTarget);
        try {
          await api.updateExam(selectedVariantId, {
            title: fd.get("title"),
            exam_type: fd.get("exam_type"),
            subject: fd.get("subject"),
            duration_min: Number(fd.get("duration_min") || 45),
            is_published: fd.get("is_published") === "1",
            description: fd.get("description"),
          });
          toast("Параметры варианта сохранены", "success");
          await load();
        } catch (err) {
          toast(err.message, "error");
        }
      });

      root.querySelectorAll("[data-edit-q]").forEach((btn) => {
        btn.addEventListener("click", () => {
          editingQuestionId = Number(btn.getAttribute("data-edit-q"));
          draw();
        });
      });

      root.querySelectorAll("[data-cancel-q]").forEach((btn) => {
        btn.addEventListener("click", () => {
          editingQuestionId = null;
          draw();
        });
      });

      root.querySelectorAll("[data-eq-type]").forEach((sel) => {
        sel.addEventListener("change", () => {
          const qid = sel.getAttribute("data-eq-type");
          const wrap = root.querySelector(`#eq-opts-wrap-${qid}`);
          if (wrap) wrap.style.display = sel.value === "single_choice" ? "flex" : "none";
        });
      });

      root.querySelectorAll("[data-edit-q-form]").forEach((form) => {
        form.addEventListener("submit", async (e) => {
          e.preventDefault();
          const qid = Number(form.getAttribute("data-edit-q-form"));
          const fd = new FormData(form);
          const qType = fd.get("question_type");
          const payload = {
            question_type: qType,
            order_index: Number(fd.get("order_index") || 1),
            points: Number(fd.get("points") || 1),
            prompt: fd.get("prompt"),
            correct_answer: fd.get("correct_answer"),
            explanation: fd.get("explanation"),
          };
          if (qType === "single_choice") {
            payload.options = String(fd.get("options_raw") || "")
              .split("\n")
              .map((s) => s.trim())
              .filter(Boolean);
          }
          try {
            await api.updateQuestion(qid, payload);
            editingQuestionId = null;
            toast("Задание обновлено", "success");
            await load();
          } catch (err) {
            toast(err.message, "error");
          }
        });
      });

      const typeSelect = root.querySelector("#q-type");
      const optsWrap = root.querySelector("#q-options-wrap");
      typeSelect?.addEventListener("change", () => {
        if (optsWrap) optsWrap.style.display = typeSelect.value === "single_choice" ? "flex" : "none";
      });

      root.querySelector("#add-question-form")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        const fd = new FormData(e.currentTarget);
        const qType = fd.get("question_type");
        const payload = {
          question_type: qType,
          points: Number(fd.get("points") || 1),
          prompt: fd.get("prompt"),
          correct_answer: fd.get("correct_answer"),
          explanation: fd.get("explanation"),
        };
        if (qType === "single_choice") {
          payload.options = String(fd.get("options_raw") || "")
            .split("\n")
            .map((s) => s.trim())
            .filter(Boolean);
        }
        try {
          await api.addQuestion(selectedVariantId, payload);
          toast("Задание добавлено в вариант", "success");
          await load();
        } catch (err) {
          toast(err.message, "error");
        }
      });

      root.querySelectorAll("[data-del-q]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await api.deleteQuestion(Number(btn.getAttribute("data-del-q")));
            if (editingQuestionId === Number(btn.getAttribute("data-del-q"))) {
              editingQuestionId = null;
            }
            toast("Задание удалено");
            await load();
          } catch (err) {
            toast(err.message, "error");
          }
        });
      });
      return;
    }

    const pendingCount = attempts.filter((a) => a.status === "pending_review").length;
    root.innerHTML = `
      <div class="toolbar">
        <div class="segmented" role="tablist">
          <button type="button" class="segmented-btn ${subTab === "variants" ? "is-active" : ""}" data-exam-admin-tab="variants">
            Варианты (${variants.length})
          </button>
          <button type="button" class="segmented-btn ${subTab === "attempts" ? "is-active" : ""}" data-exam-admin-tab="attempts">
            Попытки учеников (${pendingCount} на проверке)
          </button>
        </div>
      </div>
      ${subTab === "variants" ? renderVariantsList() : renderAttemptsList()}
    `;

    root.querySelectorAll("[data-exam-admin-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        subTab = btn.getAttribute("data-exam-admin-tab");
        draw();
      });
    });

    root.querySelector("#toggle-create-variant")?.addEventListener("click", () => {
      showCreateVariant = !showCreateVariant;
      draw();
    });

    root.querySelector("#create-variant-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.currentTarget);
      const payload = Object.fromEntries(fd.entries());
      payload.duration_min = Number(payload.duration_min || 45);
      payload.is_published = true;
      try {
        const created = await api.createExam(payload);
        showCreateVariant = false;
        toast("Вариант создан — добавьте или отредактируйте задания", "success");
        selectedVariantId = created.id;
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    root.querySelectorAll("[data-open-builder]").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedVariantId = Number(btn.getAttribute("data-open-builder"));
        editingQuestionId = null;
        load();
      });
    });

    root.querySelectorAll("[data-review-attempt]").forEach((form) => {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const attemptId = Number(form.getAttribute("data-review-attempt"));
        const fd = new FormData(form);
        try {
          await api.reviewAttempt(attemptId, {
            manual_score: Number(fd.get("manual_score") || 0),
            teacher_comment: fd.get("teacher_comment"),
          });
          toast("Оценка попытки сохранена", "success");
          await load();
        } catch (err) {
          toast(err.message, "error");
        }
      });
    });
  };

  await load();
}
