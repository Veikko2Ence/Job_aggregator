# JobAgg

JobAgg - агрегатор вакансий. Проект создан для сдачи ТППО

## Запуск для разработки

Требуется Docker с Compose. Выполните в корне репозитория:

```sh
cp .env.example .env
docker compose up --build -d
```

Compose запускает MySQL, применяет миграции Alembic, затем запускает FastAPI, фоновые задачи и Vite. Сервисы доступны локально:

| Сервис | Адрес |
| --- | --- |
| Vue | http://localhost:5173 |
| FastAPI и Swagger UI | http://localhost:8000/docs |
| Проверка API и подключения к MySQL | http://localhost:8000/api/health |
| MySQL | `127.0.0.1:3306` |

Учётные данные и порты находятся в локальном `.env`. Значения из примера предназначены для разработки. Для базы используйте пользователя `MYSQL_USER` и пароль `MYSQL_PASSWORD`. Если нужный порт занят, поменяйте `DB_PORT`, `API_PORT` или `WEB_PORT` до запуска.

Для обновления фоновых задач после правок выполните `docker compose restart worker`. Правки в `frontend/src` и `backend/app` подхватываются автоматически. При изменении зависимостей снова запустите сборку. Чтобы остановить сервисы и сохранить локальные данные, выполните `docker compose down`.

## Где работать

| Каталог | Назначение |
| --- | --- |
| `frontend/src/views`, `components`, `router` | Экраны, компоненты и навигация Vue |
| `frontend/src/api` | Запросы к FastAPI. Vite перенаправляет `/api` на сервер |
| `backend/app/api`, `schemas` | Маршруты FastAPI и модели запросов и ответов |
| `backend/app/services`, `repositories` | Бизнес-логика и доступ к данным |
| `backend/app/collectors`, `backend/app/worker.py` | Адаптеры источников и запуск фоновых задач |
| `backend/app/database` | Подключение к MySQL, модели и миграции |
| `backend/tests`, `frontend/tests` | Проверки API, MySQL и интерфейса |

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

## Администрирование источников

Откройте «Источники» в шапке или перейдите на `/admin` под администратором.
Для «Работы России» нажмите «Настроить» и задайте текст поиска или вставьте адрес
`https://opendata.trudvsem.ru/api/v1/vacancies?offset=0&limit=20&text=Python`.
Шаблон распознаёт этот адрес и при добавлении. Вместо дублирования площадки открываются её настройки.

Для других публичных JSON API нажмите «Добавить источник». Укажите название и прямой HTTPS-адрес GET без ключей и паролей. Например, для ответа
`{"results":{"jobs":[{"id":42,"position":"Разработчик","company":{"name":"Север"},"url":"https://example.org/jobs/42"}]}}`
укажите путь `results.jobs`, поля `id`, `position`, `url` и `company.name`. Для массива в корне оставьте путь пустым. Для даты используйте ISO 8601, для валюты — трёхбуквенный код.

«Проверить» показывает пример вакансии без записи в каталог. Нажмите «Сохранить», затем «Импортировать».
Обрабатываются первые 100 объявлений одного ответа (до 4 МБ), без перехода по перенаправлениям и без автоматического обхода страниц. Повторный запуск обновляет записи в рамках одного источника. Отключение скрывает его вакансии, сохраняя их в БД.

Журнал `/admin/runs` показывает до 100 последних запусков, включая ожидающие и выполняющиеся, число добавленных, обновлённых и пропущенных записей и причины ошибок.

## Сбор и личные разделы

При первом запуске worker ставит в очередь сбор со всех включённых источников. Для соблюдения суточного интервала планировщик допускает следующий сбор за 6 секунд до истечения 24 часов. Он проверяет очередь каждые 5 секунд. При простое или длительной обработке предыдущего задания возможна задержка. Для ручного запуска используйте «Источники» или «Журнал сбора». У HTML-источников поддерживается разметка JSON-LD JobPosting. Обычная страница без этой разметки не поддерживается.

