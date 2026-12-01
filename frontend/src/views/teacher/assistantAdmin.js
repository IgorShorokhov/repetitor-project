import { api } from "../../api/client.js";
import { escapeHtml, icons, toast } from "../../utils/dom.js";

export async function renderTeacherAssistant(root) {
  let settings = null;
  let showPromptPreview = false;

  const load = async () => {
    try {
      settings = await api.getAssistantSettings("Иван Петров");
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки настроек</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const draw = () => {
    root.innerHTML = `
      <div class="stack-lg">
        <section class="card stack-md">
          <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:12px;">
            <div>
              <h2>Настройка ИИ-помощника (OpenAI-совместимое API)</h2>
              <p class="section-desc">
                Помощник получает только имя ученика и карту инструментов чтения. Конспекты PDF, ДЗ и варианты он запрашивает сам по мере необходимости.
              </p>
            </div>
            <span class="badge ${settings.has_api_key ? "badge-success" : "badge-warning"}">
              ${settings.has_api_key ? `Ключ сохранён (${escapeHtml(settings.api_key_hint)})` : "Ключ не задан"}
            </span>
          </div>

          <form id="ai-settings-form" class="form-grid">
            <div class="field">
              <label for="ai-base-url">API Base URL</label>
              <input id="ai-base-url" name="base_url" class="input" required value="${escapeHtml(settings.base_url)}" placeholder="https://api.openai.com/v1" />
            </div>
            <div class="field">
              <label for="ai-model">Модель</label>
              <input id="ai-model" name="model" class="input" required value="${escapeHtml(settings.model)}" placeholder="gpt-4o-mini" />
            </div>
            <div class="field">
              <label for="ai-api-key">API-ключ ${settings.has_api_key ? "(оставьте пустым, чтобы не менять)" : ""}</label>
              <input id="ai-api-key" name="api_key" class="input" type="password" autocomplete="off" placeholder="${settings.has_api_key ? escapeHtml(settings.api_key_hint) : "sk-..."}" />
            </div>
            <div class="field">
              <label for="ai-enabled">Статус помощника</label>
              <select id="ai-enabled" name="is_enabled" class="select">
                <option value="1" ${settings.is_enabled ? "selected" : ""}>Включён для учеников</option>
                <option value="0" ${!settings.is_enabled ? "selected" : ""}>Отключён</option>
              </select>
            </div>
            <div class="field form-grid-full">
              <label for="ai-extra">Дополнительные правила для системного промпта</label>
              <textarea id="ai-extra" name="extra_instructions" class="textarea" placeholder="Например: Не давай готовый ответ на задачи второй части, а подводи к решению вопросами.">${escapeHtml(settings.extra_instructions || "")}</textarea>
            </div>
            <div class="form-grid-full" style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:10px;">
              ${
                settings.has_api_key
                  ? `<button type="button" class="btn btn-danger btn-sm" id="ai-clear-key-btn">Удалить API-ключ</button>`
                  : `<span></span>`
              }
              <button type="button" class="btn btn-secondary" id="ai-check-btn">Проверить подключение</button>
              <button type="submit" class="btn btn-primary" id="ai-save-settings-btn">
                ${icons.check(16)}<span>Сохранить настройки</span>
              </button>
            </div>
          </form>
        </section>

        <section class="card stack-sm">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
            <div>
              <h3>Доступные инструменты чтения и системный промпт</h3>
              <p class="field-hint">
                Инструменты: ${(settings.available_tools || []).map((t) => `<code>${escapeHtml(t)}</code>`).join(", ")}
              </p>
            </div>
            <button type="button" class="btn btn-secondary btn-sm" id="toggle-prompt-preview">
              ${showPromptPreview ? "Скрыть промпт" : "Показать системный промпт"}
            </button>
          </div>
          ${
            showPromptPreview
              ? `<pre class="md-code-block" style="white-space:pre-wrap;">${escapeHtml(settings.system_prompt_preview)}</pre>`
              : ""
          }
        </section>
      </div>
    `;

    root.querySelector("#toggle-prompt-preview")?.addEventListener("click", () => {
      showPromptPreview = !showPromptPreview;
      draw();
    });

    root.querySelector("#ai-clear-key-btn")?.addEventListener("click", async () => {
      try {
        await api.updateAssistantSettings({ clear_api_key: true });
        toast("API-ключ удалён");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    root.querySelector("#ai-check-btn")?.addEventListener("click", async (e) => {
      const button = e.currentTarget;
      button.disabled = true;
      button.textContent = "Проверяю...";
      try {
        const result = await api.checkAssistantConnection();
        toast(`Подключение работает, модель ${result.model}`, "success");
      } catch (err) {
        toast(err.message, "error");
      } finally {
        button.disabled = false;
        button.textContent = "Проверить подключение";
      }
    });

    root.querySelector("#ai-settings-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.currentTarget);
      const payload = {
        base_url: fd.get("base_url"),
        model: fd.get("model"),
        is_enabled: fd.get("is_enabled") === "1",
        extra_instructions: fd.get("extra_instructions"),
      };
      const keyVal = String(fd.get("api_key") || "").trim();
      if (keyVal) payload.api_key = keyVal;

      try {
        await api.updateAssistantSettings(payload);
        toast("Настройки ИИ-помощника сохранены", "success");
        await load();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  };

  await load();
}
