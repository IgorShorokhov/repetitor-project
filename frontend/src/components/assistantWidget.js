import { api } from "../api/client.js";
import { getState } from "../state/store.js";
import { escapeHtml, icons, toast } from "../utils/dom.js";
import { formatDateTime } from "../utils/format.js";
import { renderMarkdown } from "../utils/markdown.js";

const QUICK_PROMPTS = [
  "Какое следующее занятие и когда оно?",
  "Какие домашние задания мне нужно сдать?",
  "Помоги найти тему в конспектах",
];

let isOpen = false;
let isSending = false;
let cachedSettings = null;
let cachedMessages = [];

export function mountAssistantWidget(root) {
  if (!root) return;

  const loadData = async () => {
    const { studentName } = getState();
    try {
      const [sRes, mRes] = await Promise.all([
        api.getAssistantSettings(studentName),
        api.getAssistantMessages(studentName),
      ]);
      cachedSettings = sRes;
      cachedMessages = mRes.items || [];
    } catch {
      // Keep widget usable even if initial fetch fails
    }
    draw();
  };

  const draw = () => {
    const { studentName } = getState();
    const isLocal =
      (cachedSettings?.base_url || "").startsWith("http://127.0.0.1") ||
      (cachedSettings?.base_url || "").startsWith("http://localhost");
    const ready =
      cachedSettings === null ||
      (cachedSettings.is_enabled && (cachedSettings.has_api_key || isLocal));

    root.innerHTML = `
      ${
        isOpen
          ? `
        <section class="assistant-popover" id="assistant-popover" role="dialog" aria-label="Помощник по учёбе">
          <header class="assistant-popover-head">
            <div style="min-width:0;">
              <strong>Помощник по учёбе</strong>
              <div class="field-hint" style="margin-top:2px;">
                Отвечаю по вашим урокам и заданиям
              </div>
            </div>
            <div style="display:flex; align-items:center; gap:4px; flex-shrink:0;">
              ${
                cachedMessages.length > 0
                  ? `<button type="button" class="btn btn-ghost btn-sm" id="ai-clear-btn" title="Очистить переписку">Очистить</button>`
                  : ""
              }
              <button type="button" class="btn btn-ghost btn-sm" id="ai-close-btn" aria-label="Закрыть чат">
                ${icons.close(16)}
              </button>
            </div>
          </header>

          ${
            !ready
              ? `
            <div style="padding:10px 14px; background:var(--warning-soft); color:var(--warning-ink); font-size:0.82rem; border-bottom:1px solid var(--border-subtle);">
              Помощник сейчас недоступен. Если нужен быстрый ответ, напишите в раздел «Сообщения».
            </div>
          `
              : ""
          }

          <div class="assistant-popover-body" id="chat-messages">
            ${
              cachedMessages.length === 0
                ? `
              <div class="stack-sm" style="padding:8px 0;">
                <p class="field-hint">
                  Подскажу расписание, помогу разобраться с задачей из ДЗ или найти нужный конспект.
                </p>
                <div class="stack-sm">
                  ${QUICK_PROMPTS.map(
                    (p) => `
                    <button type="button" class="btn btn-secondary btn-sm" style="justify-content:flex-start; text-align:left;" data-quick-prompt="${escapeHtml(p)}">
                      ${escapeHtml(p)}
                    </button>
                  `
                  ).join("")}
                </div>
              </div>
            `
                : cachedMessages
                    .map((m) => {
                      const isUser = m.role === "user";
                      return `
                        <article class="chat-bubble ${isUser ? "chat-bubble--user" : "chat-bubble--assistant"}" style="max-width:92%; padding:10px 12px;">
                          <div class="chat-bubble-meta">
                            <strong>${isUser ? "Вы" : "Помощник"}</strong>
                            <span class="tabular">${escapeHtml(formatDateTime(m.created_at))}</span>
                          </div>
                          ${isUser ? `<p style="white-space:pre-line;">${escapeHtml(m.content)}</p>` : renderMarkdown(m.content)}
                        </article>
                      `;
                    })
                    .join("")
            }
          </div>

          <form class="assistant-popover-input" id="ai-chat-form">
            <label for="ai-prompt-input" class="sr-only">Сообщение помощнику</label>
            <textarea
              id="ai-prompt-input"
              class="textarea"
              style="min-height:42px; max-height:110px; padding:8px 10px; font-size:0.875rem;"
              placeholder="Напишите ваш вопрос..."
              required
              ${isSending ? "disabled" : ""}
            ></textarea>
            <button type="submit" class="btn btn-primary btn-sm" id="ai-send-btn" ${isSending ? "disabled" : ""} aria-label="Отправить">
              ${icons.send(15)}
            </button>
          </form>
        </section>
      `
          : ""
      }

      <button
        type="button"
        class="assistant-fab ${isOpen ? "is-open" : ""}"
        id="assistant-fab"
        aria-label="${isOpen ? "Скрыть чат помощника" : "Открыть чат помощника"}"
        aria-expanded="${isOpen ? "true" : "false"}"
      >
        ${isOpen ? icons.close(22) : icons.assistant(24)}
      </button>
    `;

    const msgBox = root.querySelector("#chat-messages");
    if (msgBox) msgBox.scrollTop = msgBox.scrollHeight;

    root.querySelector("#assistant-fab")?.addEventListener("click", async () => {
      isOpen = !isOpen;
      if (isOpen) {
        await loadData();
        root.querySelector("#ai-prompt-input")?.focus();
      } else {
        draw();
      }
    });

    root.querySelector("#ai-close-btn")?.addEventListener("click", () => {
      isOpen = false;
      draw();
    });

    const inputEl = root.querySelector("#ai-prompt-input");

    const submitText = async (text) => {
      const cleaned = (text || "").trim();
      if (!cleaned || isSending) return;
      isSending = true;
      draw();
      try {
        await api.sendAssistantMessage({
          student_name: studentName,
          message: cleaned,
          page_context: getState().viewContext,
        });
        isSending = false;
        await loadData();
      } catch (err) {
        isSending = false;
        toast(err.message, "error");
        draw();
      }
    };

    root.querySelectorAll("[data-quick-prompt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        submitText(btn.getAttribute("data-quick-prompt"));
      });
    });

    root.querySelector("#ai-chat-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      submitText(inputEl?.value || "");
    });

    inputEl?.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        submitText(inputEl.value);
      }
    });

    root.querySelector("#ai-clear-btn")?.addEventListener("click", async () => {
      try {
        await api.clearAssistantMessages(studentName);
        toast("Переписка очищена");
        await loadData();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  };

  if (isOpen) {
    loadData();
  } else {
    draw();
  }
}
