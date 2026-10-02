# 🎮 PhoenixClub2 — Ігровий інтернет-магазин та сервісний центр

Магазин ігрових консолей, ігор та аксесуарів: каталог, пошук за назвою/описом, кошик і панель адміністратора. Backend: FastAPI + SQLAlchemy async + PostgreSQL. Frontend: Vue 3 + Vite. Docker Compose запускає PostgreSQL, міграції, API та Nginx.

## Запуск через Docker

Потрібен Docker Desktop у режимі Linux containers. Команди з кореня проєкту (PowerShell):

```powershell
python -m venv backend/venv
.\backend\venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\backend\venv\Scripts\python.exe backend/setup_env.py
docker compose up --build -d --wait
```

Якщо `backend/venv` вже існує, використовуйте його. Скрипт запитає новий пароль адміністратора та створить кореневий `.env` із випадковими секретами. Існуючий `.env` не перезаписується. Стандартних паролів немає.

- Сайт: http://localhost:8080
- Адміністратор: http://localhost:8080/admin/login — логін `admin`, пароль із налаштування.
- Перевірка готовності: http://localhost:8080/api/health

Міграції та початкові категорії/платформи виконуються автоматично. Сервіс `migrate` після успіху завершується з кодом 0. База і фото зберігаються в Docker volumes; **не використовуйте `down -v`, якщо дані потрібні**. Існуючі дані MSSQL та фото з локальної папки не переносяться автоматично.

Для публічного сайту потрібні домен, HTTPS, резервні копії та налаштування дозволеного origin. За замовчуванням сайт доступний лише на локальному комп'ютері.

## Можливості та правила

- Каталог і панель адміністратора мають пагінацію; пошук використовує підрядок `ILIKE`.
- Ціни визначає сервер; кількість перевіряється, залишки резервуються в одній транзакції із замовленням.
- Повтор запиту з тим самим ключем не створює ще одне замовлення.
- Скасування нового зарезервованого замовлення повертає залишки один раз.
- Товар із замовленнями не можна видалити; можна змінити його наявність.
- Фото перевіряються за фактичним вмістом: максимум 5 файлів по 5 МБ.
- JWT-автентифікація, bcrypt, обмеження частоти входу/замовлень, конфігурований CORS.
- Таблиці ремонту збережено; повний API/UI для ремонтів ще не реалізовано.

## Документація

- [Запуск, локальна розробка, тести, backup/restore](docs/running.md)
- [PostgreSQL SQL і перенесення даних](database/postgresql/README.md)
- [Порівняння sqlcode.txt і script_for_bd.sql із поточними моделями](docs/database-comparison.md)
- [Початковий аудит і стан виправлень](docs/deployment-review.md)

Поточна SQL-схема: [`database/postgresql/current_schema.sql`](database/postgresql/current_schema.sql). Версійні міграції: `backend/migrations/`. `001_schema.sql` залишено як історичний baseline для порівняння.

## Перевірка

```powershell
.\backend\venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\backend\venv\Scripts\python.exe backend/tests/create_env.py
docker compose --env-file .env.test -p phoenixclub-check up --build -d --wait
.\backend\venv\Scripts\python.exe -m pytest backend/tests -q
npm.cmd test --prefix frontend
```

Перевірка використовує окремий Docker project і тестові дані. Детальніші команди, зокрема перевірка міграцій, наведені в [інструкції запуску](docs/running.md).

Розроблено для **PhoenixClub**. Всі права захищені © 2026.
