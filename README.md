# PhoenixClub

Інтернет-магазин ігрових консолей, ігор та аксесуарів із сервісом ремонту. Вітрина працює на Vue 3, API — на FastAPI, дані зберігаються в PostgreSQL. Сайт, API та базу запускає Docker Compose.

- **Покупець** може фільтрувати каталог, змінювати кількість товарів у кошику, увійти до кабінету, переглядати замовлення, писати магазину та стежити за ремонтом.
- **Адміністратор** керує товарами, фото, категоріями, платформами й цінами. У панелі видно замовлення та заявки. Працівник може надіслати кошторис, змінити статус із записом в історії та відповісти покупцеві.
- **Замовлення.** Сервер перевіряє ціни й залишки та захищає від дублювання замовлення під час повторного запиту. На тестовому стенді доставка й оплата доступні через навчальні налаштування. Для магазину потрібні погоджені тарифи та платіжний сервіс.

## Локальний запуск

Потрібні Python і Docker Desktop у режимі Linux containers. Для першого запуску відкрийте PowerShell у корені проєкту.

```powershell
python -m venv backend/venv
.\backend\venv\Scripts\python.exe -m pip install -r requirements/base.txt
.\backend\venv\Scripts\python.exe scripts/setup_env.py
docker compose --env-file .envs/app.env up --build -d --wait
```

Скрипт попросить пароль адміністратора й створить `.envs/app.env`. Надалі достатньо `docker compose --env-file .envs/app.env up -d --wait`. Додайте `--build` після зміни коду. Міграції запускаються автоматично.

