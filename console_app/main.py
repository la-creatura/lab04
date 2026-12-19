"""AutoCare Pro — Консольний застосунок для базових операцій CRUD (Рівень 1)."""

import sys
import psycopg2
from database import Database


STATUS_LABELS = {
    "pending": "Очікує",
    "in_progress": "В роботі",
    "waiting_parts": "Очікує запчастини",
    "completed": "Завершено",
    "cancelled": "Скасовано",
}


def print_table(headers, rows):
    """Render rows as a neat Unicode table without external dependencies."""
    if not rows:
        print("  (Немає записів для відображення)")
        return

    widths = [len(str(h)) for h in headers]
    str_rows = []
    for row in rows:
        srow = [str(cell) if cell is not None else "—" for cell in row]
        for i, val in enumerate(srow):
            widths[i] = max(widths[i], len(val))
        str_rows.append(srow)

    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    header_line = "| " + " | ".join(str(h).ljust(widths[i]) for i, h in enumerate(headers)) + " |"

    print(sep)
    print(header_line)
    print(sep)
    for srow in str_rows:
        print("| " + " | ".join(srow[i].ljust(widths[i]) for i in range(len(widths))) + " |")
    print(sep)


def prompt_non_empty(label):
    """Prompt until the user enters a non-empty string."""
    while True:
        val = input(f"  {label}: ").strip()
        if val:
            return val
        print("  [!] Поле не може бути порожнім.")


def prompt_int(label, default=None):
    """Prompt for a valid integer value."""
    suffix = f" [{default}]" if default is not None else ""
    while True:
        raw = input(f"  {label}{suffix}: ").strip()
        if not raw and default is not None:
            return default
        try:
            return int(raw)
        except ValueError:
            print("  [!] Введіть коректне ціле число.")


# ---------------------------------------------------------------------------
# CRUD: Клієнти (Clients)
# ---------------------------------------------------------------------------

def list_clients(db):
    rows = db.fetch_all("""
        SELECT c.client_id, c.last_name || ' ' || c.first_name AS full_name,
               c.phone, c.email, COUNT(v.vehicle_id) AS vehicles
        FROM clients c
        LEFT JOIN vehicles v ON v.client_id = c.client_id
        GROUP BY c.client_id
        ORDER BY c.client_id;
    """)
    print("\n=== Список клієнтів ===")
    print_table(
        ["ID", "ПІБ", "Телефон", "Email", "Авто"],
        [[r["client_id"], r["full_name"], r["phone"], r["email"], r["vehicles"]] for r in rows],
    )


def create_client(db):
    print("\n=== Додавання нового клієнта ===")
    first_name = prompt_non_empty("Ім'я")
    last_name = prompt_non_empty("Прізвище")
    phone = prompt_non_empty("Телефон (+380...)")
    email = input("  Email (необов'язково): ").strip() or None
    address = input("  Адреса (необов'язково): ").strip() or None

    try:
        row = db.execute_returning(
            """
            INSERT INTO clients (first_name, last_name, phone, email, address)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING client_id;
            """,
            (first_name, last_name, phone, email, address),
        )
        print(f"  [OK] Клієнта успішно додано з ID = {row['client_id']}")
    except psycopg2.Error as exc:
        print(f"  [Помилка БД] {exc.diag.message_primary or exc}")


def update_client(db):
    list_clients(db)
    client_id = prompt_int("\nID клієнта для оновлення")
    existing = db.fetch_one("SELECT * FROM clients WHERE client_id = %s;", (client_id,))
    if not existing:
        print(f"  [!] Клієнта з ID = {client_id} не знайдено.")
        return

    print("  (Залиште поле порожнім, щоб зберегти поточне значення)")
    first_name = input(f"  Ім'я [{existing['first_name']}]: ").strip() or existing["first_name"]
    last_name = input(f"  Прізвище [{existing['last_name']}]: ").strip() or existing["last_name"]
    phone = input(f"  Телефон [{existing['phone']}]: ").strip() or existing["phone"]
    email = input(f"  Email [{existing['email'] or ''}]: ").strip() or existing["email"]
    address = input(f"  Адреса [{existing['address'] or ''}]: ").strip() or existing["address"]

    try:
        db.execute(
            """
            UPDATE clients
            SET first_name = %s, last_name = %s, phone = %s, email = %s, address = %s
            WHERE client_id = %s;
            """,
            (first_name, last_name, phone, email, address, client_id),
        )
        print(f"  [OK] Дані клієнта #{client_id} оновлено.")
    except psycopg2.Error as exc:
        print(f"  [Помилка БД] {exc.diag.message_primary or exc}")


