/** Russian formatting helpers */

export function formatDateTime(isoStr) {
  if (!isoStr) return "";
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return isoStr;
  return new Intl.DateTimeFormat("ru-RU", {
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
  }).format(d);
}

export function formatDateOnly(isoStr) {
  if (!isoStr) return "";
  const d = new Date(isoStr.length === 10 ? `${isoStr}T12:00:00` : isoStr);
  if (Number.isNaN(d.getTime())) return isoStr;
  return new Intl.DateTimeFormat("ru-RU", {
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(d);
}

export function formatFileSize(bytes) {
  if (!bytes || bytes <= 0) return "0 КБ";
  if (bytes < 1024 * 1024) {
    return `${Math.max(1, Math.round(bytes / 1024))} КБ`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} МБ`;
}

export function pluralize(count, one, few, many) {
  const mod100 = Math.abs(count) % 100;
  const mod10 = mod100 % 10;
  if (mod100 > 10 && mod100 < 20) return `${count} ${many}`;
  if (mod10 === 1) return `${count} ${one}`;
  if (mod10 >= 2 && mod10 <= 4) return `${count} ${few}`;
  return `${count} ${many}`;
}

export function formatDeadlineRelative(isoStr) {
  if (!isoStr) return "";
  const target = new Date(isoStr);
  if (Number.isNaN(target.getTime())) return isoStr;
  const diffMs = target.getTime() - Date.now();
  const diffHours = Math.round(diffMs / (1000 * 60 * 60));
  if (diffHours < 0) {
    const daysAgo = Math.max(1, Math.floor(Math.abs(diffHours) / 24));
    return `Срок прошёл (${pluralize(daysAgo, "день", "дня", "дней")} назад)`;
  }
  if (diffHours < 24) {
    return diffHours <= 1 ? "Менее часа" : `Осталось ${pluralize(diffHours, "час", "часа", "часов")}`;
  }
  const days = Math.ceil(diffHours / 24);
  return `Осталось ${pluralize(days, "день", "дня", "дней")}`;
}
