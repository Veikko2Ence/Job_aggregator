# JobAgg

Стартовый проект агрегатора вакансий. Vue.js работает через REST API на FastAPI, данные хранятся в MySQL 8.4. Названия каталогов и начальная схема БД взяты из [документа проектирования](https://se.cs.petrsu.ru/w/index.php?oldid=341373).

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

Сейчас доступны `GET /api/health` и стартовый `GET /api/vacancies`. Каталог показывает активные записи из БД с пагинацией и возвращает пустой результат на новой базе. Регистрация, личные разделы и сбор вакансий оставлены команде на следующие этапы. Полный контракт каталога потребует уточнения полей прямой ссылки и даты публикации, которых нет в текущей ER-диаграмме.

## Изменения базы данных

Измените модели в `backend/app/database/models.py`, создайте миграцию и проверьте её перед применением:

```sh
docker compose run --rm backend alembic revision --autogenerate -m "описание изменения"
docker compose run --rm backend alembic upgrade head
```

Файлы миграций лежат в `backend/app/database/migrations/versions`. Добавляйте новую ревизию для каждого изменения схемы.
