import { renderAppShell } from "./components/appShell.js";
import { renderRoleGate } from "./components/roleGate.js";
import { getState, subscribe } from "./state/store.js";
import { renderStudentArchives } from "./views/student/archives.js";
import { renderStudentDashboard } from "./views/student/dashboard.js";
import { renderStudentExams } from "./views/student/exams.js";
import { renderStudentHomeworks } from "./views/student/homeworks.js";
import { renderStudentMessages } from "./views/student/messages.js";
import { renderTeacherArchives } from "./views/teacher/archivesAdmin.js";
import { renderTeacherAssistant } from "./views/teacher/assistantAdmin.js";
import { renderTeacherExams } from "./views/teacher/examsAdmin.js";
import { renderTeacherHomeworks } from "./views/teacher/homeworksAdmin.js";
import { renderTeacherLessons } from "./views/teacher/lessonsAdmin.js";
import { renderTeacherMessages } from "./views/teacher/messagesAdmin.js";
import { renderTeacherOverview } from "./views/teacher/overview.js";

const appContainer = document.getElementById("app");

const STUDENT_TITLES = {
  overview: "Занятие",
  archives: "Архив",
  homeworks: "Домашние задания",
  exams: "Тренировочные варианты",
  messages: "Сообщения преподавателю",
};

const TEACHER_TITLES = {
  overview: "Кабинет преподавателя",
  lessons: "Занятия и ссылки Телемоста",
  archives: "Архив",
  homeworks: "Домашние задания и проверка",
  exams: "Конструктор вариантов (ОГЭ / ЕГЭ)",
  messages: "Сообщения от учеников",
  assistant: "Настройки ИИ-помощника",
};

async function renderApp() {
  const { role, activeTab } = getState();

  if (!role) {
    renderRoleGate(appContainer);
    return;
  }

  if (role === "student") {
    const viewRoot = renderAppShell(appContainer, {
      pageTitle: STUDENT_TITLES[activeTab] || STUDENT_TITLES.overview,
    });
    if (activeTab === "archives") {
      await renderStudentArchives(viewRoot);
    } else if (activeTab === "homeworks") {
      await renderStudentHomeworks(viewRoot);
    } else if (activeTab === "exams") {
      await renderStudentExams(viewRoot);
    } else if (activeTab === "messages") {
      await renderStudentMessages(viewRoot);
    } else {
      await renderStudentDashboard(viewRoot);
    }
    return;
  }

  const viewRoot = renderAppShell(appContainer, {
    pageTitle: TEACHER_TITLES[activeTab] || TEACHER_TITLES.overview,
  });

  if (activeTab === "lessons") {
    await renderTeacherLessons(viewRoot);
  } else if (activeTab === "archives") {
    await renderTeacherArchives(viewRoot);
  } else if (activeTab === "homeworks") {
    await renderTeacherHomeworks(viewRoot);
  } else if (activeTab === "exams") {
    await renderTeacherExams(viewRoot);
  } else if (activeTab === "messages") {
    await renderTeacherMessages(viewRoot);
  } else if (activeTab === "assistant") {
    await renderTeacherAssistant(viewRoot);
  } else {
    await renderTeacherOverview(viewRoot);
  }
}

subscribe(() => {
  renderApp();
});

renderApp();
