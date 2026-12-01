# Архитектура проекта «Репетитор.Студия» (`repetiror_project`)

Платформа для взаимодействия преподавателя и учеников: онлайн-занятия (Яндекс Телемост), библиотека PDF-конспектов, домашние задания с проверкой и конструктор тренировочных вариантов ОГЭ / ЕГЭ / проверочных работ.

Проект спроектирован по принципу **чистой слоистой архитектуры (Modular Monolith)** с нулевой зависимостью от внешних пакетных менеджеров на старте и чёткими границами для масштабирования до высоконагруженного SaaS.

---

## 1. Структура каталогов

```text
repetiror_project/
├── .gemini/skills/impeccable/     # Дизайн-система и скилл проверки интерфейса (pbakaus/impeccable)
├── docs/
│   └── ARCHITECTURE.md            # Архитектурный план, схема БД, API и дорожная карта роста
├── PRODUCT.md                     # Продуктовая спецификация (формат Impeccable)
├── DESIGN.md                      # Дизайн-система, токены OKLCH, типографика и правила Operate-режима
├── manage.py                      # Единая точка входа: runserver, seed, test, reset-db
├── start.sh                       # Быстрый запуск для macOS/Linux
├── backend/
│   ├── config.py                  # Конфигурация через env-переменные (порт, БД, storage, лимиты)
│   ├── app.py                     # HTTP-сервер, маршрутизация API, раздача SPA и безопасных загрузок
│   ├── router.py                  # Декларативный роутер с параметрами пути и middleware-обработкой ошибок
│   ├── db/
│   │   ├── connection.py          # Управление подключениями SQLite (WAL, foreign_keys=ON) + мигратор
│   │   ├── migrations/
│   │   │   └── 001_initial.sql    # Версионированная SQL-схема
│   │   └── seed.py                # Идемпотентный генератор демо-данных и реальных PDF-файлов
│   ├── repositories/              # Слой доступа к данным (SQL изолирован здесь)
│   │   ├── lessons_repo.py
│   │   ├── archives_repo.py
│   │   ├── homeworks_repo.py
│   │   └── exams_repo.py
│   ├── services/                  # Слой бизнес-логики (валидация, расчёт актуальности ДЗ, автопроверка тестов)
│   │   ├── lesson_service.py
│   │   ├── archive_service.py
│   │   ├── homework_service.py
│   │   └── exam_service.py
│   ├── api/                       # REST-контроллеры (/api/v1/*)
│   │   ├── health.py
│   │   ├── lessons.py
│   │   ├── archives.py
│   │   ├── homeworks.py
│   │   ├── exams.py
│   │   └── uploads.py
│   └── utils/
│       ├── multipart.py           # Чистый RFC-парсер multipart/form-data (без сторонних библиотек)
│       ├── pdf_gen.py             # Генератор валидных PDF-конспектов для тестового примера
│       └── validators.py          # Проверка URL, дат, MIME/magic-bytes, JSON-полей
├── frontend/
│   ├── index.html
│   ├── styles/
│   │   ├── tokens.css             # OKLCH-палитра, шкала отступов, типографика, радиусы
│   │   ├── base.css               # Сброс, системные поверхности браузера (selection, focus, scrollbars)
│   │   ├── layout.css             # Role Gate, App Shell (sidebar + topbar + workspace)
│   │   └── components.css         # Карточки PDF, Телемост-блок, ДЗ-лента, Exam Runner, формы
│   └── src/
│       ├── main.js                # Инициализация приложения и роутинг представлений
│       ├── api/client.js          # Типизированный REST-клиент /api/v1/*
│       ├── state/store.js         # Реактивное состояние (роль, профиль, фильтры, кеш)
│       ├── utils/
│       │   ├── dom.js             # Безопасный рендеринг, SVG-иконки, уведомления
│       │   └── format.js          # Форматирование дат, размеров файлов, баллов, склонений
│       ├── components/
│       │   ├── roleGate.js        # Стартовый экран выбора роли (Ученик / Преподаватель)
│       │   ├── appShell.js        # Навигационная панель и переключение ролей
│       │   ├── pdfPreviewModal.js # Встроенный просмотрщик PDF-конспектов + скачивание
│       │   └── examRunner.js      # Интерактивный плеер вариантов ОГЭ / ЕГЭ / Проверочная
│       └── views/
│           ├── student/           # Кабинет ученика (Занятие, Архив PDF, ДЗ, Варианты)
│           └── teacher/           # Кабинет преподавателя (Управление всем контентом и проверка)
├── storage/
│   ├── app.db                     # Локальная БД SQLite (создаётся автоматически)
│   └── uploads/
│       ├── archives/              # Загруженные PDF-конспекты
│       └── submissions/           # Файлы ответов учеников на ДЗ
└── tests/
    ├── test_validators.py         # Юнит-тесты валидации, парсера и логики ДЗ/тестов
    └── test_api_e2e.py            # Сквозные интеграционные тесты всех эндпоинтов API
```

