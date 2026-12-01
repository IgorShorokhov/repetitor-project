import { escapeHtml, icons } from "../utils/dom.js";

export function openPdfPreviewModal(archive) {
  const modalRoot = document.getElementById("modal-root");
  if (!modalRoot) return;

  const inlineUrl = `/api/v1/files/archives/${archive.id}`;
  const downloadUrl = `/api/v1/files/archives/${archive.id}?download=1`;

  modalRoot.innerHTML = `
    <div class="dialog-backdrop" id="pdf-dialog-backdrop">
      <div class="dialog-panel" role="dialog" aria-modal="true" aria-labelledby="pdf-dialog-title">
        <div class="dialog-header">
          <div>
            <h2 id="pdf-dialog-title">${escapeHtml(archive.title)}</h2>
            <p class="field-hint">${escapeHtml(archive.subject)} · ${escapeHtml(archive.file_name)}</p>
          </div>
          <div style="display:flex; gap: 8px; align-items:center;">
            <a class="btn btn-secondary btn-sm" href="${downloadUrl}" download>
              ${icons.download(15)}
              <span>Скачать PDF</span>
            </a>
            <button type="button" class="btn btn-ghost btn-sm" id="pdf-dialog-close" aria-label="Закрыть просмотр">
              ${icons.close(18)}
            </button>
          </div>
        </div>
        <div class="dialog-body">
          <iframe class="pdf-iframe" src="${inlineUrl}" title="${escapeHtml(archive.title)}"></iframe>
        </div>
      </div>
    </div>
  `;

  const close = () => {
    modalRoot.innerHTML = "";
    document.removeEventListener("keydown", onEsc);
  };

  const onEsc = (e) => {
    if (e.key === "Escape") close();
  };

  document.addEventListener("keydown", onEsc);
  modalRoot.querySelector("#pdf-dialog-close")?.addEventListener("click", close);
  modalRoot.querySelector("#pdf-dialog-backdrop")?.addEventListener("click", (e) => {
    if (e.target.id === "pdf-dialog-backdrop") close();
  });
}