def delete_client(db):
    list_clients(db)
    client_id = prompt_int("\nID клієнта для видалення")
    confirm = input(f"  Ви впевнені, що хочете видалити клієнта #{client_id}? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("  Скасовано.")
        return
    try:
        count = db.execute("DELETE FROM clients WHERE client_id = %s;", (client_id,))
        if count:
            print(f"  [OK] Клієнта #{client_id} видалено.")
        else:
            print(f"  [!] Клієнта #{client_id} не знайдено.")
    except psycopg2.Error as exc:
        print(f"  [Помилка БД] Неможливо видалити: {exc.diag.message_primary or exc}")


# ---------------------------------------------------------------------------
# Замовлення та аналітика (Views & Stored Procedures)
# ---------------------------------------------------------------------------

def list_orders(db):
    rows = db.fetch_all("""
        SELECT order_id, client_name, vehicle_name, mechanic_name,
               status, total_amount, TO_CHAR(created_at, 'YYYY-MM-DD') AS created
        FROM v_order_details
        ORDER BY order_id DESC;
    """)
    print("\n=== Замовлення-наряди ===")
    print_table(
        ["ID", "Клієнт", "Автомобіль", "Механік", "Статус", "Сума (грн)", "Дата"],
        [
            [
                r["order_id"],
                r["client_name"],
                r["vehicle_name"],
                r["mechanic_name"],
                STATUS_LABELS.get(r["status"], r["status"]),
                f"{r['total_amount']:.2f}",
                r["created"],
            ]
            for r in rows
        ],
    )


def search_clients(db):
    term = prompt_non_empty("Пошук клієнта (прізвище, ім'я або телефон)")
    like = f"%{term}%"
    rows = db.fetch_all(
        """
        SELECT client_id, last_name || ' ' || first_name AS full_name, phone, email
        FROM clients
        WHERE first_name ILIKE %s OR last_name ILIKE %s OR phone ILIKE %s
        ORDER BY last_name;
        """,
        (like, like, like),
    )
    print(f"\n=== Результати пошуку: '{term}' ===")
    print_table(
        ["ID", "ПІБ", "Телефон", "Email"],
        [[r["client_id"], r["full_name"], r["phone"], r["email"]] for r in rows],
    )


def show_low_stock(db):
    rows = db.fetch_all("SELECT * FROM v_low_stock_parts;")
    print("\n=== Запчастини з критично низьким залишком ===")
    print_table(
        ["SKU", "Назва", "Залишок", "Мін.", "Дефіцит", "Постачальник", "Телефон"],
        [
            [r["sku"], r["part_name"], r["stock_quantity"], r["min_stock_level"],
             r["deficit"], r["supplier_name"], r["supplier_phone"]]
            for r in rows
        ],
    )


def show_monthly_revenue(db):
    rows = db.fetch_all("SELECT * FROM v_monthly_revenue;")
    print("\n=== Помісячна виручка (VIEW: v_monthly_revenue) ===")
    print_table(
        ["Місяць", "Виконано замовлень", "Виручка (грн)", "Середній чек (грн)"],
        [[r["month_label"], r["completed_orders"], f"{r['total_revenue']:.2f}", f"{r['avg_check']:.2f}"] for r in rows],
    )


def run_mechanic_stats(db):
    mechanic_id = prompt_int("ID механіка (1-10)")
    try:
        row = db.fetch_one("SELECT * FROM get_mechanic_statistics(%s);", (mechanic_id,))
        print("\n=== Статистика механіка (Збережена функція) ===")
        print_table(
            ["Механік", "Всього", "Завершено", "Активні", "Виручка (грн)", "Середній чек"],
            [[row["mechanic_name"], row["total_orders"], row["completed_count"],
              row["active_count"], f"{row['total_revenue']:.2f}", f"{row['avg_order_value']:.2f}"]],
        )
    except psycopg2.Error as exc:
        print(f"  [Помилка БД] {exc.diag.message_primary or exc}")


def complete_order_cli(db):
    list_orders(db)
    order_id = prompt_int("\nID замовлення для завершення")
    method = input("  Спосіб оплати (cash / card / bank_transfer) [card]: ").strip() or "card"
    try:
        res = db.fetch_one("SELECT * FROM complete_work_order(%s, %s);", (order_id, method))
        print(f"  [OK] Замовлення #{res['order_id']} завершено. Оплата #{res['payment_id']} на суму {res['total_amount']:.2f} грн ({res['payment_method']}).")
    except psycopg2.Error as exc:
        print(f"  [Помилка БД] {exc.diag.message_primary or exc}")


def print_menu():
    print("\n" + "=" * 54)
    print("  AutoCare Pro — Консольна система керування БД")
    print("=" * 54)
    print("  1. Переглянути всіх клієнтів (Read)")
    print("  2. Додати нового клієнта (Create)")
    print("  3. Оновити дані клієнта (Update)")
    print("  4. Видалити клієнта (Delete)")
    print("  5. Пошук клієнтів")
    print("  6. Переглянути замовлення-наряди (VIEW)")
    print("  7. Завершити замовлення (Процедура)")
    print("  8. Запчастини з низьким залишком (VIEW)")
    print("  9. Помісячна виручка (VIEW)")
    print(" 10. Статистика механіка (Функція)")
    print("  0. Вихід")
    print("-" * 54)


def main():
    db = Database()
    try:
        db.connect()
        print("Успішно підключено до PostgreSQL (AutoCare Pro).")
    except psycopg2.Error as exc:
        print(f"[!] Не вдалося підключитися до PostgreSQL: {exc}")
        print("Перевірте, чи запущено контейнер: docker compose up -d")
        sys.exit(1)

    actions = {
        "1": list_clients,
        "2": create_client,
        "3": update_client,
        "4": delete_client,
        "5": search_clients,
        "6": list_orders,
        "7": complete_order_cli,
        "8": show_low_stock,
        "9": show_monthly_revenue,
        "10": run_mechanic_stats,
    }

    try:
        while True:
            print_menu()
            choice = input("Оберіть дію: ").strip()
            if choice == "0":
                print("До побачення!")
                break
            action = actions.get(choice)
            if action:
                action(db)
            else:
                print("  [!] Невірний вибір. Спробуйте ще раз.")
    except (KeyboardInterrupt, EOFError):
        print("\nРоботу завершено.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
