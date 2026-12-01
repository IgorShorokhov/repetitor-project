import { api } from "../../api/client.js";
import { setBadges } from "../../state/store.js";
import { escapeHtml, icons, toast } from "../../utils/dom.js";
import { formatDateTime, formatFileSize } from "../../utils/format.js";

function renderTeacherAttachments(sub) {
  const list = sub.attachments?.length
    ? sub.attachments
    : sub.file_name
      ? [{ file_name: sub.file_name, file_size: sub.file_size }]
      : [];
  if (list.length === 0) return "";
  return `
    <div class="attachment-grid">
      ${list
        .map((att, idx) => {
          const inlineUrl = `/api/v1/files/submissions/${sub.id}/${idx}`;
          const downloadUrl = `/api/v1/files/submissions/${sub.id}/${idx}?download=1`;
          if (/\.(png|jpe?g|webp|heic)$/i.test(att.file_name || "")) {
            return `
              <a class="attachment-thumb" href="${inlineUrl}" target="_blank" rel="noopener noreferrer">
                <img src="${inlineUrl}" alt="${escapeHtml(att.file_name)}" />
                <span class="attachment-thumb-name">${escapeHtml(att.file_name)}</span>
              </a>
            `;
          }
          return `
            <a class="btn btn-secondary btn-sm" href="${downloadUrl}" download>
              ${icons.download(14)}<span>${escapeHtml(att.file_name)} (${escapeHtml(formatFileSize(att.file_size))})</span>
            </a>
          `;
        })
        .join("")}
    </div>
  `;
}