- [Магазин](http://localhost:8080/) · [Адмінпанель](http://localhost:8080/admin/login) · [Swagger](http://localhost:8080/api/docs)
- [Тестовий стенд і команди перевірки](.github/workflows/verify.yml) · [Схема PostgreSQL](database/postgresql/current_schema.sql)
- [Спільний редактор](labs/studio/README.md) · [Публічні API](labs/public-apis/README.md) · [Пошук і локальні інтеграції](labs/integrations/README.md) · [Асистент і MCP](labs/assistant/README.md) · [Web3](labs/web3/README.md)

## Завдання курсу

| Завдання | Реалізація | Код |
| --- | --- | --- |
| C1 · MVC | Пов’язані моделі товару, фото, категорії й платформи. CRUD в API, сторінки Vue та серверна картка товару. | [Моделі](backend/app/models.py), [маршрути](backend/app/main.py), [картка](backend/app/product_pages.py) |
| C2 · Cloud | Підготовлено Docker Compose для локального запуску. Публічний хостинг ще потрібно налаштувати. | [Compose](docker-compose.yml) |
| C3 · CI/CD | GitHub Actions збирає застосунок і запускає перевірки. Автоматичне розгортання в хмарі очікує хостингу. | [Workflow](.github/workflows/verify.yml) |
| C4 · Docker | Окремі сервіси PostgreSQL, міграцій, API та Nginx. | [Compose](docker-compose.yml) |
| C5 · REST API | JSON CRUD для категорій і платформ. Створення товару з фото використовує multipart. Є Swagger і сценарій CRUD. | [API](backend/app/main.py), [демо](scripts/demo_categories.py) |
| QA1 · Тести API | Pytest перевіряє HTTP-запити до окремого стенда з PostgreSQL. | [Тести API](tests/backend) |
| C6 · Bootstrap | Сторінка товару з Bootstrap Grid, фото, ціною, описом і закріпленою кнопкою чату. | [HTML картки](backend/app/product_pages.py), [Vue](frontend/src/views/ProductDetailView.vue) |
| C7 · SEO | Серверні метадані, canonical, JSON-LD, sitemap і 404. Для зовнішнього аудиту потрібен публічний URL. | [HTML та sitemap](backend/app/product_pages.py), [тести](tests/backend/test_product_pages.py) |
| QA2 · E2E | Playwright перевіряє вітрину, кошик, доступ у кабінет, ремонт і дії адміністратора. | [Сценарії](tests/browser) |
| B1 · Пагінація API | Каталог приймає `skip` і `limit` та повертає `nextLink` зі збереженням фільтрів. | [Маршрут](backend/app/main.py), [тести](tests/backend/test_catalog.py) |
| C8 · Зовнішній API | Демо отримує пропозиції CheapShark та фільтрує їх за назвою і ціною. | [API](labs/public-apis/app.py), [сторінка](labs/public-apis/index.html) |
| F1 · Статистика | Діаграма кількості замовлень за статусами для адміністратора. | [Агрегація](backend/app/admin_order_statistics.py), [діаграма](frontend/src/components/OrderStatusChart.vue) |
| B2 · Другий зовнішній API | Демо отримує курс НБУ та обчислює орієнтовну ціну з USD у гривнях. | [Інтеграція](labs/public-apis/app.py) |
| B3 · CRM | Локальне демо створює та читає навчальну угоду в Odoo CRM. | [Odoo](labs/integrations/lab/crm.py) |
| C9 · Аналітика | Зовнішню систему аналітики ще потрібно вибрати й підключити. | — |
| F2 · Автодоповнення | Пошук платформи від трьох символів із затримкою 250 мс. | [Компонент](frontend/src/components/PlatformPicker.vue), [API](backend/app/main.py) |
| B4 · Пошук | Окремий сервіс індексує каталог у Solr/Lucene та шукає за текстом і фільтрами. | [Індекс і запити](labs/integrations/lab/catalog.py) |
| C10 · Транспорти | WebSocket, довге й адаптивне HTTP-опитування для статусу ремонту. Скрипт порівнює затримку й кількість запитів. | [Сервер](backend/app/repair_feed.py), [вимірювання](scripts/compare_repair_transports.py) |
| C11 · GraphQL | Підписка на зміни власної заявки через GraphQL і WebSocket. | [Схема](backend/app/repair_feed.py), [клієнт](frontend/src/repairFeed.js) |
| C12 · Markdown | Блоковий редактор із відновленням документа, локальних чернеток та експортом. | [Блок](labs/studio/src/MarkdownBlock.vue), [стан](labs/studio/src/useStudio.js) |
| F3 · Drag and Drop | Перетягування блоків і збереження порядку. | [Редактор](labs/studio/src/App.vue) |
| C13 · Синхронізація | Два браузери отримують зміни документа через довге опитування. | [Клієнт](labs/studio/src/useStudio.js), [сервер](labs/studio/server/app.py) |
| C14 · Спільні дії | Зміни та переміщення блоків у другому браузері підсвічуються й анімуються. | [Редактор](labs/studio/src/App.vue), [стилі](labs/studio/src/studio.css) |
| C15 · Browser File API | Попередній перегляд локальних фото через `File` і `URL.createObjectURL`. | [Галерея](frontend/src/components/ProductGalleryEditor.vue) |
| C16 · Автентифікація | Вхід через email і пароль. OAuth для Google та Apple потребує облікових даних провайдерів. | [Покупці](backend/app/accounts.py), [сесії працівників](backend/app/staff_sessions.py) |
| F4 · MSAL.js | Для Microsoft Graph потрібні реєстрація застосунку та інтеграція MSAL. | — |
| B5 · Ізоляція організацій | Studio перевіряє членство в кімнаті на сервері. Демо використовує локальні профілі. | [Серверне сховище](labs/studio/server/store.py) |
| B6 · Feature flags | План Basic/Premium визначає доступ до спільної дошки в Studio. | [Перевірка плану](labs/studio/server/store.py) |
| QA3 · Тести доступу | Перевіряються CSRF, відгук сесій, ролі й належність записів покупцеві. | [Покупці](tests/backend/test_accounts.py), [працівники](tests/backend/test_staff_sessions.py), [заявки](tests/backend/test_support.py) |
| F5 · SPA | Існуюча вітрина Vue використовує Vue Router і JSON API. | [Маршрути](frontend/src/router.js), [API-клієнт](frontend/src/api.js) |
| B7 · Serverless | Функція розраховує суму за ціною та залишком. Перевірена в локальному AWS Lambda Runtime Interface Emulator. | [Функція](labs/integrations/lambda/handler.py) |
| C17 · Власний проєкт | Код магазину та демонстрацій у цьому репозиторії. Критерій завдання оцінює викладач. | [Магазин](frontend/src), [демо](labs) |
| C18 · Спільна дошка | Учасники кімнати малюють на одній дошці та бачать нові фігури. | [Дошка](labs/studio/src/Board.vue), [стан](labs/studio/src/useStudio.js) |
| F6 · Canvas | Дошка малює лінії, стрілки та прямокутники через Canvas 2D. | [Canvas](labs/studio/src/Board.vue) |
| QA4 · Виправлення вразливості | Виправлення для окремої сторонньої вебсистеми ще не виконано. | — |
| B8 · Черга завдань | RabbitMQ ставить індексацію в чергу. Worker обробляє завдання та повторює невдалі спроби. | [Брокер](labs/integrations/lab/broker.py), [worker](labs/integrations/lab/worker.py) |
| B9 · Кеш API | Кеш категорій і платформ у пам’яті одного процесу. Запис оновлює відповідний кеш. | [Кеш](backend/app/directories.py), [тест](tests/backend/test_directories.py) |
| C19 · Blob storage | Зображення демонстрації зберігаються в Azurite, локальному емуляторі Azure Blob. | [Копіювання фото](labs/integrations/lab/catalog.py), [Compose](labs/integrations/compose.yaml) |
| C20 · Web3 | Solidity-реєстр етапів ремонту. Інтерфейс web3.js читає стан і виконує транзакцію на локальній Anvil. | [Контракт](labs/web3/contracts/RepairLedger.sol), [інтерфейс](labs/web3/public/app.js) |
| C21 · ШІ-агент | Локальна Qwen3 через Ollama. SSE передає текст, виклики інструментів і їхні результати. | [Чат і SSE](labs/assistant/chat.mjs), [інтерфейс](labs/assistant/public/app.js) |
| C22 · MCP | Чотири інструменти читання каталогу й один підтверджуваний запис у власний чат покупця. | [Сервер](labs/assistant/mcp.mjs), [перевірка](labs/assistant/test/shop.test.mjs) |
