/** Lightweight reactive application store */

const STORAGE_ROLE_KEY = "repetitor_studio_role";
const STORAGE_NAME_KEY = "repetitor_studio_student_name";
const STORAGE_COLLAPSED_KEY = "repetitor_studio_sidebar_collapsed";

const state = {
  role: localStorage.getItem(STORAGE_ROLE_KEY) || null, // "student" | "teacher" | null
  studentName: localStorage.getItem(STORAGE_NAME_KEY) || "Иван Петров",
  activeTab: "overview",
  viewContext: "Занятие",
  sidebarCollapsed: localStorage.getItem(STORAGE_COLLAPSED_KEY) === "1",
  badges: {
    actualHomeworks: 0,
    pendingSubmissions: 0,
    pendingMessages: 0,
  },
};

const listeners = new Set();

export function getState() {
  return state;
}

export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function notify() {
  for (const fn of listeners) {
    fn(state);
  }
}

export function setRole(role, studentName = null) {
  state.role = role;
  state.activeTab = "overview";
  if (role) {
    localStorage.setItem(STORAGE_ROLE_KEY, role);
  } else {
    localStorage.removeItem(STORAGE_ROLE_KEY);
  }
  if (studentName !== null && studentName.trim()) {
    state.studentName = studentName.trim();
    localStorage.setItem(STORAGE_NAME_KEY, state.studentName);
  }
  notify();
}

export function setStudentName(name, { silent = false } = {}) {
  const cleaned = (name || "").trim();
  if (!cleaned) return;
  state.studentName = cleaned;
  localStorage.setItem(STORAGE_NAME_KEY, cleaned);
  if (silent) {
    const pill = document.querySelector(".role-pill-value");
    if (pill && state.role === "student") {
      pill.textContent = `Ученик: ${cleaned}`;
    }
    return;
  }
  notify();
}

export function setActiveTab(tab) {
  state.activeTab = tab;
  notify();
}

export function setSidebarCollapsed(collapsed) {
  state.sidebarCollapsed = Boolean(collapsed);
  localStorage.setItem(STORAGE_COLLAPSED_KEY, state.sidebarCollapsed ? "1" : "0");
}

export function setViewContext(section, detail = "") {
  const value = detail ? `${section} — ${detail}` : section;
  state.viewContext = value;
  document.querySelectorAll("[data-assistant-context-badge]").forEach((el) => {
    el.textContent = `Раздел: ${value}`;
  });
}

export function setBadges(badges) {
  state.badges = { ...state.badges, ...badges };
  // Update sidebar counters without tearing down full view
  document.querySelectorAll("[data-badge-key]").forEach((el) => {
    const key = el.getAttribute("data-badge-key");
    if (key in state.badges) {
      el.textContent = String(state.badges[key]);
    }
  });
}