---

## 2. Модель данных (SQL Schema `001_initial.sql`)

| Таблица | Назначение | Ключевые поля |
|---|---|---|
| `lessons` | Занятия и ссылки Телемост | `id`, `subject`, `topic`, `teacher_name`, `telemost_url`, `scheduled_at`, `duration_min`, `status` (`live`/`upcoming`/`finished`), `notes` |
| `lesson_archives` | Архив PDF-записей и конспектов | `id`, `title`, `subject`, `lesson_date`, `summary`, `file_name`, `file_path`, `file_size`, `page_count`, `created_at` |
| `homeworks` | Домашние задания | `id`, `title`, `subject`, `description`, `due_at`, `max_score`, `attachment_note`, `is_archived`, `created_at` |
| `homework_submissions` | Ответы учеников на ДЗ | `id`, `homework_id` (FK), `student_name`, `answer_text`, `file_name`, `file_path`, `file_size`, `status` (`submitted`/`reviewed`/`needs_revision`), `score`, `teacher_comment`, `submitted_at`, `reviewed_at` |
| `exam_variants` | Тренировочные варианты (ОГЭ/ЕГЭ/Проверочная) | `id`, `title`, `exam_type` (`ОГЭ`/`ЕГЭ`/`Проверочная`), `subject`, `description`, `duration_min`, `is_published`, `created_at` |
| `exam_questions` | Задания внутри варианта | `id`, `variant_id` (FK), `order_index`, `question_type` (`single_choice`/`short_answer`/`detailed`), `prompt`, `options_json`, `correct_answer`, `points`, `explanation` |
| `exam_attempts` | Попытки прохождения вариантов | `id`, `variant_id` (FK), `student_name`, `answers_json`, `auto_score`, `manual_score`, `max_score`, `status` (`completed`/`pending_review`/`reviewed`), `teacher_comment`, `started_at`, `submitted_at` |

### Логика разделения ДЗ на «Актуальные» и «Не актуальные»
Вычисляется централизованно в `homework_service.py`:
- **Не актуальные (`actual_state = 'past'`)**, если:
  1. Преподаватель вручную перевёл ДЗ в архив (`is_archived = 1`), **ИЛИ**
  2. Срок сдачи (`due_at`) уже прошёл (меньше текущего времени UTC/локального).
- **Актуальные (`actual_state = 'actual'`)** — во всех остальных случаях (`is_archived = 0` и `due_at >= now` либо бессрочное ДЗ).
- При этом ученик всегда видит, сдано ли задание, ожидает ли проверки или уже оценено преподавателем, и может сдать работу прямо из карточки ДЗ.

---

## 3. REST API v1 (`/api/v1`)

- `GET /api/v1/health` — состояние сервиса и БД.
- **Занятия (Телемост):**
  - `GET /api/v1/lessons` — список занятий с выделением активного (`live`) и ближайшего (`upcoming`).
  - `POST /api/v1/lessons` — создать занятие со ссылкой Телемост и темой.
  - `PATCH /api/v1/lessons/{id}` — обновить тему, ссылку, время или статус (`live` автоматически сбрасывает предыдущий `live` или позволяет переключать активный урок).
  - `DELETE /api/v1/lessons/{id}` — удалить занятие.
