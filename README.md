# 🎮 PhoenixClub2 — Ігровий інтернет-магазин та сервісний центр

Сучасна платформа електронної комерції для продажу ігрових консолей, дисків та аксесуарів, а також управління замовленнями через захищену панель адміністратора.

---

## 🌟 Основні можливості

- **Каталог товарів:** Фільтрація за категоріями (Консолі, Ігри, Аксесуари), бейджі стану (Новий / Вживаний), акційні ціни (SALE).
- **Пошук товарів:** Повнотекстовий пошук за назвою та описом товарів безпосередньо з шапки сайту.
- **Кошик та швидке замовлення:** Реактивний кошик зі збереженням у `localStorage`, зміною кількості товарів та оформленням замовлення.
- **Панель адміністратора:**
  - Захищений вхід за допомогою JWT (JSON Web Tokens) та хешування паролів `bcrypt`.
  - Повне керування каталогом: додавання, редагування, зміна наявності в 1 клік, видалення.
  - Мульти-завантаження фотографій з вибором головного фото, валідацією типів (JPG, PNG, WebP) та обмеженням розміру.
  - Вкладка **"Замовлення"**: перегляд списку замовлень, контактних даних клієнта, складу кошика та зміна статусу (`новий`, `підтверджено`, `відправлено`, `виконано`, `скасовано`).
- **Безпека:**
  - Захист від підбору паролів (Rate limiting через `slowapi`).
  - Безпечний CORS з конфігурацією дозволених доменів через змінні середовища.
  - Валідація завантажуваних файлів (захист від небезпечних розширень та переповнення сховища).

---

## 🛠️ Стек технологій

| Сфера | Технології |
|---|---|
| **Backend** | Python 3.12+, FastAPI, SQLAlchemy (Async), Uvicorn, Pydantic, SlowAPI, python-jose, bcrypt |
| **Frontend** | Vue 3 (Composition API), Vite, Vue Router (Lazy-loaded routes), Axios |
| **База даних** | SQL Server (ODBC Driver 18) / Будь-яка сумісна з SQLAlchemy через `DATABASE_URL` |
| **DevOps** | Docker, Docker Compose, Nginx |

---

## 🚀 Швидкий запуск

### 1. Клонування репозиторію

```bash
git clone https://github.com/vladb/phoenixclub2.git
cd phoenixclub2
```

---

### 2. Налаштування Backend

1. Перейдіть до папки `backend`:
   ```bash
   cd backend
   ```
2. Створіть та активуйте віртуальне оточення:
   ```bash
   python -m venv venv
   # Windows:
   .\venv\Scripts\activate
   # Linux/macOS:
   source venv/bin/activate
   ```
3. Встановіть залежності:
   ```bash
   pip install -r requirements.txt
   ```
4. Створіть файл конфігурації `.env` на основі `.env.example`:
   ```bash
   copy .env.example .env   # або cp .env.example .env на Linux
   ```
   > За замовчуванням у режимі розробки:
   > - Користувач: `admin`
   > - Пароль: `admin123`
5. Ініціалізуйте початкові категорії та таблиці бази даних:
   ```bash
   python seed.py
   ```
6. Запустіть сервер:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
   *API Swagger документація буде доступна за адресою: [http://localhost:8000/docs](http://localhost:8000/docs)*

---

### 3. Налаштування Frontend

1. Відкрийте новий термінал та перейдіть до папки `frontend`:
   ```bash
   cd frontend
   ```
2. Встановіть залежності:
   ```bash
   npm install
   ```
3. Запустіть сервер розробки:
   ```bash
   npm run dev
   ```
   *Сайт буде доступний за адресою: [http://localhost:5173](http://localhost:5173)*
4. Для збірки в production:
   ```bash
   npm run build
   ```

---

## 🐳 Запуск через Docker Compose

Для розгортання всього проєкту (Frontend на Nginx + Backend на FastAPI):

```bash
docker compose up --build -d
```

- Веб-сайт: `http://localhost`
- API Backend: `http://localhost:8000`

---

## 🔐 Зміна пароля адміністратора

Щоб згенерувати новий хеш для власного пароля, запустіть у терміналі Python:

```bash
python -c "import bcrypt; print(bcrypt.hashpw(b'ВАШ_НОВИЙ_ПАРОЛЬ', bcrypt.gensalt()).decode())"
```

Скопіюйте згенерований рядок та вставте його у `backend/.env`:

```env
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=$2b$12$...
```

---

## 📁 Структура проєкту

```
phoenixclub2/
├── backend/
│   ├── app/
│   │   ├── auth.py          # JWT аутентифікація, перевірка паролів, токени
│   │   ├── database.py      # Підключення до БД, асинхронні сесії
│   │   ├── main.py          # Ендпоінти API, валідація, middleware
│   │   ├── models.py        # SQLAlchemy моделі даних
│   │   └── schemas.py       # Pydantic моделі запитів/відповідей
│   ├── static/uploads/      # Директорія для завантажених фотографій
│   ├── .env.example         # Шаблон змінних середовища
│   ├── Dockerfile           # Docker образ бекенду
│   ├── requirements.txt     # Зафіксовані залежності Python
│   └── seed.py              # Скрипт початкового наповнення категорій
├── frontend/
│   ├── src/
│   │   ├── assets/          # Логотип та статичні ресурси
│   │   ├── views/           # Сторінки (Головна, Категорії, Товар, Адмінка, 404)
│   │   ├── api.js           # Налаштований клієнт Axios з Bearer-інтерцептором
│   │   ├── cart.js          # Реактивний модуль кошика товарів
│   │   ├── router.js        # Vue Router з lazy-loading та Route Guards
│   │   └── App.vue          # Головний макет, шапка, пошук, модальний кошик
│   ├── Dockerfile           # Multi-stage Docker образ (Node -> Nginx)
│   ├── nginx.conf           # Конфігурація Nginx реверс-проксі
│   └── vite.config.js       # Конфігурація збірки Vite
├── docker-compose.yml       # Специфікація Docker контейнерів
└── README.md
```

---

## 📄 Ліцензія

Розроблено для **PhoenixClub**. Всі права захищені © 2026.
