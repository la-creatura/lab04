# AutoCare Pro — Лабораторна робота №4

Повноцінна інформаційна система обліку автосервісу, реалізована на **PostgreSQL 17**, **Docker Compose**, **Python (psycopg2)** та **Flask** (Рівні 1, 2 і 3).

## Можливості

### Рівень 1 (Базова система)
- Концептуальна ER-діаграма (`docs/conceptual_model.png`) з 14 сутностями
- Логічна схема у 3НФ (`docs/logical_schema.md`)
- Фізична схема в PostgreSQL (`database/01_create_tables.sql`) з PK, FK, UNIQUE, CHECK обмеженнями та індексами
- Реалістичні тестові дані (`database/02_insert_data.sql`) — 10–14 записів на кожну таблицю
- Набір SQL-запитів різної складності (`database/queries.sql`): фільтрація, JOIN, агрегації, підзапити, CTE, віконні функції
- Консольний застосунок CRUD (`console_app/main.py`)

### Рівень 2 (Розширена БД та вебінтерфейс)
- 4 збережені функції (`database/03_create_procedures.sql`) з транзакційною логікою та обробкою помилок
- 4 тригери (`database/04_create_triggers.sql`) для автоперерахунку сум, аудиту статусів, timestamp та нормалізації VIN/номерів
- 4 представлення (`database/05_create_views.sql`) для аналітики та зручного доступу
- Flask-вебзастосунок (`web_app/app.py`) з HTML-шаблонами, темним інтерфейсом та серверною валідацією

### Рівень 3 (Повноцінна інформаційна система)
- Аутентифікація з ролями (`admin`, `manager`, `mechanic`, `viewer`) та PBKDF2-SHA256 хешуванням паролів
- Журнал аудиту операцій (`operation_logs`) + тригер змін залишків на складі
- Експорт звітів у форматах **Excel (.xlsx)**, **PDF** та **CSV**
- Пошук, фільтрація та сортування
- Графічна візуалізація даних (Matplotlib, base64 PNG)
- RESTful API (`/api/health`, `/api/stats`, `/api/orders`, `/api/clients`, `/api/parts/low-stock`) з автентифікацією по `X-API-Key`
- Механізм резервного копіювання БД через `pg_dump`
- Клієнтська валідація форм на JavaScript
- B-tree, складені та часткові (partial) індекси

## Швидкий запуск

### 1. Запустити PostgreSQL (та pgAdmin) у Docker

```bash
docker compose up -d
```

SQL-скрипти з папки `database/` виконуються автоматично при першому старті контейнера.

- PostgreSQL: `localhost:5432` (БД: `autocare`, логін: `postgres`, пароль: `password`)
- pgAdmin: http://localhost:5050 (`admin@autocare.com` / `admin`)

### 2. Запустити консольний застосунок

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r console_app/requirements.txt
python3 console_app/main.py
```

### 3. Запустити вебзастосунок

```bash
pip install -r web_app/requirements.txt
python3 web_app/app.py
```

Відкрийте у браузері: http://localhost:5000

### Тестові облікові записи

| Логін | Пароль | Роль | Доступ |
|---|---|---|---|
| `admin` | `admin123` | Адміністратор | Повний доступ, видалення, бекапи |
| `manager` | `manager123` | Менеджер | Замовлення, клієнти, авто, склад, звіти |
| `mechanic` | `mechanic123` | Механік | Оновлення статусів, додавання робіт/запчастин |
| `viewer` | `viewer123` | Гість | Лише перегляд |

### Приклад запиту до REST API

```bash
curl -H "X-API-Key: autocare-dev-api-key-2026" http://localhost:5000/api/stats
```

## Структура проєкту

```text
lab04/
├── docker-compose.yml
├── .env
├── README.md
├── docs/
│   ├── conceptual_model.png
│   ├── logical_schema.md
│   └── report.md
├── database/
│   ├── 01_create_tables.sql
│   ├── 02_insert_data.sql
│   ├── 03_create_procedures.sql
│   ├── 04_create_triggers.sql
│   ├── 05_create_views.sql
│   ├── 06_create_users.sql
│   ├── 07_create_audit.sql
│   └── queries.sql
├── console_app/
│   ├── main.py
│   ├── database.py
│   └── requirements.txt
├── web_app/
│   ├── app.py
│   ├── database.py
│   ├── auth.py
│   ├── api.py
│   ├── reports.py
│   ├── charts.py
│   ├── backup.py
│   ├── requirements.txt
│   ├── static/
│   └── templates/
└── scripts/
    └── generate_er_diagram.py
```