- **Архив PDF:**
  - `GET /api/v1/archives` — список PDF-материалов (фильтрация по `subject`, поиск `q`).
  - `POST /api/v1/archives` (`multipart/form-data`) — загрузка реального PDF-файла с метаданными (`title`, `subject`, `lesson_date`, `summary`, `page_count`).
  - `DELETE /api/v1/archives/{id}` — удаление записи и файла с диска.
  - `GET /api/v1/files/archives/{id}` — безопасная отдача PDF (`inline` для просмотра в браузере или `?download=1`).
- **Домашние задания и сдача работ:**
  - `GET /api/v1/homeworks?student_name=...` — список ДЗ, разделённый на `actual` и `past`, обогащённый статусом сдачи конкретного ученика (для учителя — счётчики и список всех сданных работ).
  - `POST /api/v1/homeworks` — создать ДЗ.
  - `PATCH /api/v1/homeworks/{id}` — редактировать ДЗ или переключить `is_archived`.
  - `DELETE /api/v1/homeworks/{id}` — удалить ДЗ.
  - `POST /api/v1/homeworks/{id}/submissions` (`multipart/form-data` или `application/json`) — сдача работы учеником (текст ответа + прикреплённый файл).
  - `GET /api/v1/submissions?homework_id=...&status=...` — получение всех ответов для преподавателя.
  - `PATCH /api/v1/submissions/{id}/review` — выставление балла, статуса (`reviewed` / `needs_revision`) и комментария преподавателя.
  - `GET /api/v1/files/submissions/{id}` — скачивание прикреплённого учеником файла.
- **Тренировочные варианты (ОГЭ / ЕГЭ / Проверочная):**
  - `GET /api/v1/exams?role=student|teacher&exam_type=...` — список вариантов (ученик видит только опубликованные, преподаватель — все + статистику).
  - `GET /api/v1/exams/{id}` — детальная карточка варианта с вопросами (для ученика скрываются `correct_answer` и `explanation` до отправки попытки).
  - `POST /api/v1/exams` — создание нового варианта преподавателем.
  - `PATCH /api/v1/exams/{id}` — редактирование метаданных и публикации варианта.
  - `DELETE /api/v1/exams/{id}` — удаление варианта.
  - `POST /api/v1/exams/{id}/questions` — добавление вопроса в вариант.
  - `DELETE /api/v1/questions/{id}` — удаление вопроса.
  - `POST /api/v1/exams/{id}/attempts` — отправка ответов ученика; автоматическая проверка заданий типа `single_choice` и `short_answer`, подсчёт баллов, сохранение развёрнутых ответов (`detailed`) на проверку преподавателю.
  - `GET /api/v1/attempts?variant_id=...&student_name=...` — история попыток.
  - `PATCH /api/v1/attempts/{id}/review` — дооценка развёрнутых заданий (часть 2 ОГЭ/ЕГЭ) преподавателем.

---

## 4. Дорожная карта масштабирования (Roadmap to Scale)

Текущая сборка на Python 3 stdlib + SQLite — полноценный MVP с чистым разделением слоёв:
1. **Этап 1 (Текущий MVP):** Выбор роли на входе (`Ученик` / `Преподаватель`), локальный запуск одной командой, SQLite в режиме WAL, локальное хранилище PDF и сданных работ.
2. **Этап 2 (Авторизация и личные кабинеты):** Замена `roleGate` на JWT/Session-аутентификацию (таблица `users`), персональные группы/потоки учеников, индивидуальные дедлайны.
3. **Этап 3 (Высокая нагрузка и облако):**
   - `backend/db/connection.py` + `repositories/*` заменяются на `FastAPI + SQLAlchemy (asyncpg) + PostgreSQL` без изменения контрактов `services/*` и `frontend/*`.
   - `storage/uploads/*` переносится в **S3 / MinIO** с pre-signed URL.
   - `frontend/` при росте команды переносится на Vite/React/TypeScript, переиспользуя уже готовые `tokens.css` и REST API `/api/v1/*`.
4. **Этап 4 (Уведомления и аналитика):** Telegram-бот уведомлений о новых ДЗ, автопроверка рукописных работ и аналитика прогресса по темам кодификатора ФИПИ.
