import { api } from "../../api/client.js";
import { getState, setViewContext } from "../../state/store.js";
import { escapeHtml, icons, toast } from "../../utils/dom.js";
import { formatDateTime } from "../../utils/format.js";

export async function renderStudentMessages(root) {
  let messages = [];
  let isSending = false;

  const load = async () => {
    const { studentName } = getState();
    try {
      const res = await api.getMessages("student", studentName);
      messages = res.items || [];
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки сообщений</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const draw = () => {
    setViewContext("Сообщения преподавателю");
    const { studentName } = getState();

    root.innerHTML = `
      <div class="stack-lg">
        <section class="card stack-md">
          <div>
            <h2>Написать преподавателю</h2>
            <p class="section-desc">Задайте вопрос по теме урока, домашнему заданию или расписанию.</p>
          </div>
          <form id="student-msg-form" class="stack-sm">
            <div class="field">
              <label for="st-msg-text">Ваше сообщение (${escapeHtml(studentName)})</label>
              <textarea
                id="st-msg-text"
                name="message"
                class="textarea"
                required
                placeholder="Здравствуйте! Подскажите, пожалуйста, по задаче №2 из ДЗ..."
                ${isSending ? "disabled" : ""}
              ></textarea>
            </div>
            <div style="display:flex; justify-content:flex-end;">
              <button type="submit" class="btn btn-primary" id="st-msg-send" ${isSending ? "disabled" : ""}>
                ${icons.send(15)}<span>${isSending ? "Отправка..." : "Отправить преподавателю"}</span>
              </button>
            </div>
          </form>
        </section>

        <section class="stack-sm">
          <h3>Ваши сообщения (${messages.length})</h3>
          ${
            messages.length === 0
              ? `<div class="empty-state"><p>Если возник вопрос по теме или заданию, напишите преподавателю.</p></div>`
              : messages
                  .map(
                    (m) => `
                  <article class="card stack-sm" data-student-msg-card="${m.id}">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                      <span class="badge ${m.status === "replied" ? "badge-success" : "badge-warning"}">
                        ${m.status === "replied" ? "Есть ответ преподавателя" : "Ожидает ответа"}
                      </span>
                      <span class="field-hint tabular">${escapeHtml(formatDateTime(m.created_at))}</span>
                    </div>
                    <p style="white-space:pre-line; color:var(--ink-primary);">${escapeHtml(m.student_text)}</p>
                    ${
                      m.teacher_reply
                        ? `<div class="feedback-box">
                            <div style="display:flex; justify-content:space-between; gap:8px; flex-wrap:wrap;">
                              <strong>Ответ преподавателя</strong>
                              <span class="field-hint tabular">${escapeHtml(formatDateTime(m.replied_at))}</span>
                            </div>
                            <p style="white-space:pre-line;">${escapeHtml(m.teacher_reply)}</p>
                          </div>`
                        : ""
                    }
                  </article>
                `
                  )
                  .join("")
          }
        </section>
      </div>
    `;

    root.querySelector("#student-msg-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const textarea = root.querySelector("#st-msg-text");
      const text = (textarea?.value || "").trim();
      if (!text || isSending) return;
      isSending = true;
      draw();
      try {
        await api.sendStudentMessage({
          student_name: studentName,
          message: text,
        });
        isSending = false;
        toast("Сообщение отправлено преподавателю", "success");
        await load();
      } catch (err) {
        isSending = false;
        toast(err.message, "error");
        draw();
      }
    });
  };

  await load();
}
