-- =============================================================================
-- AutoCare Pro — Система обліку автосервісу
-- Файл: database/01_create_tables.sql
-- Опис: Створення реляційних таблиць у 3НФ, обмежень цілісності та індексів
-- СУБД: PostgreSQL 17
-- =============================================================================

-- 1. Клієнти автосервісу
CREATE TABLE IF NOT EXISTS clients (
    client_id   SERIAL PRIMARY KEY,
    first_name  VARCHAR(60)  NOT NULL CHECK (LENGTH(TRIM(first_name)) >= 2),
    last_name   VARCHAR(60)  NOT NULL CHECK (LENGTH(TRIM(last_name)) >= 2),
    phone       VARCHAR(20)  NOT NULL UNIQUE CHECK (phone ~ '^\+?[0-9\-\(\) ]{7,20}$'),
    email       VARCHAR(120) UNIQUE CHECK (email IS NULL OR email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
    address     VARCHAR(255),
    created_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. Транспортні засоби (зв'язок 1:N з clients)
CREATE TABLE IF NOT EXISTS vehicles (
    vehicle_id    SERIAL PRIMARY KEY,
    client_id     INT         NOT NULL REFERENCES clients(client_id) ON DELETE CASCADE,
    make          VARCHAR(60) NOT NULL CHECK (LENGTH(TRIM(make)) >= 2),
    model         VARCHAR(60) NOT NULL CHECK (LENGTH(TRIM(model)) >= 1),
    year          INT         NOT NULL CHECK (year >= 1950 AND year <= EXTRACT(YEAR FROM CURRENT_DATE)::INT + 1),
    vin           VARCHAR(17) NOT NULL UNIQUE CHECK (LENGTH(vin) = 17),
    license_plate VARCHAR(20) NOT NULL UNIQUE CHECK (LENGTH(TRIM(license_plate)) >= 4),
    color         VARCHAR(30),
    mileage       INT         NOT NULL DEFAULT 0 CHECK (mileage >= 0),
    created_at    TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. Механіки / майстри
CREATE TABLE IF NOT EXISTS mechanics (
    mechanic_id    SERIAL PRIMARY KEY,
    first_name     VARCHAR(60)    NOT NULL CHECK (LENGTH(TRIM(first_name)) >= 2),
    last_name      VARCHAR(60)    NOT NULL CHECK (LENGTH(TRIM(last_name)) >= 2),
    specialization VARCHAR(100)   NOT NULL,
    phone          VARCHAR(20)    NOT NULL UNIQUE,
    email          VARCHAR(120)   UNIQUE,
    hourly_rate    DECIMAL(10, 2) NOT NULL CHECK (hourly_rate > 0),
    hire_date      DATE           NOT NULL DEFAULT CURRENT_DATE,
    is_active      BOOLEAN        NOT NULL DEFAULT TRUE
);

-- 4. Категорії послуг (нормалізація 3НФ для services)
CREATE TABLE IF NOT EXISTS service_categories (
    category_id SERIAL PRIMARY KEY,
    name        VARCHAR(80) NOT NULL UNIQUE,
    description TEXT
);

-- 5. Каталог послуг (зв'язок 1:N з service_categories)
CREATE TABLE IF NOT EXISTS services (
    service_id       SERIAL PRIMARY KEY,
    category_id      INT            NOT NULL REFERENCES service_categories(category_id) ON DELETE RESTRICT,
    name             VARCHAR(120)   NOT NULL UNIQUE,
    description      TEXT,
    base_price       DECIMAL(10, 2) NOT NULL CHECK (base_price >= 0),
    duration_minutes INT            NOT NULL CHECK (duration_minutes > 0)
);

-- 6. Постачальники запчастин
CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id    SERIAL PRIMARY KEY,
    name           VARCHAR(120) NOT NULL UNIQUE,
    contact_person VARCHAR(100),
    phone          VARCHAR(20)  NOT NULL,
    email          VARCHAR(120) UNIQUE,
    city           VARCHAR(80)
);

-- 7. Запчастини на складі (зв'язок 1:N з suppliers)
CREATE TABLE IF NOT EXISTS parts (
    part_id         SERIAL PRIMARY KEY,
    supplier_id     INT            NOT NULL REFERENCES suppliers(supplier_id) ON DELETE RESTRICT,
    sku             VARCHAR(40)    NOT NULL UNIQUE,
    name            VARCHAR(120)   NOT NULL,
    brand           VARCHAR(80),
    unit_price      DECIMAL(10, 2) NOT NULL CHECK (unit_price >= 0),
    stock_quantity  INT            NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    min_stock_level INT            NOT NULL DEFAULT 5 CHECK (min_stock_level >= 0)
);

-- 8. Замовлення-наряди (центральна таблиця операцій)
CREATE TABLE IF NOT EXISTS work_orders (
    order_id            SERIAL PRIMARY KEY,
    vehicle_id          INT            NOT NULL REFERENCES vehicles(vehicle_id) ON DELETE RESTRICT,
    mechanic_id         INT            REFERENCES mechanics(mechanic_id) ON DELETE SET NULL,
    status              VARCHAR(20)    NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'in_progress', 'waiting_parts', 'completed', 'cancelled')),
    problem_description TEXT           NOT NULL CHECK (LENGTH(TRIM(problem_description)) >= 5),
    created_at          TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at        TIMESTAMP,
    total_amount        DECIMAL(12, 2) NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    notes               TEXT,
    CHECK (completed_at IS NULL OR completed_at >= created_at)
);

-- 9. Послуги у замовленні (проміжна таблиця M:N між work_orders та services)
CREATE TABLE IF NOT EXISTS order_services (
    order_id       INT            NOT NULL REFERENCES work_orders(order_id) ON DELETE CASCADE,
    service_id     INT            NOT NULL REFERENCES services(service_id) ON DELETE RESTRICT,
    quantity       INT            NOT NULL DEFAULT 1 CHECK (quantity > 0),
    price_at_order DECIMAL(10, 2) NOT NULL CHECK (price_at_order >= 0),
    PRIMARY KEY (order_id, service_id)
);

-- 10. Запчастини у замовленні (проміжна таблиця M:N між work_orders та parts)
CREATE TABLE IF NOT EXISTS order_parts (
    order_id            INT            NOT NULL REFERENCES work_orders(order_id) ON DELETE CASCADE,
    part_id             INT            NOT NULL REFERENCES parts(part_id) ON DELETE RESTRICT,
    quantity            INT            NOT NULL DEFAULT 1 CHECK (quantity > 0),
    unit_price_at_order DECIMAL(10, 2) NOT NULL CHECK (unit_price_at_order >= 0),
    PRIMARY KEY (order_id, part_id)
);

-- 11. Оплати замовлень (зв'язок 1:N з work_orders)
CREATE TABLE IF NOT EXISTS payments (
    payment_id     SERIAL PRIMARY KEY,
    order_id       INT            NOT NULL REFERENCES work_orders(order_id) ON DELETE CASCADE,
    amount         DECIMAL(12, 2) NOT NULL CHECK (amount > 0),
    payment_method VARCHAR(20)    NOT NULL CHECK (payment_method IN ('cash', 'card', 'bank_transfer')),
    payment_status VARCHAR(20)    NOT NULL DEFAULT 'paid' CHECK (payment_status IN ('paid', 'refunded')),
    paid_at        TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- =============================================================================
-- Індекси для оптимізації продуктивності запитів
-- =============================================================================

-- Зовнішні ключі та пошук
CREATE INDEX IF NOT EXISTS idx_vehicles_client_id     ON vehicles(client_id);
CREATE INDEX IF NOT EXISTS idx_vehicles_make_model    ON vehicles(make, model);
CREATE INDEX IF NOT EXISTS idx_services_category_id   ON services(category_id);
CREATE INDEX IF NOT EXISTS idx_parts_supplier_id      ON parts(supplier_id);
CREATE INDEX IF NOT EXISTS idx_work_orders_vehicle_id ON work_orders(vehicle_id);
CREATE INDEX IF NOT EXISTS idx_work_orders_mechanic_id ON work_orders(mechanic_id);
CREATE INDEX IF NOT EXISTS idx_payments_order_id      ON payments(order_id);

-- Складені індекси для фільтрації та сортування
CREATE INDEX IF NOT EXISTS idx_work_orders_status_created
    ON work_orders(status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_clients_last_first_name
    ON clients(last_name, first_name);

-- Часткові індекси (Partial Indexes) для типових операційних запитів
CREATE INDEX IF NOT EXISTS idx_work_orders_active
    ON work_orders(created_at DESC)
    WHERE status IN ('pending', 'in_progress', 'waiting_parts');

CREATE INDEX IF NOT EXISTS idx_parts_low_stock
    ON parts(stock_quantity, min_stock_level)
    WHERE stock_quantity <= min_stock_level;