При совпадении ссылки либо идентификатора объявления у одного работодателя несколько публикаций могут вести на одну карточку. Раз в неделю worker удаляет вакансии, у которых все публикации подтверждённо неактивны дольше семи суток. Ручные публикации исключены из очистки. Пропуск записи в ответе источника не подтверждает закрытие.

Соискателю доступны история поиска на `/history` и подборки на `/notifications`. Для подборок укажите критерии в профиле и включите уведомления. Проверка выполняется каждые 30 секунд. Подборка публикуется на сайте максимум раз за календарные сутки по московскому времени. В разделе `/admin/vacancies` администратор может создавать, редактировать, скрывать и удалять вакансии, а также просматривать журнал действий.

## Автоматические проверки

Команды выполняются из корня проекта. Понадобятся Docker Compose, Node.js 24 и Playwright с Chromium. Для тестов используется отдельная пустая база проекта `jobagg-browser`. Worker на этом стенде не запускается, функции обработки вызываются из тестов. Загрузка фикстур однократная.

```sh
DB_PORT=13389 WEB_PORT=15189 API_PORT=18089 docker compose -p jobagg-browser up -d --build --wait backend frontend
docker compose -p jobagg-browser exec -T backend alembic upgrade head
docker compose -p jobagg-browser exec -T -e JOBAGG_QA=1 backend python - < backend/tests/browser_seed.py
docker compose -p jobagg-browser exec -T -e JOBAGG_TEST_DB=1 -e JOBAGG_QA=1 backend python -m unittest discover -s tests -v
docker compose -p jobagg-browser exec -T frontend npm run build
node --test frontend/tests/search.test.js
npm install --prefix frontend --no-save --package-lock=false playwright
frontend/node_modules/.bin/playwright install chromium
node frontend/tests/site.cjs
node frontend/tests/moderation.cjs
node frontend/tests/mobile.cjs
```

После проверки удалите только временный стенд и его тестовую базу командой `docker compose -p jobagg-browser down -v`.

### Дополнительные сценарии

Для каждого набора нужен пустой стенд без worker. Запускайте команды из корня проекта после установки Playwright и удаления предыдущего тестового стенда. Удаление томов ниже относится только к временным базам указанных проектов.

```sh
# С7 — А15, А16, А21, А22, М10. Для этого запуска нужны ровно четыре вакансии.
DB_PORT=13389 WEB_PORT=15189 API_PORT=18089 docker compose -p jobagg-browser up -d --build --wait backend frontend
docker compose -p jobagg-browser exec -T -e JOBAGG_QA=1 backend python -m tests.catalog_seed
node frontend/tests/catalog.cjs
docker compose -p jobagg-browser down -v

# А10–А14 — два включённых источника и один выключенный, управляемое время и ответы.
DB_PORT=13390 WEB_PORT=15190 API_PORT=18090 docker compose -p jobagg-sources up -d --build --wait backend frontend
node frontend/tests/sources.cjs
docker compose -p jobagg-sources down -v

# А23, А24, А26 — сроки очистки и уведомления при смене даты в Москве.
DB_PORT=13391 WEB_PORT=15191 API_PORT=18091 docker compose -p jobagg-retention up -d --build --wait backend frontend
node frontend/tests/retention.cjs
docker compose -p jobagg-retention down -v
```

Д01 и Д02 проверяются в desktop Chromium и в режиме эмуляции Pixel 7. Для проверки перехода из каталога и подробной карточки на внешний сайт запустите `node frontend/tests/source-navigation.cjs` при работающем локальном каталоге на порту 5173. На первой странице требуется доступная вакансия Arbetsförmedlingen. Для «Работы России» задайте `JOBAGG_SOURCE=trudvsem`.

Поиск по нескольким словам требует совпадения всех слов в данных вакансии (название, требования, описание и навыки) либо всех слов в названии работодателя. Например, по запросу «Python SQL» работодатель Python Lab с единственным требованием SQL не попадёт в выдачу, а по запросу «Python» попадёт.
