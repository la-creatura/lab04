-- =============================================================================
-- AutoCare Pro — Представлення (Views) для спрощеного доступу до даних (Рівень 2)
-- Файл: database/05_create_views.sql
-- =============================================================================

-- Представлення 1: Повна інформація про замовлення-наряди
CREATE OR REPLACE VIEW v_order_details AS
SELECT
    w.order_id,
    w.status,
    w.problem_description,
    w.total_amount,
    w.created_at,
    w.updated_at,
    w.completed_at,
    w.notes,
    v.vehicle_id,
    v.make || ' ' || v.model || ' (' || v.year || ')' AS vehicle_name,
    v.license_plate,
    v.vin,
    c.client_id,
    c.first_name || ' ' || c.last_name AS client_name,
    c.phone AS client_phone,
    m.mechanic_id,
    COALESCE(m.first_name || ' ' || m.last_name, 'Не призначено') AS mechanic_name,
    (SELECT COUNT(*) FROM order_services os WHERE os.order_id = w.order_id) AS services_count,
    (SELECT COUNT(*) FROM order_parts op WHERE op.order_id = w.order_id) AS parts_count,
    COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.order_id = w.order_id AND p.payment_status = 'paid'), 0) AS paid_amount
FROM work_orders w
INNER JOIN vehicles v ON v.vehicle_id = w.vehicle_id
INNER JOIN clients c ON c.client_id = v.client_id
LEFT JOIN mechanics m ON m.mechanic_id = w.mechanic_id;

-- Представлення 2: Завантаженість та виручка по механіках
CREATE OR REPLACE VIEW v_mechanic_workload AS
SELECT
    m.mechanic_id,
    m.first_name || ' ' || m.last_name AS mechanic_name,
    m.specialization,
    m.is_active,
    COUNT(w.order_id) AS total_orders,
    COUNT(w.order_id) FILTER (WHERE w.status IN ('pending', 'in_progress', 'waiting_parts')) AS active_orders,
    COUNT(w.order_id) FILTER (WHERE w.status = 'completed') AS completed_orders,
    COALESCE(SUM(w.total_amount) FILTER (WHERE w.status = 'completed'), 0)::DECIMAL(12, 2) AS total_revenue,
    COALESCE(AVG(w.total_amount) FILTER (WHERE w.status = 'completed'), 0)::DECIMAL(12, 2) AS avg_order_value
FROM mechanics m
LEFT JOIN work_orders w ON w.mechanic_id = m.mechanic_id
GROUP BY m.mechanic_id, m.first_name, m.last_name, m.specialization, m.is_active;

-- Представлення 3: Запчастини з критично низьким залишком
CREATE OR REPLACE VIEW v_low_stock_parts AS
SELECT
    p.part_id,
    p.sku,
    p.name AS part_name,
    p.brand,
    p.unit_price,
    p.stock_quantity,
    p.min_stock_level,
    (p.min_stock_level - p.stock_quantity) AS deficit,
    s.supplier_id,
    s.name AS supplier_name,
    s.phone AS supplier_phone,
    s.email AS supplier_email
FROM parts p
INNER JOIN suppliers s ON s.supplier_id = p.supplier_id
WHERE p.stock_quantity <= p.min_stock_level
ORDER BY (p.stock_quantity - p.min_stock_level) ASC, p.name ASC;

-- Представлення 4: Помісячна фінансова аналітика
CREATE OR REPLACE VIEW v_monthly_revenue AS
SELECT
    DATE_TRUNC('month', w.completed_at)::DATE AS month_start,
    TO_CHAR(DATE_TRUNC('month', w.completed_at), 'YYYY-MM') AS month_label,
    COUNT(w.order_id) AS completed_orders,
    COALESCE(SUM(w.total_amount), 0)::DECIMAL(12, 2) AS total_revenue,
    COALESCE(AVG(w.total_amount), 0)::DECIMAL(12, 2) AS avg_check
FROM work_orders w
WHERE w.status = 'completed' AND w.completed_at IS NOT NULL
GROUP BY DATE_TRUNC('month', w.completed_at)
ORDER BY month_start ASC;
