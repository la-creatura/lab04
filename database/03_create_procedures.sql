-- =============================================================================
-- AutoCare Pro — Збережені процедури та функції (Рівень 2)
-- Файл: database/03_create_procedures.sql
-- =============================================================================

-- Функція 1: Створення замовлення з автоматичним пошуком/створенням клієнта та авто
CREATE OR REPLACE FUNCTION create_work_order_with_client(
    p_first_name    VARCHAR,
    p_last_name     VARCHAR,
    p_phone         VARCHAR,
    p_email         VARCHAR,
    p_make          VARCHAR,
    p_model         VARCHAR,
    p_year          INT,
    p_vin           VARCHAR,
    p_license_plate VARCHAR,
    p_mechanic_id   INT,
    p_description   TEXT
) RETURNS INT AS $$
DECLARE
    v_client_id  INT;
    v_vehicle_id INT;
    v_order_id   INT;
BEGIN
    IF p_year < 1950 OR p_year > EXTRACT(YEAR FROM CURRENT_DATE)::INT + 1 THEN
        RAISE EXCEPTION 'Некоректний рік випуску автомобіля: %', p_year;
    END IF;

    IF LENGTH(TRIM(p_vin)) <> 17 THEN
        RAISE EXCEPTION 'VIN-код повинен містити рівно 17 символів';
    END IF;

    -- Знайти або створити клієнта за номером телефону
    SELECT client_id INTO v_client_id
    FROM clients
    WHERE phone = p_phone;

    IF v_client_id IS NULL THEN
        INSERT INTO clients (first_name, last_name, phone, email)
        VALUES (p_first_name, p_last_name, p_phone, NULLIF(TRIM(p_email), ''))
        RETURNING client_id INTO v_client_id;
    END IF;

    -- Знайти або створити автомобіль за VIN
    SELECT vehicle_id INTO v_vehicle_id
    FROM vehicles
    WHERE vin = UPPER(TRIM(p_vin));

    IF v_vehicle_id IS NULL THEN
        INSERT INTO vehicles (client_id, make, model, year, vin, license_plate)
        VALUES (v_client_id, p_make, p_model, p_year, UPPER(TRIM(p_vin)), UPPER(TRIM(p_license_plate)))
        RETURNING vehicle_id INTO v_vehicle_id;
    END IF;

    -- Створити замовлення-наряд
    INSERT INTO work_orders (vehicle_id, mechanic_id, status, problem_description)
    VALUES (v_vehicle_id, p_mechanic_id, 'pending', p_description)
    RETURNING order_id INTO v_order_id;

    RETURN v_order_id;
END;
$$ LANGUAGE plpgsql;

-- Функція 2: Атомарне додавання запчастини до замовлення зі списанням зі складу
CREATE OR REPLACE FUNCTION add_part_to_order(
    p_order_id INT,
    p_part_id  INT,
    p_quantity INT
) RETURNS DECIMAL(12, 2) AS $$
DECLARE
    v_unit_price DECIMAL(10, 2);
    v_stock      INT;
    v_status     VARCHAR(20);
    v_new_total  DECIMAL(12, 2);
BEGIN
    IF p_quantity <= 0 THEN
        RAISE EXCEPTION 'Кількість запчастин має бути більшою за 0';
    END IF;

    SELECT status INTO v_status
    FROM work_orders
    WHERE order_id = p_order_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Замовлення #% не знайдено', p_order_id;
    END IF;

    IF v_status IN ('completed', 'cancelled') THEN
        RAISE EXCEPTION 'Неможливо додати запчастину до замовлення зі статусом %', v_status;
    END IF;

    -- Блокування рядка запчастини для уникнення race condition
    SELECT unit_price, stock_quantity
    INTO v_unit_price, v_stock
    FROM parts
    WHERE part_id = p_part_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Запчастину #% не знайдено', p_part_id;
    END IF;

    IF v_stock < p_quantity THEN
        RAISE EXCEPTION 'Недостатньо запчастин на складі (доступно: %, потрібно: %)', v_stock, p_quantity;
    END IF;

    -- Списати зі складу
    UPDATE parts
    SET stock_quantity = stock_quantity - p_quantity
    WHERE part_id = p_part_id;

    -- Додати або оновити позицію в замовленні
    INSERT INTO order_parts (order_id, part_id, quantity, unit_price_at_order)
    VALUES (p_order_id, p_part_id, p_quantity, v_unit_price)
    ON CONFLICT (order_id, part_id)
    DO UPDATE SET quantity = order_parts.quantity + EXCLUDED.quantity;

    SELECT total_amount INTO v_new_total
    FROM work_orders
    WHERE order_id = p_order_id;

    RETURN v_new_total;
