-- =============================================================================
-- AutoCare Pro — Журнал аудиту операцій (Рівень 3)
-- Файл: database/07_create_audit.sql
-- =============================================================================

CREATE TABLE IF NOT EXISTS operation_logs (
    log_id      SERIAL PRIMARY KEY,
    user_id     INT          REFERENCES users(user_id) ON DELETE SET NULL,
    username    VARCHAR(60)  NOT NULL DEFAULT 'system',
    action      VARCHAR(40)  NOT NULL,
    entity_type VARCHAR(50)  NOT NULL,
    entity_id   INT,
    details     TEXT,
    ip_address  VARCHAR(45),
    created_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_operation_logs_created_at
    ON operation_logs(created_at DESC);

CREATE INDEX IF NOT EXISTS idx_operation_logs_action_entity
    ON operation_logs(action, entity_type);

-- Тригер для автоматичного логування критичних змін залишків запчастин
CREATE OR REPLACE FUNCTION log_part_stock_change()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND OLD.stock_quantity IS DISTINCT FROM NEW.stock_quantity THEN
        INSERT INTO operation_logs (username, action, entity_type, entity_id, details)
        VALUES (
            current_user,
            'STOCK_UPDATE',
            'parts',
            NEW.part_id,
            FORMAT('SKU %s: залишок змінено з %s на %s', NEW.sku, OLD.stock_quantity, NEW.stock_quantity)
        );
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_log_part_stock ON parts;
CREATE TRIGGER trg_log_part_stock
AFTER UPDATE ON parts
FOR EACH ROW
EXECUTE FUNCTION log_part_stock_change();

-- Початкові записи аудиту для демонстрації журналу
INSERT INTO operation_logs (user_id, username, action, entity_type, entity_id, details, ip_address)
SELECT u.user_id, u.username, 'INIT', 'system', NULL, 'Базу даних AutoCare Pro успішно ініціалізовано', '127.0.0.1'
FROM users u
WHERE u.username = 'admin';
