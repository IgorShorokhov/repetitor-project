import { getState, setActiveTab, setRole, setSidebarCollapsed } from "../state/store.js";
import { brandLogoSvg, escapeHtml, icons } from "../utils/dom.js";
import { mountAssistantWidget } from "./assistantWidget.js";

const STUDENT_NAV = [
  { id: "overview", label: "Занятие", icon: "video" },
  { id: "archives", label: "Архив", icon: "pdf" },
  { id: "homeworks", label: "Домашние задания", icon: "homework", badgeKey: "actualHomeworks" },
  { id: "exams", label: "Тренировочные варианты", icon: "exam" },
  { id: "messages", label: "Сообщения", icon: "mail" },
];

const TEACHER_NAV = [
  { id: "overview", label: "Обзор кабинета", icon: "video" },
  { id: "lessons", label: "Занятия (Телемост)", icon: "video" },
  { id: "archives", label: "Архив", icon: "pdf" },
  { id: "homeworks", label: "ДЗ и проверка", icon: "homework", badgeKey: "pendingSubmissions" },
  { id: "exams", label: "Варианты и тесты", icon: "exam" },
  { id: "messages", label: "Сообщения", icon: "mail", badgeKey: "pendingMessages" },
  { id: "assistant", label: "ИИ-помощник", icon: "assistant" },
];

export function renderAppShell(container, { pageTitle, topActionHtml = "" }) {
  const { role, studentName, activeTab, sidebarCollapsed, badges } = getState();
  const navItems = role === "teacher" ? TEACHER_NAV : STUDENT_NAV;
  const roleLabel = role === "teacher" ? "Преподаватель" : `Ученик: ${studentName}`;

  container.innerHTML = `
    <div class="shell ${sidebarCollapsed ? "is-collapsed" : ""}" id="app-shell">
      <div class="sidebar-backdrop" id="sidebar-backdrop"></div>
      <aside class="sidebar" id="app-sidebar" aria-label="Разделы кабинета">
        <div class="brand-lockup" style="margin-bottom: 0;">
          <div class="brand-mark">${brandLogoSvg}</div>
          <span class="brand-name">Online Education</span>
        </div>

        <nav class="sidebar-nav">
          ${navItems
            .map((item) => {
              const isActive = activeTab === item.id;
              const badgeHtml = item.badgeKey
                ? `<span class="nav-count" data-badge-key="${item.badgeKey}">${badges[item.badgeKey] ?? 0}</span>`
                : "";
              return `
                <button
                  type="button"
                  class="nav-item ${isActive ? "is-active" : ""}"
                  data-nav-tab="${item.id}"
                >
                  <span class="nav-item-main">
                    ${icons[item.icon](18)}
                    <span>${escapeHtml(item.label)}</span>
                  </span>
                  ${badgeHtml}
                </button>
              `;
            })
            .join("")}
        </nav>

        <div class="sidebar-footer">
          <div class="role-pill-box">
            <span class="role-pill-label">Текущая роль</span>
            <span class="role-pill-value">${escapeHtml(roleLabel)}</span>
          </div>
          <button type="button" class="btn btn-secondary btn-sm btn-block" id="switch-role-btn">
            ${icons.switchRole(15)}
            <span>Сменить роль</span>
          </button>
        </div>
      </aside>

      <div class="workspace">
        <header class="topbar">
          <div class="topbar-left">
            <button
              type="button"
              class="btn btn-secondary btn-sm sidebar-toggle-btn"
              id="sidebar-toggle-btn"
              aria-label="Свернуть или открыть меню"
              aria-expanded="${sidebarCollapsed ? "false" : "true"}"
            >
              ${icons.menu(18)}
            </button>
            <h1>${escapeHtml(pageTitle)}</h1>
          </div>
          <div class="topbar-actions">
            ${topActionHtml}
          </div>
        </header>

        <main class="main-content" id="view-root">
          <div class="card-subtle" role="status">Загрузка данных...</div>
        </main>
      </div>
      ${role === "student" ? '<div id="assistant-widget-root"></div>' : ""}
    </div>
  `;

  if (role === "student") {
    mountAssistantWidget(container.querySelector("#assistant-widget-root"));
  }

  const shell = container.querySelector("#app-shell");
  const sidebar = container.querySelector("#app-sidebar");
  const backdrop = container.querySelector("#sidebar-backdrop");
  const toggleBtn = container.querySelector("#sidebar-toggle-btn");

  const closeMobileDrawer = () => {
    sidebar?.classList.remove("is-open");
    backdrop?.classList.remove("is-open");
  };

  toggleBtn?.addEventListener("click", () => {
    const isMobile = window.matchMedia("(max-width: 960px)").matches;
    if (isMobile) {
      const opening = !sidebar?.classList.contains("is-open");
      sidebar?.classList.toggle("is-open", opening);
      backdrop?.classList.toggle("is-open", opening);
      toggleBtn.setAttribute("aria-expanded", opening ? "true" : "false");
    } else {
      const nextCollapsed = !shell?.classList.contains("is-collapsed");
      shell?.classList.toggle("is-collapsed", nextCollapsed);
      setSidebarCollapsed(nextCollapsed);
      toggleBtn.setAttribute("aria-expanded", nextCollapsed ? "false" : "true");
    }
  });

  backdrop?.addEventListener("click", closeMobileDrawer);

  container.querySelectorAll("[data-nav-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      closeMobileDrawer();
      setActiveTab(btn.getAttribute("data-nav-tab"));
    });
  });

  container.querySelector("#switch-role-btn")?.addEventListener("click", () => {
    setRole(null);
  });

  return container.querySelector("#view-root");
}