END;
$$ LANGUAGE plpgsql;

-- Функція 3: Завершення замовлення та автоматичне формування оплати
CREATE OR REPLACE FUNCTION complete_work_order(
    p_order_id       INT,
    p_payment_method VARCHAR
) RETURNS TABLE (
    order_id       INT,
    total_amount   DECIMAL(12, 2),
    payment_id     INT,
    payment_method VARCHAR,
    completed_at   TIMESTAMP
) AS $$
DECLARE
    v_status       VARCHAR(20);
    v_total        DECIMAL(12, 2);
    v_payment_id   INT;
    v_completed_at TIMESTAMP;
BEGIN
    IF p_payment_method NOT IN ('cash', 'card', 'bank_transfer') THEN
        RAISE EXCEPTION 'Непідтримуваний спосіб оплати: %', p_payment_method;
    END IF;

    SELECT w.status, w.total_amount
    INTO v_status, v_total
    FROM work_orders w
    WHERE w.order_id = p_order_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Замовлення #% не знайдено', p_order_id;
    END IF;

    IF v_status = 'completed' THEN
        RAISE EXCEPTION 'Замовлення #% вже завершено', p_order_id;
    END IF;

    IF v_status = 'cancelled' THEN
        RAISE EXCEPTION 'Неможливо завершити скасоване замовлення #%', p_order_id;
    END IF;

    IF v_total <= 0 THEN
        RAISE EXCEPTION 'Неможливо завершити замовлення #% з нульовою сумою', p_order_id;
    END IF;

    v_completed_at := CURRENT_TIMESTAMP;

    UPDATE work_orders
    SET status = 'completed',
        completed_at = v_completed_at,
        updated_at = v_completed_at
    WHERE work_orders.order_id = p_order_id;

    INSERT INTO payments (order_id, amount, payment_method, payment_status, paid_at)
    VALUES (p_order_id, v_total, p_payment_method, 'paid', v_completed_at)
    RETURNING payments.payment_id INTO v_payment_id;

    RETURN QUERY SELECT p_order_id, v_total, v_payment_id, p_payment_method, v_completed_at;
END;
$$ LANGUAGE plpgsql;

-- Функція 4: Детальна статистика продуктивності механіка
CREATE OR REPLACE FUNCTION get_mechanic_statistics(p_mechanic_id INT)
RETURNS TABLE (
    mechanic_name   TEXT,
    total_orders    INT,
    completed_count INT,
    active_count    INT,
    total_revenue   DECIMAL(12, 2),
    avg_order_value DECIMAL(12, 2)
) AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM mechanics WHERE mechanic_id = p_mechanic_id) THEN
        RAISE EXCEPTION 'Механіка #% не знайдено', p_mechanic_id;
    END IF;

    RETURN QUERY
    SELECT
        (m.first_name || ' ' || m.last_name)::TEXT AS mechanic_name,
        COUNT(w.order_id)::INT AS total_orders,
        COUNT(w.order_id) FILTER (WHERE w.status = 'completed')::INT AS completed_count,
        COUNT(w.order_id) FILTER (WHERE w.status IN ('pending', 'in_progress', 'waiting_parts'))::INT AS active_count,
        COALESCE(SUM(w.total_amount) FILTER (WHERE w.status = 'completed'), 0)::DECIMAL(12, 2) AS total_revenue,
        COALESCE(AVG(w.total_amount) FILTER (WHERE w.status = 'completed'), 0)::DECIMAL(12, 2) AS avg_order_value
    FROM mechanics m
    LEFT JOIN work_orders w ON w.mechanic_id = m.mechanic_id
    WHERE m.mechanic_id = p_mechanic_id
    GROUP BY m.mechanic_id, m.first_name, m.last_name;
END;
$$ LANGUAGE plpgsql;
