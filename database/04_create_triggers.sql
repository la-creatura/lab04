-- =============================================================================
-- AutoCare Pro — Тригери для автоматизації бізнес-логіки (Рівень 2)
-- Файл: database/04_create_triggers.sql
-- =============================================================================

-- Таблиця історії змін статусів замовлень (наповнюється тригером)
CREATE TABLE IF NOT EXISTS order_status_audit (
    audit_id   SERIAL PRIMARY KEY,
    order_id   INT         NOT NULL REFERENCES work_orders(order_id) ON DELETE CASCADE,
    old_status VARCHAR(20),
    new_status VARCHAR(20) NOT NULL,
    changed_by VARCHAR(60) NOT NULL DEFAULT current_user,
    changed_at TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_order_status_audit_order_id
    ON order_status_audit(order_id, changed_at DESC);

-- Тригер 1: Автоматичний перерахунок загальної суми замовлення (total_amount)
CREATE OR REPLACE FUNCTION recalc_order_total()
RETURNS TRIGGER AS $$
DECLARE
    v_order_id       INT;
    v_services_total DECIMAL(12, 2);
    v_parts_total    DECIMAL(12, 2);
BEGIN
    v_order_id := COALESCE(NEW.order_id, OLD.order_id);

    SELECT COALESCE(SUM(quantity * price_at_order), 0)
    INTO v_services_total
    FROM order_services
    WHERE order_id = v_order_id;

    SELECT COALESCE(SUM(quantity * unit_price_at_order), 0)
    INTO v_parts_total
    FROM order_parts
    WHERE order_id = v_order_id;

    UPDATE work_orders
    SET total_amount = v_services_total + v_parts_total,
        updated_at   = CURRENT_TIMESTAMP
    WHERE order_id = v_order_id;

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_recalc_total_on_services ON order_services;
CREATE TRIGGER trg_recalc_total_on_services
AFTER INSERT OR UPDATE OR DELETE ON order_services
FOR EACH ROW
EXECUTE FUNCTION recalc_order_total();

DROP TRIGGER IF EXISTS trg_recalc_total_on_parts ON order_parts;
CREATE TRIGGER trg_recalc_total_on_parts
AFTER INSERT OR UPDATE OR DELETE ON order_parts
FOR EACH ROW
EXECUTE FUNCTION recalc_order_total();

-- Тригер 2: Логування змін статусу замовлення в order_status_audit
CREATE OR REPLACE FUNCTION log_order_status_change()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO order_status_audit (order_id, old_status, new_status, changed_by)
        VALUES (NEW.order_id, NULL, NEW.status, current_user);
    ELSIF TG_OP = 'UPDATE' AND OLD.status IS DISTINCT FROM NEW.status THEN
        INSERT INTO order_status_audit (order_id, old_status, new_status, changed_by)
        VALUES (NEW.order_id, OLD.status, NEW.status, current_user);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_order_status_audit ON work_orders;
CREATE TRIGGER trg_order_status_audit
AFTER INSERT OR UPDATE ON work_orders
FOR EACH ROW
EXECUTE FUNCTION log_order_status_change();

-- Тригер 3: Автоматичне оновлення поля updated_at перед зміною замовлення
CREATE OR REPLACE FUNCTION touch_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at := CURRENT_TIMESTAMP;
    IF NEW.status = 'completed' AND NEW.completed_at IS NULL THEN
        NEW.completed_at := CURRENT_TIMESTAMP;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_work_orders_updated_at ON work_orders;
CREATE TRIGGER trg_work_orders_updated_at
BEFORE UPDATE ON work_orders
FOR EACH ROW
EXECUTE FUNCTION touch_updated_at();

-- Тригер 4: Автоматичне приведення VIN та держномера до верхнього регістру
CREATE OR REPLACE FUNCTION normalize_vehicle_identifiers()
RETURNS TRIGGER AS $$
BEGIN
    NEW.vin := UPPER(TRIM(NEW.vin));
    NEW.license_plate := UPPER(TRIM(NEW.license_plate));
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_normalize_vehicle_ids ON vehicles;
CREATE TRIGGER trg_normalize_vehicle_ids
BEFORE INSERT OR UPDATE ON vehicles
FOR EACH ROW
EXECUTE FUNCTION normalize_vehicle_identifiers();