export async function renderTeacherHomeworks(root) {
  let subTab = "submissions"; // "submissions" | "manage"
  let selectedHwId = null;
  let showCreateHw = false;
  let hwData = null;
  let submissions = [];

  const load = async () => {
    try {
      const [hws, subs] = await Promise.all([api.getHomeworks(), api.getSubmissions()]);
      hwData = hws;
      submissions = subs.items || [];
      const pendingCount = submissions.filter((s) => s.status === "submitted").length;
      setBadges({ pendingSubmissions: pendingCount });
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки ДЗ</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const renderHomeworkEdit = (hw) => {
    const dueVal = (hw.due_at || "").replace("Z", "").slice(0, 16);

    root.innerHTML = `
      <div class="stack-md">
        <div class="detail-topbar">
          <button type="button" class="btn btn-secondary btn-sm" id="t-hw-back">
            ${icons.arrowLeft(15)}<span>К списку ДЗ</span>
          </button>
          <button type="button" class="btn btn-danger btn-sm" id="t-hw-delete">
            ${icons.trash(15)}<span>Удалить задание</span>
          </button>
        </div>

        <article class="detail-panel">
          <h2>Редактирование домашнего задания</h2>
          <form id="edit-hw-form" class="form-grid">
            <div class="field">
              <label for="ed-hw-title">Номер и название</label>
              <input id="ed-hw-title" name="title" class="input" required value="${escapeHtml(hw.title)}" />
            </div>
            <div class="field">
              <label for="ed-hw-subj">Предмет</label>
              <input id="ed-hw-subj" name="subject" class="input" required value="${escapeHtml(hw.subject)}" />
            </div>
            <div class="field">
              <label for="ed-hw-due">Срок сдачи</label>
              <input id="ed-hw-due" name="due_at" class="input" type="datetime-local" required value="${escapeHtml(dueVal)}" />
            </div>
            <div class="field">
              <label for="ed-hw-max">Максимум баллов</label>
              <input id="ed-hw-max" name="max_score" class="input" type="number" min="1" max="100" required value="${hw.max_score}" />
            </div>
            <div class="field">
              <label for="ed-hw-arch">Статус актуальности</label>
              <select id="ed-hw-arch" name="is_archived" class="select">
                <option value="0" ${!hw.is_archived ? "selected" : ""}>Актуальное (по сроку сдачи)</option>
                <option value="1" ${hw.is_archived ? "selected" : ""}>Не актуальное (в архиве)</option>
              </select>
            </div>
            <div class="field">
              <label for="ed-hw-note">Примечание</label>
              <input id="ed-hw-note" name="attachment_note" class="input" value="${escapeHtml(hw.attachment_note || "")}" />
            </div>
            <div class="field form-grid-full">
              <label for="ed-hw-desc">Условия и задачи</label>
              <textarea id="ed-hw-desc" name="description" class="textarea" required>${escapeHtml(hw.description)}</textarea>
            </div>
            <div class="form-grid-full" style="display:flex; justify-content:flex-end;">
              <button type="submit" class="btn btn-primary" id="save-hw-btn">
                ${icons.check(16)}<span>Сохранить изменения</span>
              </button>
            </div>
          </form>
        </article>
      </div>
    `;

    root.querySelector("#t-hw-back")?.addEventListener("click", () => {
      selectedHwId = null;
      draw();
    });

    root.querySelector("#t-hw-delete")?.addEventListener("click", async () => {
      try {
        await api.deleteHomework(hw.id);
        selectedHwId = null;
        toast("Домашнее задание удалено");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    root.querySelector("#edit-hw-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.currentTarget);
      try {
        await api.updateHomework(hw.id, {
          title: fd.get("title"),
          subject: fd.get("subject"),
          due_at: fd.get("due_at"),
          max_score: Number(fd.get("max_score") || 10),
          is_archived: fd.get("is_archived") === "1",
          attachment_note: fd.get("attachment_note"),
          description: fd.get("description"),
        });
        toast("Домашнее задание обновлено", "success");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  };

  const renderSubmissionsPane = () => {
    if (submissions.length === 0) {
      return `<div class="empty-state"><h3>Ответов от учеников пока нет</h3><p>Когда ученики отправят фотографии или PDF с решением, они появятся здесь.</p></div>`;
    }
    return `
      <div class="stack-md">
        ${submissions
          .map((s) => {
            const hasAiSuggestion = Boolean(s.ai_suggested_comment || s.ai_suggested_score !== null);
            const prefillScore =
              s.status === "submitted" && s.ai_suggested_score !== null && s.ai_suggested_score !== undefined
                ? s.ai_suggested_score
                : (s.score ?? s.homework_max_score);
            const prefillStatus =
              s.status === "submitted" && s.ai_suggested_status
                ? s.ai_suggested_status
                : s.status;
            const prefillComment =
              s.status === "submitted" && !s.teacher_comment && s.ai_suggested_comment
                ? s.ai_suggested_comment
                : (s.teacher_comment || "");

            const statusLabel =
              s.status === "reviewed"
                ? `Проверено (${s.score ?? "—"}/${s.homework_max_score} б.)`
                : s.status === "needs_revision"
                  ? "На доработку"
                  : "Ожидает проверки";
            const badgeClass =
              s.status === "reviewed" ? "badge-success" : s.status === "needs_revision" ? "badge-warning" : "badge-accent";
            return `
              <article class="hw-card card">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:12px; margin-bottom:12px;">
                  <div>
                    <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:6px;">
                      <span class="badge ${badgeClass}">${statusLabel}</span>
                      <span class="badge badge-neutral">${escapeHtml(s.homework_subject)}</span>
                      ${hasAiSuggestion && s.status === "submitted" ? `<span class="badge badge-accent">Черновик оценки от ИИ</span>` : ""}
                    </div>
                    <h3>${escapeHtml(s.student_name)} · ${escapeHtml(s.homework_title)}</h3>
                  </div>
                  <span class="field-hint tabular">${escapeHtml(formatDateTime(s.submitted_at))}</span>
                </div>

                ${renderTeacherAttachments(s)}

                ${
                  hasAiSuggestion
                    ? `<div class="feedback-box feedback-box--pending" style="margin-top:12px;">
                        <strong>Предварительная оценка ИИ (ученик её не видит)</strong>
                        <span class="field-hint">Проверьте корректность балла и комментария перед отправкой ученику.</span>
                      </div>`
                    : ""
                }

                <form class="hw-submit-box" style="margin-top:12px;" data-review-sub="${s.id}">
                  <div class="form-grid">
                    <div class="field">
                      <label for="rev-score-${s.id}">Балл (0–${s.homework_max_score})</label>
                      <input id="rev-score-${s.id}" name="score" class="input" type="number" min="0" max="${s.homework_max_score}" value="${prefillScore}" />
                    </div>
                    <div class="field">
                      <label for="rev-status-${s.id}">Решение преподавателя</label>
                      <select id="rev-status-${s.id}" name="status" class="select">
                        <option value="reviewed" ${prefillStatus !== "needs_revision" ? "selected" : ""}>Проверено и зачтено</option>
                        <option value="needs_revision" ${prefillStatus === "needs_revision" ? "selected" : ""}>Отправить на доработку</option>
                      </select>
                    </div>
                    <div class="field form-grid-full">
                      <label for="rev-comment-${s.id}">Комментарий ученику</label>
                      <input id="rev-comment-${s.id}" name="teacher_comment" class="input" value="${escapeHtml(prefillComment)}" placeholder="Что получилось хорошо, а на что обратить внимание" />
                    </div>
                  </div>
                  <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px;">
                    <button type="button" class="btn btn-secondary btn-sm" data-hw-ai-draft="${s.id}">
                      ${icons.assistant(14)}<span>Подготовить оценку ИИ</span>
                    </button>
                    <button type="submit" class="btn btn-primary btn-sm">${icons.check(15)}<span>Сохранить и отправить ученику</span></button>
                  </div>
                </form>
              </article>
            `;
          })
          .join("")}
      </div>
    `;
  };

  const renderManagePane = () => {
    const dueDefault = new Date(Date.now() + 4 * 24 * 3600 * 1000).toISOString().slice(0, 16);
    const actual = hwData.actual || [];
    const past = hwData.past || [];

    const hwCards = (list, isActual) =>
      list
        .map(
          (hw) => `
        <button type="button" class="entity-card" data-edit-hw="${hw.id}">
          <div class="entity-card-top">
            <span class="entity-index">${escapeHtml(hw.subject)}</span>
            <span class="badge ${isActual ? "badge-accent" : "badge-neutral"}">${isActual ? "Актуальное" : "Не актуальное"}</span>
          </div>
          <div class="entity-card-title">${escapeHtml(hw.title)}</div>
          <div class="entity-card-foot">
            <span class="tabular">Сдано: ${hw.submissions_count} · до ${escapeHtml(formatDateTime(hw.due_at))}</span>
            <span class="entity-card-arrow"><span>Редактировать</span>${icons.arrowRight(14)}</span>
          </div>
        </button>
      `
        )
        .join("");

    return `
      <div class="stack-lg">
        <div class="toolbar">
          <span class="field-hint">Нажмите на карточку задания, чтобы изменить условия, срок, баллы или перенести в архив.</span>
          <button type="button" class="btn btn-primary btn-sm" id="toggle-create-hw">
            ${icons.plus(15)}<span>${showCreateHw ? "Скрыть форму" : "Новое ДЗ"}</span>
          </button>
        </div>

        ${
          showCreateHw
            ? `
          <section class="card stack-md">
            <h2>Новое домашнее задание</h2>
            <form id="create-hw-form" class="form-grid">
              <div class="field">
                <label for="hw-title">Номер и название</label>
                <input id="hw-title" name="title" class="input" required placeholder="Например, ДЗ №16: Параметры" />
              </div>
              <div class="field">
                <label for="hw-subj">Предмет</label>
                <input id="hw-subj" name="subject" class="input" required placeholder="Математика (ЕГЭ)" />
              </div>
              <div class="field">
                <label for="hw-due">Срок сдачи</label>
                <input id="hw-due" name="due_at" class="input" type="datetime-local" required value="${dueDefault}" />
              </div>
              <div class="field">
                <label for="hw-max">Максимум баллов</label>
                <input id="hw-max" name="max_score" class="input" type="number" min="1" max="100" value="10" />
              </div>
              <div class="field form-grid-full">
                <label for="hw-note">Примечание (необязательно)</label>
                <input id="hw-note" name="attachment_note" class="input" placeholder="На что опираться при решении" />
              </div>
              <div class="field form-grid-full">
                <label for="hw-desc">Условия и задачи</label>
                <textarea id="hw-desc" name="description" class="textarea" required placeholder="Опишите номера задач и требования к оформлению"></textarea>
              </div>
              <div class="form-grid-full" style="display:flex; justify-content:flex-end;">
                <button type="submit" class="btn btn-primary">${icons.plus(16)}<span>Опубликовать ДЗ</span></button>
              </div>
            </form>
          </section>
        `
            : ""
        }

        <section class="stack-sm">
          <h3>Актуальные задания (${actual.length})</h3>
          ${actual.length === 0 ? `<p class="field-hint">Нет активных заданий.</p>` : `<div class="cards-grid">${hwCards(actual, true)}</div>`}
        </section>

        <section class="stack-sm">
          <h3>Не актуальные / архивные (${past.length})</h3>
          ${past.length === 0 ? `<p class="field-hint">Архив заданий пуст.</p>` : `<div class="cards-grid">${hwCards(past, false)}</div>`}
        </section>
      </div>
    `;
  };

  const draw = () => {
    if (selectedHwId !== null && hwData) {
      const allHws = [...(hwData.actual || []), ...(hwData.past || [])];
      const found = allHws.find((h) => h.id === selectedHwId);
      if (found) {
        renderHomeworkEdit(found);
        return;
      }
      selectedHwId = null;
    }

    const pendingCount = submissions.filter((s) => s.status === "submitted").length;
    root.innerHTML = `
      <div class="toolbar">
        <div class="segmented" role="tablist">
          <button type="button" class="segmented-btn ${subTab === "submissions" ? "is-active" : ""}" data-hw-admin-tab="submissions">
            Проверка ответов (${pendingCount} новых)
          </button>
          <button type="button" class="segmented-btn ${subTab === "manage" ? "is-active" : ""}" data-hw-admin-tab="manage">
            Управление заданиями
          </button>
        </div>
      </div>
      ${subTab === "submissions" ? renderSubmissionsPane() : renderManagePane()}
    `;

    root.querySelectorAll("[data-hw-admin-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        subTab = btn.getAttribute("data-hw-admin-tab");
        draw();
      });
    });

    root.querySelector("#toggle-create-hw")?.addEventListener("click", () => {
      showCreateHw = !showCreateHw;
      draw();
    });

    root.querySelectorAll("[data-hw-ai-draft]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const subId = Number(btn.getAttribute("data-hw-ai-draft"));
        btn.disabled = true;
        try {
          await api.generateHomeworkAiDraft(subId);
          toast("Черновик оценки от ИИ обновлён", "success");
          await load();
        } catch (err) {
          btn.disabled = false;
          toast(err.message, "error");
        }
      });
    });

    root.querySelectorAll("[data-review-sub]").forEach((form) => {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const subId = Number(form.getAttribute("data-review-sub"));
        const fd = new FormData(form);
        try {
          await api.reviewSubmission(subId, {
            score: fd.get("score") !== "" ? Number(fd.get("score")) : null,
            status: fd.get("status"),
            teacher_comment: fd.get("teacher_comment"),
          });
          toast("Оценка и комментарий сохранены", "success");
          await load();
        } catch (err) {
          toast(err.message, "error");
        }
      });
    });

    root.querySelector("#create-hw-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.currentTarget);
      const payload = Object.fromEntries(fd.entries());
      payload.max_score = Number(payload.max_score || 10);
      try {
        await api.createHomework(payload);
        showCreateHw = false;
        toast("Домашнее задание создано", "success");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    root.querySelectorAll("[data-edit-hw]").forEach((card) => {
      card.addEventListener("click", () => {
        selectedHwId = Number(card.getAttribute("data-edit-hw"));
        draw();
      });
    });
  };

  await load();
}
