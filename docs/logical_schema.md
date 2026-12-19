# Логічна схема бази даних AutoCare Pro (3НФ)

## 1. Обґрунтування нормалізації

### Перша нормальна форма (1НФ)
- Усі атрибути у всіх таблицях є атомарними (не містять списків, масивів або повторюваних груп).
- Телефони, імена, марки, моделі, ціни та дати зберігаються в окремих типізованих стовпцях.
- Зв'язки «багато-до-багатьох» між замовленнями та послугами/запчастинами винесені в окремі таблиці `order_services` та `order_parts`.

### Друга нормальна форма (2НФ)
- Усі таблиці з простим первинним ключем (`clients`, `vehicles`, `mechanics`, `service_categories`, `services`, `suppliers`, `parts`, `work_orders`, `payments`, `users`, `api_keys`, `operation_logs`, `order_status_audit`) автоматично відповідають 2НФ.
- У проміжних таблицях зі складеним ключем:
  - `order_services(order_id, service_id)`: атрибути `quantity` та `price_at_order` повністю залежать від усієї пари `(order_id, service_id)`.
  - `order_parts(order_id, part_id)`: атрибути `quantity` та `unit_price_at_order` повністю залежать від усієї пари `(order_id, part_id)`.

### Третя нормальна форма (3НФ)
- Категорії послуг винесені в окрему таблицю `service_categories`, щоб назва та опис категорії не залежали транзитивно від `service_id`.
- Дані постачальників винесені в окрему таблицю `suppliers`, щоб контактні дані постачальника не дублювалися в `parts`.
- Дані клієнтів винесені в `clients`, а автомобілів — у `vehicles` (зв'язок `1:N`).
- У `work_orders` зберігається лише `vehicle_id`, а власник отримується через JOIN з `vehicles` → `clients` без надлишкового дублювання `client_id`.
- *Свідома керована денормалізація:* поле `work_orders.total_amount` підтримується автоматично тригером `recalc_order_total()` для швидкої вибірки та індексованого сортування замовлень за сумою; історичні ціни `price_at_order` та `unit_price_at_order` фіксують вартість на момент оформлення замовлення (не залежать від майбутньої зміни прайсу).

## 2. Перелік таблиць та ключів

| Таблиця | PK | FK | Ключові обмеження |
|---|---|---|---|
| `clients` | `client_id` | — | `phone UNIQUE`, `email UNIQUE`, CHECK на формат |
| `vehicles` | `vehicle_id` | `client_id → clients` | `vin UNIQUE (len=17)`, `license_plate UNIQUE`, CHECK на `year`, `mileage` |
| `mechanics` | `mechanic_id` | — | `phone UNIQUE`, `email UNIQUE`, `hourly_rate > 0` |
| `service_categories` | `category_id` | — | `name UNIQUE` |
| `services` | `service_id` | `category_id → service_categories` | `name UNIQUE`, `base_price >= 0`, `duration_minutes > 0` |
| `suppliers` | `supplier_id` | — | `name UNIQUE`, `email UNIQUE` |
| `parts` | `part_id` | `supplier_id → suppliers` | `sku UNIQUE`, `stock_quantity >= 0`, `unit_price >= 0` |
| `work_orders` | `order_id` | `vehicle_id → vehicles`, `mechanic_id → mechanics` | `status CHECK IN (...)`, `completed_at >= created_at` |
| `order_services` | `(order_id, service_id)` | `order_id`, `service_id` | `quantity > 0`, `price_at_order >= 0` |
| `order_parts` | `(order_id, part_id)` | `order_id`, `part_id` | `quantity > 0`, `unit_price_at_order >= 0` |
| `payments` | `payment_id` | `order_id → work_orders` | `amount > 0`, `payment_method CHECK IN (...)` |
| `users` | `user_id` | — | `username UNIQUE`, `email UNIQUE`, `role CHECK IN (...)` |
| `api_keys` | `key_id` | `user_id → users` | `api_key UNIQUE` |
| `order_status_audit` | `audit_id` | `order_id → work_orders` | Заповнюється тригером |
| `operation_logs` | `log_id` | `user_id → users` | Аудит операцій системи |

## 3. Представлення, функції та тригери

- **Функції:** `create_work_order_with_client`, `add_part_to_order`, `complete_work_order`, `get_mechanic_statistics`
- **Тригери:** `trg_recalc_total_on_services`, `trg_recalc_total_on_parts`, `trg_order_status_audit`, `trg_work_orders_updated_at`, `trg_normalize_vehicle_ids`, `trg_log_part_stock`
- **Представлення:** `v_order_details`, `v_mechanic_workload`, `v_low_stock_parts`, `v_monthly_revenue`
