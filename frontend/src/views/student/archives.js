import { api } from "../../api/client.js";
import { setViewContext } from "../../state/store.js";
import { escapeHtml, icons } from "../../utils/dom.js";
import { formatDateOnly, formatFileSize, pluralize } from "../../utils/format.js";

export async function renderStudentArchives(root) {
  let selectedSubject = "Все";
  let searchQuery = "";
  let allItems = [];
  let selectedArchiveId = null;

  const load = async () => {
    try {
      const res = await api.getArchives();
      allItems = res.items || [];
      draw();
    } catch (err) {
      root.innerHTML = `<div class="empty-state"><h3>Не удалось загрузить архив</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  };

  const renderDetail = (item) => {
    setViewContext("Архив", `просмотр PDF «${item.title}» (${item.subject})`);
    const inlineUrl = `/api/v1/files/archives/${item.id}`;
    const downloadUrl = `/api/v1/files/archives/${item.id}?download=1`;

    root.innerHTML = `
      <div class="stack-md">
        <div class="detail-topbar">
          <button type="button" class="btn btn-secondary btn-sm" id="archive-back-btn">
            ${icons.arrowLeft(15)}<span>К архиву конспектов</span>
          </button>
          <a class="btn btn-primary btn-sm" href="${downloadUrl}" download>
            ${icons.download(15)}<span>Скачать PDF</span>
          </a>
        </div>

        <article class="detail-panel">
          <div style="display:flex; align-items:center; flex-wrap:wrap; gap:8px;">
            <span class="badge badge-accent">${escapeHtml(item.subject)}</span>
            <span class="badge badge-neutral tabular">${pluralize(item.page_count, "стр.", "стр.", "стр.")}</span>
          </div>

          <h2>${escapeHtml(item.title)}</h2>

          <div class="param-grid">
            <div class="param-item">
              <span class="param-label">Дата занятия</span>
              <span class="param-value tabular">${escapeHtml(formatDateOnly(item.lesson_date))}</span>
            </div>
            <div class="param-item">
              <span class="param-label">Объём</span>
              <span class="param-value tabular">${pluralize(item.page_count, "страница", "страницы", "страниц")}</span>
            </div>
            <div class="param-item">
              <span class="param-label">Размер PDF</span>
              <span class="param-value tabular">${escapeHtml(formatFileSize(item.file_size))}</span>
            </div>
          </div>

          ${item.summary ? `<p style="color:var(--ink-secondary);">${escapeHtml(item.summary)}</p>` : ""}

          <iframe class="pdf-inline-frame" src="${inlineUrl}" title="${escapeHtml(item.title)}"></iframe>
        </article>
      </div>
    `;

    root.querySelector("#archive-back-btn")?.addEventListener("click", () => {
      selectedArchiveId = null;
      draw();
    });
  };

  const draw = () => {
    if (selectedArchiveId !== null) {
      const found = allItems.find((i) => i.id === selectedArchiveId);
      if (found) {
        renderDetail(found);
        return;
      }
      selectedArchiveId = null;
    }
    setViewContext("Архив", selectedSubject !== "Все" ? `фильтр: ${selectedSubject}` : "список PDF-конспектов");

    const subjects = ["Все", ...new Set(allItems.map((i) => i.subject))];
    const filtered = allItems.filter((item) => {
      const matchSubj = selectedSubject === "Все" || item.subject === selectedSubject;
      const q = searchQuery.trim().toLowerCase();
      const matchQ =
        !q ||
        item.title.toLowerCase().includes(q) ||
        (item.summary || "").toLowerCase().includes(q) ||
        item.subject.toLowerCase().includes(q);
      return matchSubj && matchQ;
    });

    root.innerHTML = `
      <div class="toolbar">
        <div class="segmented" role="tablist" aria-label="Фильтр по предмету">
          ${subjects
            .map(
              (subj) => `
            <button
              type="button"
              class="segmented-btn ${selectedSubject === subj ? "is-active" : ""}"
              data-subj="${escapeHtml(subj)}"
            >${escapeHtml(subj)}</button>
          `
            )
            .join("")}
        </div>
        <div style="min-width: 240px; flex: 0 1 320px;">
          <label for="archive-search" class="sr-only">Поиск по архиву PDF</label>
          <input
            id="archive-search"
            class="input"
            type="search"
            placeholder="Поиск по теме конспекта..."
            value="${escapeHtml(searchQuery)}"
          />
        </div>
      </div>

      ${
        filtered.length === 0
          ? `
        <div class="empty-state">
          <h3>Подходящих конспектов не найдено</h3>
          <p>Попробуйте сбросить фильтр предмета или изменить поисковый запрос.</p>
        </div>
      `
          : `
        <div class="cards-grid">
          ${filtered
            .map(
              (item) => `
            <button type="button" class="entity-card folio-card" data-open-archive="${item.id}">
              <div class="folio-head" style="width:100%;">
                <span class="badge badge-accent">${escapeHtml(item.subject)}</span>
                <span class="entity-index">${icons.pdf(14)}<span>PDF · ${pluralize(item.page_count, "стр.", "стр.", "стр.")}</span></span>
              </div>
              <div class="folio-body" style="width:100%;">
                <div class="entity-card-title">${escapeHtml(item.title)}</div>
              </div>
              <div class="folio-foot" style="width:100%;">
                <span class="tabular">${escapeHtml(formatDateOnly(item.lesson_date))}</span>
                <span class="entity-card-arrow"><span>Открыть</span>${icons.arrowRight(14)}</span>
              </div>
            </button>
          `
            )
            .join("")}
        </div>
      `
      }
    `;

    root.querySelectorAll("[data-subj]").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedSubject = btn.getAttribute("data-subj");
        draw();
      });
    });

    const searchInput = root.querySelector("#archive-search");
    searchInput?.addEventListener("input", (e) => {
      searchQuery = e.target.value;
      draw();
      const refocused = root.querySelector("#archive-search");
      if (refocused) {
        refocused.focus();
        refocused.setSelectionRange(searchQuery.length, searchQuery.length);
      }
    });

    root.querySelectorAll("[data-open-archive]").forEach((card) => {
      card.addEventListener("click", () => {
        selectedArchiveId = Number(card.getAttribute("data-open-archive"));
        draw();
      });
    });
  };

  await load();
}
