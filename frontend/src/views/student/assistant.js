import { api } from "../../api/client.js";
import { getState } from "../../state/store.js";
import { escapeHtml, icons, toast } from "../../utils/dom.js";
import { formatDateTime } from "../../utils/format.js";
import { renderMarkdown } from "../../utils/markdown.js";

const TOOL_LABELS = {
  list_lessons: "Занятия и Телемост",
  search_archives: "Поиск по архиву PDF",
  read_archive_pdf: "Чтение PDF-конспекта",
  list_homeworks: "Список ДЗ",
  get_homework_detail: "Условие и проверка ДЗ",
  list_exams: "Список вариантов",
  get_exam_detail: "Задания варианта",
};

const QUICK_PROMPTS = [
  "Какое следующее занятие и какая там тема?",
  "Какие домашние задания у меня сейчас актуальны?",
  "Найди в конспектах PDF материал по логарифмам",
  "Какие тренировочные варианты я уже прошёл?",
];

export async function renderStudentAssistant(root) {
  let settings = null;
  let messages = [];
  let isSending = false;

  const load = async () => {
    const { studentName } = getState();
    try {
      const [sRes, mRes] = await Promise.all([
        api.getAssistantSettings(studentName),
        api.getAssistantMessages(studentName),
      ]);
      settings = sRes;
      messages = mRes.items || [];
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки ИИ-помощника</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const draw = () => {
    const { studentName } = getState();
    const isLocal = (settings?.base_url || "").startsWith("http://127.0.0.1") || (settings?.base_url || "").startsWith("http://localhost");
    const ready = settings?.is_enabled && (settings?.has_api_key || isLocal);

    root.innerHTML = `
      <div class="stack-md">
        <div class="toolbar">
          <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
            <span class="badge badge-accent">Ученик: ${escapeHtml(studentName)}</span>
            <span class="badge ${ready ? "badge-success" : "badge-warning"}">
              ${!settings?.is_enabled ? "Отключён преподавателем" : ready ? `API подключён (${escapeHtml(settings.model)})` : "Ожидает API-ключ"}
            </span>
          </div>
          ${
            messages.length > 0
              ? `<button type="button" class="btn btn-secondary btn-sm" id="ai-clear-btn">Очистить диалог</button>`
              : ""
          }
        </div>

        ${
          !ready
            ? `
          <div class="card-subtle">
            <strong>Помощник ещё не настроен для работы по API.</strong>
            <p class="section-desc">
              Преподаватель может указать API Base URL, ключ и модель в разделе «ИИ-помощник» своего кабинета.
            </p>
          </div>
        `
            : ""
        }

        <section class="chat-shell">
          <div class="chat-messages" id="chat-messages">
            ${
              messages.length === 0
                ? `
              <div class="chat-empty">
                <h3>Спросите о занятиях, конспектах или ДЗ</h3>
                <p class="field-hint">
                  Помощник знает, что вы ${escapeHtml(studentName)}, и по необходимости сам найдёт и прочитает нужные материалы.
                </p>
                <div class="cards-grid" style="margin-top:16px; width:100%;">
                  ${QUICK_PROMPTS.map(
                    (p) => `
                    <button type="button" class="entity-card" data-quick-prompt="${escapeHtml(p)}">
                      <div class="entity-card-title" style="font-size:0.95rem;">${escapeHtml(p)}</div>
                      <div class="entity-card-foot">
                        <span>Спросить</span>
                        <span class="entity-card-arrow">${icons.arrowRight(14)}</span>
                      </div>
                    </button>
                  `
                  ).join("")}
                </div>
              </div>
            `
                : messages
                    .map((m) => {
                      const isUser = m.role === "user";
                      const tools = m.tools_used || [];
                      const uniqueNames = [...new Set(tools.map((t) => TOOL_LABELS[t.name] || t.name))];
                      return `
                        <article class="chat-bubble ${isUser ? "chat-bubble--user" : "chat-bubble--assistant"}">
                          <div class="chat-bubble-meta">
                            <strong>${isUser ? escapeHtml(studentName) : "ИИ-помощник"}</strong>
                            <span class="tabular">${escapeHtml(formatDateTime(m.created_at))}</span>
                          </div>
                          ${isUser ? `<p style="white-space:pre-line;">${escapeHtml(m.content)}</p>` : renderMarkdown(m.content)}
                          ${
                            !isUser && uniqueNames.length > 0
                              ? `<div class="chat-tools-row">
                                  ${uniqueNames.map((n) => `<span class="badge badge-neutral">Изучено: ${escapeHtml(n)}</span>`).join("")}
                                </div>`
                              : ""
                          }
                        </article>
                      `;
                    })
                    .join("")
            }
          </div>

          <form class="chat-input-bar" id="ai-chat-form">
            <label for="ai-prompt-input" class="sr-only">Сообщение помощнику</label>
            <textarea
              id="ai-prompt-input"
              class="textarea"
              style="min-height:48px; max-height:160px;"
              placeholder="Задайте вопрос по урокам, PDF-конспектам, ДЗ или вариантам..."
              required
              ${isSending ? "disabled" : ""}
            ></textarea>
            <button type="submit" class="btn btn-primary" id="ai-send-btn" ${isSending ? "disabled" : ""}>
              ${icons.send(15)}<span>${isSending ? "Поиск и ответ..." : "Отправить"}</span>
            </button>
          </form>
        </section>
      </div>
    `;

    const msgBox = root.querySelector("#chat-messages");
    if (msgBox) msgBox.scrollTop = msgBox.scrollHeight;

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
        });
        isSending = false;
        await load();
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
        toast("Диалог очищен");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  };

  await load();
}
