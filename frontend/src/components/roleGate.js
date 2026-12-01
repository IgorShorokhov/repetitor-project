import { getState, setRole } from "../state/store.js";
import { brandLogoSvg, escapeHtml, icons } from "../utils/dom.js";

export function renderRoleGate(container) {
  const { studentName } = getState();

  container.innerHTML = `
    <main class="role-gate">
      <header class="role-gate-header">
        <div class="brand-lockup">
          <div class="brand-mark">${brandLogoSvg}</div>
          <span class="brand-name">Online Education</span>
          <span class="brand-tagline">Платформа для<br/>онлайн-обучения</span>
        </div>
        <h1>Выберите роль для входа</h1>
        <p class="role-gate-lead">
          Учебный кабинет для онлайн-занятий, домашних заданий и подготовки к экзаменам.
        </p>
      </header>

      <section class="role-grid" aria-label="Выбор роли">
        <article class="role-card">
          <div class="role-card-head">
            <div>
              <h2>Ученик</h2>
              <p class="section-desc">Занятия, конспекты, сдача ДЗ и тренировка к экзаменам</p>
            </div>
            <div class="role-icon-box role-icon-box--student">${icons.student(22)}</div>
          </div>

          <ul class="role-list">
            <li>${icons.check(15)}<span>Ссылка на текущий урок в Яндекс Телемосте и его тема</span></li>
            <li>${icons.check(15)}<span>Архив конспектов и записей занятий в PDF</span></li>
            <li>${icons.check(15)}<span>Актуальные и прошлые домашние задания с формой сдачи</span></li>
            <li>${icons.check(15)}<span>Тренировочные варианты ОГЭ, ЕГЭ и проверочные</span></li>
          </ul>

          <div class="role-card-footer">
            <div class="field">
              <label for="gate-student-name">Как вас зовут?</label>
              <input
                id="gate-student-name"
                class="input"
                type="text"
                maxlength="80"
                value="${escapeHtml(studentName)}"
                placeholder="Имя и фамилия"
              />
            </div>
            <button type="button" class="btn btn-primary btn-block" id="enter-student-btn">
              Войти как ученик
            </button>
          </div>
        </article>

        <article class="role-card">
          <div class="role-card-head">
            <div>
              <h2>Преподаватель</h2>
              <p class="section-desc">Управление материалами, проверка работ и настройка вариантов</p>
            </div>
            <div class="role-icon-box role-icon-box--teacher">${icons.teacher(22)}</div>
          </div>

          <ul class="role-list">
            <li>${icons.check(15)}<span>Публикация ссылок Телемоста и переключение активного урока</span></li>
            <li>${icons.check(15)}<span>Загрузка PDF-конспектов в архив по предметам</span></li>
            <li>${icons.check(15)}<span>Создание ДЗ, проверка ответов учеников и выставление баллов</span></li>
            <li>${icons.check(15)}<span>Конструктор вариантов ОГЭ, ЕГЭ, проверочных и проверка 2-й части</span></li>
          </ul>

          <div class="role-card-footer">
            <p class="field-hint">
              Все изменения сохраняются на сервере и сразу видны в кабинете ученика.
            </p>
            <button type="button" class="btn btn-secondary btn-block" id="enter-teacher-btn">
              Войти как преподаватель
            </button>
          </div>
        </article>
      </section>
    </main>
  `;

  const nameInput = container.querySelector("#gate-student-name");
  container.querySelector("#enter-student-btn").addEventListener("click", () => {
    const chosenName = (nameInput?.value || "").trim() || "Иван Петров";
    setRole("student", chosenName);
  });

  nameInput?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      container.querySelector("#enter-student-btn").click();
    }
  });

  container.querySelector("#enter-teacher-btn").addEventListener("click", () => {
    setRole("teacher");
  });
}
