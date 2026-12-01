import { api } from "../../api/client.js";
import { setBadges } from "../../state/store.js";
import { escapeHtml, icons, toast } from "../../utils/dom.js";
import { formatDateTime } from "../../utils/format.js";

export async function renderTeacherMessages(root) {
  let messages = [];
  let selectedId = null;

  const load = async () => {
    try {
      const res = await api.getMessages("teacher");
      messages = res.items || [];
      setBadges({ pendingMessages: messages.filter((m) => m.status === "pending").length });
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки сообщений</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const renderDetail = (msg) => {
    const initialDraft = msg.teacher_reply || msg.ai_draft_reply || "";
    const hasAiDraft = Boolean(msg.ai_draft_reply);

    root.innerHTML = `
      <div class="stack-md">
        <div class="detail-topbar">
          <button type="button" class="btn btn-secondary btn-sm" id="t-msg-back">
            ${icons.arrowLeft(15)}<span>К списку сообщений</span>
          </button>
          <span class="badge ${msg.status === "replied" ? "badge-success" : "badge-warning"}">
            ${msg.status === "replied" ? "Отвечено" : "Ожидает ответа"}
          </span>
        </div>

        <article class="detail-panel">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
            <h2>Сообщение от ${escapeHtml(msg.student_name)}</h2>
            <span class="field-hint tabular">${escapeHtml(formatDateTime(msg.created_at))}</span>
          </div>

          <div class="card-subtle">
            <p style="white-space:pre-line; color:var(--ink-primary);">${escapeHtml(msg.student_text)}</p>
          </div>

          ${
            hasAiDraft
              ? `<div class="feedback-box feedback-box--pending">
                  <strong>Черновик ответа от ИИ-помощника</strong>
                  <span class="field-hint">Проверьте факты, при необходимости отредактируйте текст ниже и нажмите «Отправить ученику». Ученик не видит, что черновик составлен ИИ.</span>
                </div>`
              : `<div class="card-subtle">
                  <span class="field-hint">Черновик ИИ не сформирован (проверьте API-настройки или напишите ответ вручную).</span>
                </div>`
          }

          <form id="t-msg-reply-form" class="stack-sm">
            <div class="field">
              <label for="t-msg-reply-text">Ответ ученику</label>
              <textarea
                id="t-msg-reply-text"
                name="teacher_reply"
                class="textarea"
                style="min-height: 140px;"
                required
                placeholder="Напишите или отредактируйте ответ ученику..."
              >${escapeHtml(initialDraft)}</textarea>
            </div>

            <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:10px;">
              <button type="button" class="btn btn-secondary btn-sm" id="t-msg-regen-draft">
                ${icons.assistant(15)}<span>Сформировать черновик ИИ</span>
              </button>
              <button type="submit" class="btn btn-primary" id="t-msg-send-reply">
                ${icons.send(15)}<span>Отправить ученику</span>
              </button>
            </div>
          </form>
        </article>
      </div>
    `;

    root.querySelector("#t-msg-back")?.addEventListener("click", () => {
      selectedId = null;
      draw();
    });

    root.querySelector("#t-msg-regen-draft")?.addEventListener("click", async () => {
      try {
        await api.regenerateMessageDraft(msg.id);
        toast("Черновик ИИ обновлён", "success");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    root.querySelector("#t-msg-reply-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const replyText = root.querySelector("#t-msg-reply-text")?.value?.trim();
      if (!replyText) return;
      try {
        await api.replyStudentMessage(msg.id, { teacher_reply: replyText });
        toast("Ответ отправлен ученику", "success");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  };

  const draw = () => {
    if (selectedId !== null) {
      const found = messages.find((m) => m.id === selectedId);
      if (found) {
        renderDetail(found);
        return;
      }
      selectedId = null;
    }

    if (messages.length === 0) {
      root.innerHTML = `
        <div class="empty-state">
          <h3>Сообщений от учеников пока нет</h3>
          <p>Когда ученик напишет вам в разделе «Сообщения», ИИ подготовит черновик ответа, а вы сможете его проверить и отправить.</p>
        </div>
      `;
      return;
    }

    root.innerHTML = `
      <div class="cards-grid">
        ${messages
          .map(
            (m) => `
          <button type="button" class="entity-card" data-open-t-msg="${m.id}">
            <div class="entity-card-top">
              <span class="entity-index">${escapeHtml(m.student_name)}</span>
              <span class="badge ${m.status === "replied" ? "badge-success" : "badge-warning"}">
                ${m.status === "replied" ? "Отвечено" : m.ai_draft_reply ? "Есть черновик ИИ" : "Ждёт ответа"}
              </span>
            </div>
            <div class="entity-card-title">${escapeHtml(m.student_text.slice(0, 95))}${m.student_text.length > 95 ? "..." : ""}</div>
            <div class="entity-card-foot">
              <span class="tabular">${escapeHtml(formatDateTime(m.created_at))}</span>
              <span class="entity-card-arrow"><span>Ответить</span>${icons.arrowRight(14)}</span>
            </div>
          </button>
        `
          )
          .join("")}
      </div>
    `;

    root.querySelectorAll("[data-open-t-msg]").forEach((card) => {
      card.addEventListener("click", () => {
        selectedId = Number(card.getAttribute("data-open-t-msg"));
        draw();
      });
    });
  };

  await load();
}
