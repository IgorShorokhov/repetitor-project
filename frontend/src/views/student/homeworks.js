import { api } from "../../api/client.js";
import { getState, setBadges, setStudentName, setViewContext } from "../../state/store.js";
import { escapeHtml, icons, toast } from "../../utils/dom.js";
import { formatDateTime, formatDeadlineRelative, formatFileSize } from "../../utils/format.js";
import { renderMarkdown } from "../../utils/markdown.js";

function splitHwTitle(rawTitle, id) {
  const m = (rawTitle || "").match(/^(ДЗ\s*№\s*\d+)\s*[:.\-–—]?\s*(.*)$/i);
  if (m) {
    return {
      numberLabel: m[1].replace(/\s+/g, " ").trim(),
      cleanTitle: m[2].trim() || rawTitle,
    };
  }
  return {
    numberLabel: `ДЗ №${id}`,
    cleanTitle: rawTitle,
  };
}

function isImageFile(name) {
  return /\.(png|jpe?g|webp|heic)$/i.test(name || "");
}

function renderAttachments(sub) {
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
          if (isImageFile(att.file_name)) {
            return `
              <a class="attachment-thumb" href="${inlineUrl}" target="_blank" rel="noopener noreferrer">
                <img src="${inlineUrl}" alt="${escapeHtml(att.file_name)}" />
                <span class="attachment-thumb-name">${escapeHtml(att.file_name)}</span>
              </a>
            `;
          }
          return `
            <a class="btn btn-secondary btn-sm" href="${downloadUrl}" download>
              ${icons.pdf(14)}<span>${escapeHtml(att.file_name)} (${escapeHtml(formatFileSize(att.file_size))})</span>
            </a>
          `;
        })
        .join("")}
    </div>
  `;
}

export async function renderStudentHomeworks(root) {
  let activeFilter = "actual"; // "actual" | "past"
  let selectedHwId = null;
  let hwData = null;

  const load = async () => {
    try {
      const { studentName } = getState();
      hwData = await api.getHomeworks(studentName);
      setBadges({ actualHomeworks: hwData.counts?.actual ?? 0 });
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Ошибка загрузки ДЗ</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const renderDetail = (hw, isActual) => {
    const sub = hw.student_submission;
    const { studentName } = getState();
    const { numberLabel, cleanTitle } = splitHwTitle(hw.title, hw.id);
    setViewContext("Домашние задания", `открыто ${numberLabel}: ${cleanTitle} (${hw.subject})`);

    let statusText = isActual ? formatDeadlineRelative(hw.due_at) : "Не актуально";
    let statusClass = isActual ? "badge-warning" : "badge-neutral";
    if (sub) {
      if (sub.status === "reviewed") {
        statusText = `Проверено: ${sub.score ?? "—"} / ${hw.max_score} б.`;
        statusClass = "badge-success";
      } else if (sub.status === "needs_revision") {
        statusText = "Нужна доработка";
        statusClass = "badge-warning";
      } else {
        statusText = "Сдано на проверку";
        statusClass = "badge-accent";
      }
    }

    const canSubmit = isActual || !sub || sub.status === "needs_revision";

    root.innerHTML = `
      <div class="stack-md">
        <div class="detail-topbar">
          <button type="button" class="btn btn-secondary btn-sm" id="hw-back-btn">
            ${icons.arrowLeft(15)}<span>К домашним заданиям</span>
          </button>
          <span class="badge ${statusClass}">${escapeHtml(statusText)}</span>
        </div>

        <article class="detail-panel">
          <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
            <span class="entity-index">${escapeHtml(numberLabel)}</span>
            <span class="badge badge-neutral">${escapeHtml(hw.subject)}</span>
          </div>

          <h2>${escapeHtml(cleanTitle)}</h2>

          <div class="param-grid">
            <div class="param-item">
              <span class="param-label">Предмет</span>
              <span class="param-value">${escapeHtml(hw.subject)}</span>
            </div>
            <div class="param-item">
              <span class="param-label">Срок сдачи</span>
              <span class="param-value tabular">${escapeHtml(formatDateTime(hw.due_at))}</span>
            </div>
            <div class="param-item">
              <span class="param-label">Максимум баллов</span>
              <span class="param-value tabular">${hw.max_score} б.</span>
            </div>
          </div>

          <div>
            <h3 style="margin-bottom:8px;">Условия задания</h3>
            ${renderMarkdown(hw.description)}
            ${hw.attachment_note ? `<p class="field-hint" style="margin-top:8px;">Примечание: ${escapeHtml(hw.attachment_note)}</p>` : ""}
          </div>

          ${
            sub
              ? `
            <div class="${sub.status === "reviewed" ? "feedback-box" : sub.status === "needs_revision" ? "feedback-box feedback-box--revision" : "feedback-box feedback-box--pending"}">
              <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px;">
                <strong>Отправленные файлы (${escapeHtml(sub.student_name)})</strong>
                <span class="field-hint tabular">${escapeHtml(formatDateTime(sub.submitted_at))}</span>
              </div>
              ${renderAttachments(sub)}
              ${
                sub.teacher_comment
                  ? `<div style="padding-top:10px; border-top:1px solid var(--border-subtle);">
                      <strong>Комментарий преподавателя:</strong> ${escapeHtml(sub.teacher_comment)}
                    </div>`
                  : ""
              }
            </div>
          `
              : ""
          }

          ${
            canSubmit
              ? `
            <form class="hw-submit-box" id="hw-detail-submit-form">
              <div>
                <h3>${sub ? "Отправить обновлённое решение" : "Сдать работу преподавателю"}</h3>
                <p class="field-hint">Прикрепите фотографии решения или PDF-файл.</p>
              </div>

              <div class="field" style="max-width: 340px;">
                <label for="hw-student-name">Имя ученика</label>
                <input id="hw-student-name" name="student_name" class="input" required value="${escapeHtml(studentName)}" />
              </div>

              <div class="field">
                <label for="hw-files-input">Фотографии тетради или PDF</label>
                <div class="file-dropzone">
                  <input
                    id="hw-files-input"
                    name="files"
                    class="input"
                    type="file"
                    multiple
                    required
                    accept="image/*,.pdf"
                  />
                  <div id="hw-files-list" class="field-hint">Прикрепите одну или несколько фотографий решения либо файл PDF.</div>
                </div>
              </div>

              <div style="display:flex; justify-content:flex-end;">
                <button type="submit" class="btn btn-primary" id="hw-submit-btn">
                  ${icons.upload(15)}<span>Отправить преподавателю</span>
                </button>
              </div>
            </form>
          `
              : ""
          }
        </article>
      </div>
    `;

    root.querySelector("#hw-back-btn")?.addEventListener("click", () => {
      selectedHwId = null;
      draw();
    });

    const form = root.querySelector("#hw-detail-submit-form");
    if (!form) return;

    const filesInput = form.querySelector("#hw-files-input");
    const filesListEl = form.querySelector("#hw-files-list");

    filesInput?.addEventListener("change", () => {
      const files = Array.from(filesInput.files || []);
      if (files.length === 0) {
        filesListEl.textContent = "Допустимы только изображения (PNG, JPG, WEBP, HEIC) и PDF.";
      } else {
        filesListEl.textContent = `Выбрано файлов: ${files.length} (${files.map((f) => `${f.name} · ${formatFileSize(f.size)}`).join(", ")})`;
      }
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const files = Array.from(filesInput?.files || []);
      if (files.length === 0) {
        toast("Прикрепите фотографию или PDF-файл", "error");
        return;
      }

      const submitBtn = form.querySelector("#hw-submit-btn");
      submitBtn.disabled = true;

      const formData = new FormData();
      const nameUsed = (form.querySelector("#hw-student-name")?.value || "").trim() || studentName;
      setStudentName(nameUsed, { silent: true });
      formData.append("student_name", nameUsed);
      for (const file of files) {
        formData.append("files", file);
      }

      try {
        await api.submitHomework(hw.id, formData);
        toast("Работа отправлена преподавателю", "success");
        await load();
      } catch (err) {
        submitBtn.disabled = false;
        toast(err.message, "error");
      }
    });
  };

  const draw = () => {
    const actualList = hwData.actual || [];
    const pastList = hwData.past || [];

    if (selectedHwId !== null) {
      const actualMatch = actualList.find((h) => h.id === selectedHwId);
      if (actualMatch) {
        renderDetail(actualMatch, true);
        return;
      }
      const pastMatch = pastList.find((h) => h.id === selectedHwId);
      if (pastMatch) {
        renderDetail(pastMatch, false);
        return;
      }
      selectedHwId = null;
    }

    const visibleList = activeFilter === "actual" ? actualList : pastList;
    const isActualTab = activeFilter === "actual";
    setViewContext("Домашние задания", isActualTab ? "вкладка Актуальные" : "вкладка Не актуальные");

    root.innerHTML = `
      <div class="toolbar">
        <div class="segmented" role="tablist" aria-label="Актуальность домашних заданий">
          <button type="button" class="segmented-btn ${isActualTab ? "is-active" : ""}" data-hw-tab="actual">
            Актуальные (${actualList.length})
          </button>
          <button type="button" class="segmented-btn ${!isActualTab ? "is-active" : ""}" data-hw-tab="past">
            Не актуальные (${pastList.length})
          </button>
        </div>
      </div>

      ${
        visibleList.length === 0
          ? `
        <div class="empty-state">
          <h3>${isActualTab ? "Актуальных заданий сейчас нет" : "Неактуальных заданий нет"}</h3>
          <p>${isActualTab ? "Когда преподаватель добавит домашнее задание, его карточка появится здесь." : "Завершённые и просроченные задания собираются в этой вкладке."}</p>
        </div>
      `
          : `
        <div class="cards-grid">
          ${visibleList
            .map((hw) => {
              const { numberLabel, cleanTitle } = splitHwTitle(hw.title, hw.id);
              const sub = hw.student_submission;
              let badgeHtml = `<span class="badge ${isActualTab ? "badge-accent" : "badge-neutral"}">${isActualTab ? "К сдаче" : "Архив"}</span>`;
              if (sub) {
                if (sub.status === "reviewed") {
                  badgeHtml = `<span class="badge badge-success tabular">${sub.score ?? "—"}/${hw.max_score}</span>`;
                } else if (sub.status === "needs_revision") {
                  badgeHtml = `<span class="badge badge-warning">Доработать</span>`;
                } else {
                  badgeHtml = `<span class="badge badge-accent">Сдано</span>`;
                }
              }

              return `
                <button type="button" class="entity-card" data-open-hw="${hw.id}">
                  <div class="entity-card-top">
                    <span class="entity-index">${escapeHtml(numberLabel)}</span>
                    ${badgeHtml}
                  </div>
                  <div class="entity-card-title">${escapeHtml(cleanTitle)}</div>
                  <div class="entity-card-foot">
                    <span>Открыть задание</span>
                    <span class="entity-card-arrow">${icons.arrowRight(14)}</span>
                  </div>
                </button>
              `;
            })
            .join("")}
        </div>
      `
      }
    `;

    root.querySelectorAll("[data-hw-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeFilter = btn.getAttribute("data-hw-tab");
        draw();
      });
    });

    root.querySelectorAll("[data-open-hw]").forEach((card) => {
      card.addEventListener("click", () => {
        selectedHwId = Number(card.getAttribute("data-open-hw"));
        draw();
      });
    });
  };

  await load();
}
