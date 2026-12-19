-- =============================================================================
-- AutoCare Pro — Набір SQL-запитів різної складності (Рівні 1 та 2)
-- Файл: database/queries.sql
-- =============================================================================

-- Запит 1 (Проста фільтрація та сортування):
-- Активні замовлення, відсортовані за датою створення
SELECT order_id, status, problem_description, total_amount, created_at
FROM work_orders
WHERE status IN ('pending', 'in_progress', 'waiting_parts')
ORDER BY created_at DESC;

-- Запит 2 (INNER JOIN — 3 таблиці):
-- Автомобілі клієнтів із детальною контактною інформацією
SELECT
    c.first_name || ' ' || c.last_name AS client_name,
    c.phone,
    v.make || ' ' || v.model AS vehicle,
    v.year,
    v.license_plate,
    v.mileage
FROM vehicles v
INNER JOIN clients c ON c.client_id = v.client_id
ORDER BY c.last_name, v.year DESC;

-- Запит 3 (Агрегація з GROUP BY та HAVING):
-- Статистика виконаних замовлень та виручки по механіках
SELECT
    m.first_name || ' ' || m.last_name AS mechanic_name,
    m.specialization,
    COUNT(w.order_id) AS completed_orders,
    ROUND(SUM(w.total_amount), 2) AS total_revenue,
    ROUND(AVG(w.total_amount), 2) AS avg_order_amount
FROM mechanics m
INNER JOIN work_orders w ON w.mechanic_id = m.mechanic_id
WHERE w.status = 'completed'
GROUP BY m.mechanic_id, m.first_name, m.last_name, m.specialization
HAVING COUNT(w.order_id) >= 1
ORDER BY total_revenue DESC;

-- Запит 4 (Підзапит):
-- Замовлення, сума яких перевищує середній чек по сервісу
SELECT
    order_id,
    status,
    total_amount,
    ROUND(total_amount - (SELECT AVG(total_amount) FROM work_orders WHERE status = 'completed'), 2) AS above_avg
FROM work_orders
WHERE status = 'completed'
  AND total_amount > (SELECT AVG(total_amount) FROM work_orders WHERE status = 'completed')
ORDER BY total_amount DESC;

-- Запит 5 (Багатотабличний JOIN):
-- Повна розшифровка замовлення: клієнт, авто, механік, послуги
SELECT
    w.order_id,
    c.last_name || ' ' || c.first_name AS client_name,
    v.make || ' ' || v.model AS vehicle,
    COALESCE(m.last_name || ' ' || m.first_name, 'Не призначено') AS mechanic,
    s.name AS service_name,
    os.quantity,
    os.price_at_order,
    (os.quantity * os.price_at_order) AS line_total
FROM work_orders w
INNER JOIN vehicles v ON v.vehicle_id = w.vehicle_id
INNER JOIN clients c ON c.client_id = v.client_id
LEFT JOIN mechanics m ON m.mechanic_id = w.mechanic_id
INNER JOIN order_services os ON os.order_id = w.order_id
INNER JOIN services s ON s.service_id = os.service_id
ORDER BY w.order_id, s.name;

-- Запит 6 (Аналітичний — Рівень 2):
-- Топ найпопулярніших категорій послуг за кількістю замовлень та доходом
SELECT
    sc.name AS category_name,
    COUNT(os.service_id) AS times_ordered,
    SUM(os.quantity) AS total_units,
    ROUND(SUM(os.quantity * os.price_at_order), 2) AS total_service_revenue
FROM service_categories sc
INNER JOIN services s ON s.category_id = sc.category_id
INNER JOIN order_services os ON os.service_id = s.service_id
GROUP BY sc.category_id, sc.name
ORDER BY total_service_revenue DESC;

-- Запит 7 (Аналітичний — CTE + віконна функція):
-- Помісячна виручка з накопичувальним підсумком (Running Total)
WITH monthly_stats AS (
    SELECT
        TO_CHAR(DATE_TRUNC('month', completed_at), 'YYYY-MM') AS month_label,
        COUNT(*) AS orders_count,
        SUM(total_amount) AS monthly_revenue
    FROM work_orders
    WHERE status = 'completed' AND completed_at IS NOT NULL
    GROUP BY DATE_TRUNC('month', completed_at)
)
SELECT
    month_label,
    orders_count,
    ROUND(monthly_revenue, 2) AS monthly_revenue,
    ROUND(SUM(monthly_revenue) OVER (ORDER BY month_label), 2) AS cumulative_revenue,
    ROUND(
        monthly_revenue - LAG(monthly_revenue) OVER (ORDER BY month_label),
        2
    ) AS mom_change
FROM monthly_stats
ORDER BY month_label;

-- Запит 8 (Аналітичний — Аналіз клієнтської цінності LTV):
-- Клієнти за загальною сумою витрат та кількістю автомобілів
SELECT
    c.client_id,
    c.first_name || ' ' || c.last_name AS client_name,
    c.phone,
    COUNT(DISTINCT v.vehicle_id) AS vehicles_count,
    COUNT(DISTINCT w.order_id) AS orders_count,
    COALESCE(SUM(p.amount) FILTER (WHERE p.payment_status = 'paid'), 0) AS total_paid
FROM clients c
LEFT JOIN vehicles v ON v.client_id = c.client_id
LEFT JOIN work_orders w ON w.vehicle_id = v.vehicle_id
LEFT JOIN payments p ON p.order_id = w.order_id
GROUP BY c.client_id, c.first_name, c.last_name, c.phone
ORDER BY total_paid DESC, orders_count DESC;
