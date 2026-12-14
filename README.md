# JobAgg

JobAgg - агрегатор вакансий. Проект создан для сдачи ТППО

## Запуск для разработки

Требуется Docker с Compose. Выполните в корне репозитория:

```sh
cp .env.example .env
docker compose up --build -d
```

Compose запускает MySQL, применяет миграции Alembic, затем поднимает FastAPI и Vite. Сервисы доступны локально:

| Сервис | Адрес |
| --- | --- |
| Vue | http://localhost:5173 |
| FastAPI и Swagger UI | http://localhost:8000/docs |
| Проверка API и подключения к MySQL | http://localhost:8000/api/health |
| MySQL | `127.0.0.1:3306` |

Учётные данные и порты находятся в локальном `.env`. Значения из примера предназначены для разработки. Для базы используйте пользователя `MYSQL_USER` и пароль `MYSQL_PASSWORD`. Если нужный порт занят, поменяйте `DB_PORT`, `API_PORT` или `WEB_PORT` до запуска.

Правки в `frontend/src` и `backend/app` подхватываются автоматически. При изменении зависимостей снова запустите сборку. Чтобы остановить сервисы и сохранить локальные данные, выполните `docker compose down`.

## Где работать

| Каталог | Назначение |
| --- | --- |
| `frontend/src/views`, `components`, `router` | Экраны, компоненты и навигация Vue |
| `frontend/src/api` | Запросы к FastAPI. Vite перенаправляет `/api` на сервер |
| `backend/app/api`, `schemas` | Маршруты FastAPI и модели запросов и ответов |
| `backend/app/services`, `repositories` | Бизнес-логика и доступ к данным |
| `backend/app/collectors`, `scheduler` | Место для адаптеров источников и фоновых задач |
| `backend/app/database` | Подключение к MySQL, модели и миграции |
| `backend/app/tests` | Место для тестов сервера |

## Изменения базы данных

Измените модели в `backend/app/database/models.py` и после проверяйте:

```sh
docker compose run --rm backend alembic revision --autogenerate -m "описание изменения"
docker compose run --rm backend alembic upgrade head
```

Файлы миграций лежат в `backend/app/database/migrations/versions`

## Вход и ручной импорт из «Работы России»

Регистрация открывается по адресу `/register`, вход — `/login`. Сессия хранится на сервере и действует семь дней. При развёртывании через HTTPS задайте `COOKIE_SECURE=true`.

Зарегистрируйте пользователя через сайт. Из каталога проекта выдайте ему права администратора:

```sh
docker compose exec backend python -m app.services.grant_admin user@example.org
```

В каталоге введите поисковую фразу и нажмите «Импортировать вакансии». Пустое поле снимает ограничение по тексту. Один запуск запрашивает до 20 вакансий из «Работы России». Ключ API не требуется.

Маршрут `POST /api/admin/imports/trudvsem` принимает `{"query": "программист"}` и возвращает счётчики `created` и `updated`.
