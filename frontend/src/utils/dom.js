/** Safe DOM utilities, toast notifications, and unified stroke SVG icon set */

export function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function toast(message, kind = "default") {
  const region = document.getElementById("toast-region");
  if (!region) return;
  const el = document.createElement("div");
  el.className = `toast ${kind !== "default" ? `toast--${kind}` : ""}`;
  el.innerHTML = `<span>${escapeHtml(message)}</span>`;
  region.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 3800);
}

function svg(pathD, size = 18) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${pathD}</svg>`;
}

export const icons = {
  video: (s = 18) =>
    svg('<path d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14v-4z"/><rect x="3" y="6" width="12" height="12" rx="2"/>', s),
  pdf: (s = 18) =>
    svg('<path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="13" y2="17"/>', s),
  homework: (s = 18) =>
    svg('<path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/>', s),
  exam: (s = 18) =>
    svg('<path d="M4 19.5A2.5 2.5 0 016.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z"/><line x1="8" y1="7" x2="16" y2="7"/><line x1="8" y1="11" x2="14" y2="11"/>', s),
  check: (s = 16) => svg('<polyline points="20 6 9 17 4 12"/>', s),
  download: (s = 16) =>
    svg('<path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>', s),
  eye: (s = 16) =>
    svg('<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>', s),
  plus: (s = 16) => svg('<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>', s),
  trash: (s = 16) =>
    svg('<polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/>', s),
  switchRole: (s = 16) =>
    svg('<polyline points="17 1 21 5 17 9"/><path d="M3 11V9a4 4 0 014-4h14"/><polyline points="7 23 3 19 7 15"/><path d="M21 13v2a4 4 0 01-4 4H3"/>', s),
  menu: (s = 20) => svg('<line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/>', s),
  close: (s = 18) => svg('<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>', s),
  clock: (s = 15) => svg('<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>', s),
  upload: (s = 16) =>
    svg('<path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>', s),
  student: (s = 22) =>
    svg('<path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/>', s),
  teacher: (s = 22) =>
    svg('<rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>', s),
  external: (s = 16) =>
    svg('<path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/>', s),
  arrowRight: (s = 16) =>
    svg('<line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>', s),
  arrowLeft: (s = 16) =>
    svg('<line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/>', s),
  image: (s = 16) =>
    svg('<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/>', s),
  assistant: (s = 18) =>
    svg('<path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/><path d="M8 9h8"/><path d="M8 13h5"/>', s),
  send: (s = 16) =>
    svg('<line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>', s),
  mail: (s = 18) =>
    svg('<path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/><polyline points="22,6 12,13 2,6"/>', s),
};

export const brandLogoSvg = `
<svg width="32" height="32" viewBox="0 0 32 32" fill="none" aria-hidden="true">
  <rect x="14.2" y="2" width="3.6" height="8" rx="1.8" fill="#3AB659"/>
  <rect x="14.2" y="22" width="3.6" height="8" rx="1.8" fill="#0085D7"/>
  <rect x="2" y="14.2" width="8" height="3.6" rx="1.8" fill="#F59E0B"/>
  <rect x="22" y="14.2" width="8" height="3.6" rx="1.8" fill="#8B5CF6"/>
  <rect x="6.5" y="6.5" width="3.6" height="7.2" rx="1.8" transform="rotate(-45 8.3 10.1)" fill="#EC4899"/>
  <rect x="21.9" y="18.3" width="3.6" height="7.2" rx="1.8" transform="rotate(-45 23.7 21.9)" fill="#10B981"/>
  <rect x="21.9" y="6.5" width="3.6" height="7.2" rx="1.8" transform="rotate(45 23.7 10.1)" fill="#3B82F6"/>
  <rect x="6.5" y="18.3" width="3.6" height="7.2" rx="1.8" transform="rotate(45 8.3 21.9)" fill="#EF4444"/>
</svg>`;
