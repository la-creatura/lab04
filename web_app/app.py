"""AutoCare Pro — Flask web application (Levels 2 & 3)."""

import os
import re
from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, send_file
)
import psycopg2

from database import Database
from auth import (
    ROLES_LABEL, hash_password, verify_password,
    current_user, login_required, roles_required
)
from api import create_api_blueprint
from charts import (
    create_monthly_revenue_chart,
    create_orders_by_status_chart,
    create_mechanic_revenue_chart,
    create_top_categories_chart,
)
from reports import (
    generate_orders_csv,
    generate_orders_excel,
    generate_orders_pdf,
)
from backup import create_backup, list_backups


app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "autocare-dev-secret-change-in-production")

db = Database()
fallback_api_key = os.environ.get("AUTOCARE_API_KEY", "autocare-dev-api-key-2026")
app.register_blueprint(create_api_blueprint(db, fallback_api_key))

STATUS_META = {
    "pending": ("Очікує", "badge-amber"),
    "in_progress": ("В роботі", "badge-blue"),
    "waiting_parts": ("Очікує запчастини", "badge-purple"),
    "completed": ("Завершено", "badge-green"),
    "cancelled": ("Скасовано", "badge-red"),
}

PHONE_RE = re.compile(r"^\+?[0-9\-\(\) ]{7,20}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@app.context_processor
def inject_globals():
    return {
        "user": current_user(),
        "roles_label": ROLES_LABEL,
        "status_meta": STATUS_META,
    }


def _audit(action, entity_type, entity_id=None, details=None):
    u = current_user()
    db.log_operation(
        u["user_id"] if u else None,
        u["username"] if u else "anonymous",
        action,
        entity_type,
        entity_id,
        details,
        request.remote_addr,
    )


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            flash("Введіть логін та пароль.", "danger")
            return render_template("login.html")

        user = db.fetch_one("SELECT * FROM users WHERE username = %s AND is_active = TRUE;", (username,))
        if user and verify_password(user["password_hash"], password):
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            db.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE user_id = %s;", (user["user_id"],))
            _audit("LOGIN", "users", user["user_id"], f"Успішний вхід ({user['role']})")
            flash(f"Вітаємо, {user['full_name']}!", "success")
            next_url = request.args.get("next")
            return redirect(next_url if next_url and next_url.startswith("/") else url_for("dashboard"))
        flash("Невірний логін або пароль.", "danger")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        errors = []
        if len(username) < 3:
            errors.append("Логін має містити щонайменше 3 символи.")
        if len(full_name) < 2:
            errors.append("Вкажіть повне ім'я.")
        if not EMAIL_RE.match(email):
            errors.append("Некоректний формат email.")
        if len(password) < 6:
            errors.append("Пароль має містити щонайменше 6 символів.")
        if password != confirm:
            errors.append("Паролі не співпадають.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("register.html")

        try:
            row = db.execute_returning(
                """
                INSERT INTO users (username, email, full_name, password_hash, role)
                VALUES (%s, %s, %s, %s, 'viewer')
                RETURNING user_id;
                """,
                (username, email, full_name, hash_password(password)),
            )
            _audit("REGISTER", "users", row["user_id"], f"Новий користувач: {username}")
            flash("Реєстрація успішна! Тепер ви можете увійти.", "success")
            return redirect(url_for("login"))
        except psycopg2.Error as exc:
            flash(exc.diag.message_primary or "Користувач з таким логіном або email вже існує.", "danger")
    return render_template("register.html")


@app.route("/logout")
def logout():
    if "user_id" in session:
        _audit("LOGOUT", "users", session.get("user_id"), "Вихід із системи")
    session.clear()
    flash("Ви вийшли з системи.", "info")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@app.route("/")
@login_required
def dashboard():
    stats = db.fetch_one("""
        SELECT
            (SELECT COUNT(*) FROM clients) AS clients_count,
            (SELECT COUNT(*) FROM vehicles) AS vehicles_count,
            (SELECT COUNT(*) FROM work_orders WHERE status IN ('pending','in_progress','waiting_parts')) AS active_orders,
            (SELECT COUNT(*) FROM work_orders WHERE status = 'completed') AS completed_orders,
            (SELECT COALESCE(SUM(total_amount), 0) FROM work_orders WHERE status = 'completed') AS total_revenue,
            (SELECT COUNT(*) FROM v_low_stock_parts) AS low_stock_count;
    """)
    recent_orders = db.fetch_all("""
        SELECT * FROM v_order_details ORDER BY created_at DESC LIMIT 6;
    """)
    low_stock = db.fetch_all("SELECT * FROM v_low_stock_parts LIMIT 5;")
    revenue_chart = create_monthly_revenue_chart(db)
    status_chart = create_orders_by_status_chart(db)
    return render_template(
        "index.html",
        stats=stats,
        recent_orders=recent_orders,
        low_stock=low_stock,
        revenue_chart=revenue_chart,
        status_chart=status_chart,
    )


# ---------------------------------------------------------------------------
# Work Orders (CRUD + search/filter/sort + stored procedures)
# ---------------------------------------------------------------------------

@app.route("/orders")
@login_required
def orders_list():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    sort = request.args.get("sort", "newest").strip()

    sort_sql = {
        "newest": "created_at DESC",
        "oldest": "created_at ASC",
        "amount_desc": "total_amount DESC",
        "amount_asc": "total_amount ASC",
    }.get(sort, "created_at DESC")

    sql = "SELECT * FROM v_order_details WHERE 1=1"
    params = []
    if status in STATUS_META:
        sql += " AND status = %s"
        params.append(status)
    if q:
        like = f"%{q}%"
        sql += " AND (client_name ILIKE %s OR vehicle_name ILIKE %s OR license_plate ILIKE %s OR problem_description ILIKE %s)"
        params.extend([like, like, like, like])
    sql += f" ORDER BY {sort_sql};"

    orders = db.fetch_all(sql, params)
    return render_template("orders.html", orders=orders, q=q, status=status, sort=sort)


@app.route("/orders/new", methods=["GET", "POST"])
@roles_required("admin", "manager")
def order_new():
    vehicles = db.fetch_all("""
        SELECT v.vehicle_id, v.make, v.model, v.year, v.license_plate,
               c.first_name || ' ' || c.last_name AS client_name
        FROM vehicles v
        JOIN clients c ON c.client_id = v.client_id
        ORDER BY c.last_name, v.make;
    """)
    mechanics = db.fetch_all("SELECT * FROM mechanics WHERE is_active = TRUE ORDER BY last_name;")

    if request.method == "POST":
        vehicle_id = request.form.get("vehicle_id", type=int)
        mechanic_id = request.form.get("mechanic_id", type=int) or None
        status = request.form.get("status", "pending").strip()
        problem_description = request.form.get("problem_description", "").strip()
        notes = request.form.get("notes", "").strip() or None

        if not vehicle_id:
            flash("Оберіть автомобіль.", "danger")
        elif len(problem_description) < 5:
            flash("Опис проблеми має містити щонайменше 5 символів.", "danger")
        elif status not in STATUS_META:
            flash("Некоректний статус замовлення.", "danger")
        else:
            try:
                row = db.execute_returning(
                    """
                    INSERT INTO work_orders (vehicle_id, mechanic_id, status, problem_description, notes)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING order_id;
                    """,
                    (vehicle_id, mechanic_id, status, problem_description, notes),
                )
                _audit("CREATE", "work_orders", row["order_id"], f"Створено замовлення для авто #{vehicle_id}")
                flash(f"Замовлення #{row['order_id']} створено!", "success")
                return redirect(url_for("order_detail", order_id=row["order_id"]))
            except psycopg2.Error as exc:
                flash(exc.diag.message_primary or str(exc), "danger")

    return render_template("order_form.html", vehicles=vehicles, mechanics=mechanics, order=None)


@app.route("/orders/<int:order_id>")
@login_required
def order_detail(order_id):
    order = db.fetch_one("SELECT * FROM v_order_details WHERE order_id = %s;", (order_id,))
    if not order:
        return render_template("error.html", code=404, message="Замовлення не знайдено"), 404

    services = db.fetch_all("""
        SELECT os.service_id, s.name, sc.name AS category_name, os.quantity, os.price_at_order,
               (os.quantity * os.price_at_order) AS line_total
        FROM order_services os
        JOIN services s ON s.service_id = os.service_id
        JOIN service_categories sc ON sc.category_id = s.category_id
        WHERE os.order_id = %s
        ORDER BY s.name;
    """, (order_id,))
    parts = db.fetch_all("""
        SELECT op.part_id, p.sku, p.name, p.brand, op.quantity, op.unit_price_at_order,
               (op.quantity * op.unit_price_at_order) AS line_total
        FROM order_parts op
        JOIN parts p ON p.part_id = op.part_id
        WHERE op.order_id = %s
        ORDER BY p.name;
    """, (order_id,))
    payments = db.fetch_all("SELECT * FROM payments WHERE order_id = %s ORDER BY paid_at DESC;", (order_id,))
    history = db.fetch_all("SELECT * FROM order_status_audit WHERE order_id = %s ORDER BY changed_at DESC;", (order_id,))
    all_services = db.fetch_all("SELECT service_id, name, base_price FROM services ORDER BY name;")
    all_parts = db.fetch_all("SELECT part_id, sku, name, unit_price, stock_quantity FROM parts WHERE stock_quantity > 0 ORDER BY name;")
    mechanics = db.fetch_all("SELECT mechanic_id, first_name || ' ' || last_name AS full_name FROM mechanics WHERE is_active = TRUE ORDER BY last_name;")

    return render_template(
        "order_detail.html",
        order=order,
        services=services,
        parts=parts,
        payments=payments,
        history=history,
        all_services=all_services,
        all_parts=all_parts,
        mechanics=mechanics,
    )


@app.route("/orders/<int:order_id>/status", methods=["POST"])
@roles_required("admin", "manager", "mechanic")
def order_update_status(order_id):
    new_status = request.form.get("status", "").strip()
    mechanic_id = request.form.get("mechanic_id", type=int) or None
    if new_status not in STATUS_META:
        flash("Некоректний статус.", "danger")
        return redirect(url_for("order_detail", order_id=order_id))
    try:
        db.execute(
            "UPDATE work_orders SET status = %s, mechanic_id = COALESCE(%s, mechanic_id) WHERE order_id = %s;",
            (new_status, mechanic_id, order_id),
        )
        _audit("UPDATE_STATUS", "work_orders", order_id, f"Новий статус: {new_status}")
        flash("Статус замовлення оновлено.", "success")
    except psycopg2.Error as exc:
        flash(exc.diag.message_primary or str(exc), "danger")
    return redirect(url_for("order_detail", order_id=order_id))


@app.route("/orders/<int:order_id>/add-service", methods=["POST"])
@roles_required("admin", "manager", "mechanic")
def order_add_service(order_id):
    service_id = request.form.get("service_id", type=int)
    quantity = request.form.get("quantity", type=int) or 1
    if not service_id or quantity <= 0:
        flash("Оберіть послугу та вкажіть коректну кількість.", "danger")
        return redirect(url_for("order_detail", order_id=order_id))
    try:
        svc = db.fetch_one("SELECT base_price, name FROM services WHERE service_id = %s;", (service_id,))
        if not svc:
            flash("Послугу не знайдено.", "danger")
            return redirect(url_for("order_detail", order_id=order_id))
        db.execute(
            """
            INSERT INTO order_services (order_id, service_id, quantity, price_at_order)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (order_id, service_id)
            DO UPDATE SET quantity = order_services.quantity + EXCLUDED.quantity;
            """,
            (order_id, service_id, quantity, svc["base_price"]),
        )
        _audit("ADD_SERVICE", "work_orders", order_id, f"Послуга: {svc['name']} x{quantity}")
        flash("Послугу додано (сума перерахована тригером).", "success")
    except psycopg2.Error as exc:
        flash(exc.diag.message_primary or str(exc), "danger")
    return redirect(url_for("order_detail", order_id=order_id))


@app.route("/orders/<int:order_id>/add-part", methods=["POST"])
@roles_required("admin", "manager", "mechanic")
def order_add_part(order_id):
    part_id = request.form.get("part_id", type=int)
    quantity = request.form.get("quantity", type=int) or 1
    if not part_id or quantity <= 0:
        flash("Оберіть запчастину та кількість.", "danger")
        return redirect(url_for("order_detail", order_id=order_id))
    try:
        res = db.fetch_one("SELECT add_part_to_order(%s, %s, %s) AS new_total;", (order_id, part_id, quantity))
        _audit("ADD_PART", "work_orders", order_id, f"Запчастина #{part_id} x{quantity}")
        flash(f"Запчастину додано через процедуру! Нова сума: {res['new_total']:.2f} грн", "success")
    except psycopg2.Error as exc:
        flash(exc.diag.message_primary or str(exc), "danger")
    return redirect(url_for("order_detail", order_id=order_id))


@app.route("/orders/<int:order_id>/complete", methods=["POST"])
@roles_required("admin", "manager")
def order_complete(order_id):
    payment_method = request.form.get("payment_method", "card").strip()
    try:
        res = db.fetch_one("SELECT * FROM complete_work_order(%s, %s);", (order_id, payment_method))
        _audit("COMPLETE", "work_orders", order_id, f"Оплата #{res['payment_id']} ({payment_method}): {res['total_amount']:.2f} грн")
        flash(f"Замовлення завершено! Оплата #{res['payment_id']} на {res['total_amount']:.2f} грн.", "success")
    except psycopg2.Error as exc:
        flash(exc.diag.message_primary or str(exc), "danger")
    return redirect(url_for("order_detail", order_id=order_id))


@app.route("/orders/<int:order_id>/delete", methods=["POST"])
@roles_required("admin")
def order_delete(order_id):
    try:
        db.execute("DELETE FROM work_orders WHERE order_id = %s;", (order_id,))
        _audit("DELETE", "work_orders", order_id, f"Видалено замовлення #{order_id}")
        flash(f"Замовлення #{order_id} видалено.", "info")
    except psycopg2.Error as exc:
        flash(exc.diag.message_primary or str(exc), "danger")
    return redirect(url_for("orders_list"))


# ---------------------------------------------------------------------------
# Clients (CRUD)
# ---------------------------------------------------------------------------

@app.route("/clients")
@login_required
def clients_list():
    q = request.args.get("q", "").strip()
    if q:
        like = f"%{q}%"
        clients = db.fetch_all("""
            SELECT c.*, COUNT(v.vehicle_id) AS vehicles_count
            FROM clients c
            LEFT JOIN vehicles v ON v.client_id = c.client_id
            WHERE c.first_name ILIKE %s OR c.last_name ILIKE %s OR c.phone ILIKE %s OR COALESCE(c.email, '') ILIKE %s
            GROUP BY c.client_id
            ORDER BY c.last_name, c.first_name;
        """, (like, like, like, like))
    else:
        clients = db.fetch_all("""
            SELECT c.*, COUNT(v.vehicle_id) AS vehicles_count
            FROM clients c
            LEFT JOIN vehicles v ON v.client_id = c.client_id
            GROUP BY c.client_id
            ORDER BY c.client_id DESC;
        """)
    return render_template("clients.html", clients=clients, q=q)


@app.route("/clients/new", methods=["GET", "POST"])
@roles_required("admin", "manager")
def client_new():
    if request.method == "POST":
        return _save_client()
    return render_template("client_form.html", client=None)


@app.route("/clients/<int:client_id>/edit", methods=["GET", "POST"])
@roles_required("admin", "manager")
def client_edit(client_id):
    client = db.fetch_one("SELECT * FROM clients WHERE client_id = %s;", (client_id,))
    if not client:
        return render_template("error.html", code=404, message="Клієнта не знайдено"), 404
    if request.method == "POST":
        return _save_client(client_id)
    return render_template("client_form.html", client=client)


def _save_client(client_id=None):
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip() or None
    address = request.form.get("address", "").strip() or None

    errors = []
    if len(first_name) < 2 or len(last_name) < 2:
        errors.append("Ім'я та прізвище мають містити щонайменше 2 символи.")
    if not PHONE_RE.match(phone):
        errors.append("Вкажіть коректний номер телефону.")
    if email and not EMAIL_RE.match(email):
        errors.append("Некоректний формат email.")

    if errors:
        for e in errors:
            flash(e, "danger")
        return render_template("client_form.html", client=request.form if not client_id else {"client_id": client_id, **request.form})

    try:
        if client_id:
            db.execute(
                """
                UPDATE clients SET first_name=%s, last_name=%s, phone=%s, email=%s, address=%s
                WHERE client_id=%s;
                """,
                (first_name, last_name, phone, email, address, client_id),
            )
            _audit("UPDATE", "clients", client_id, f"Оновлено клієнта {last_name} {first_name}")
            flash("Дані клієнта оновлено.", "success")
        else:
            row = db.execute_returning(
                """
                INSERT INTO clients (first_name, last_name, phone, email, address)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING client_id;
                """,
                (first_name, last_name, phone, email, address),
            )
            _audit("CREATE", "clients", row["client_id"], f"Додано клієнта {last_name} {first_name}")
            flash("Клієнта успішно додано!", "success")
        return redirect(url_for("clients_list"))
    except psycopg2.Error as exc:
        flash(exc.diag.message_primary or str(exc), "danger")
        return render_template("client_form.html", client=None if not client_id else {"client_id": client_id, **request.form})


@app.route("/clients/<int:client_id>/delete", methods=["POST"])
@roles_required("admin")
def client_delete(client_id):
    try:
        db.execute("DELETE FROM clients WHERE client_id = %s;", (client_id,))
        _audit("DELETE", "clients", client_id, f"Видалено клієнта #{client_id}")
        flash("Клієнта видалено.", "info")
    except psycopg2.Error as exc:
        flash(exc.diag.message_primary or str(exc), "danger")
    return redirect(url_for("clients_list"))


# ---------------------------------------------------------------------------
# Vehicles (CRUD)
# ---------------------------------------------------------------------------

@app.route("/vehicles")
@login_required
def vehicles_list():
    q = request.args.get("q", "").strip()
    if q:
        like = f"%{q}%"
        vehicles = db.fetch_all("""
            SELECT v.*, c.first_name || ' ' || c.last_name AS client_name
            FROM vehicles v JOIN clients c ON c.client_id = v.client_id
            WHERE v.make ILIKE %s OR v.model ILIKE %s OR v.license_plate ILIKE %s OR v.vin ILIKE %s
            ORDER BY v.vehicle_id DESC;
        """, (like, like, like, like))
    else:
        vehicles = db.fetch_all("""
            SELECT v.*, c.first_name || ' ' || c.last_name AS client_name
            FROM vehicles v JOIN clients c ON c.client_id = v.client_id
            ORDER BY v.vehicle_id DESC;
        """)
    return render_template("vehicles.html", vehicles=vehicles, q=q)


@app.route("/vehicles/new", methods=["GET", "POST"])
@roles_required("admin", "manager")
def vehicle_new():
    clients = db.fetch_all("SELECT client_id, first_name || ' ' || last_name AS full_name FROM clients ORDER BY last_name;")
    if request.method == "POST":
        client_id = request.form.get("client_id", type=int)
        make = request.form.get("make", "").strip()
        model = request.form.get("model", "").strip()
        year = request.form.get("year", type=int)
        vin = request.form.get("vin", "").strip().upper()
        license_plate = request.form.get("license_plate", "").strip().upper()
        color = request.form.get("color", "").strip() or None
        mileage = request.form.get("mileage", type=int) or 0

        if not client_id or not make or not model or not year or len(vin) != 17 or len(license_plate) < 4:
            flash("Перевірте коректність усіх полів (VIN рівно 17 символів, держномер ≥ 4).", "danger")
        else:
            try:
                row = db.execute_returning(
                    """
                    INSERT INTO vehicles (client_id, make, model, year, vin, license_plate, color, mileage)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING vehicle_id;
                    """,
                    (client_id, make, model, year, vin, license_plate, color, mileage),
                )
                _audit("CREATE", "vehicles", row["vehicle_id"], f"Авто {make} {model} ({license_plate})")
                flash("Автомобіль додано!", "success")
                return redirect(url_for("vehicles_list"))
            except psycopg2.Error as exc:
                flash(exc.diag.message_primary or str(exc), "danger")
    return render_template("vehicle_form.html", clients=clients, vehicle=None)


# ---------------------------------------------------------------------------
# Services & Parts (Warehouse)
# ---------------------------------------------------------------------------

@app.route("/services")
@login_required
def services_list():
    services = db.fetch_all("""
        SELECT s.*, sc.name AS category_name
        FROM services s JOIN service_categories sc ON sc.category_id = s.category_id
        ORDER BY sc.name, s.name;
    """)
    return render_template("services.html", services=services)


@app.route("/parts")
@login_required
def parts_list():
    low_only = request.args.get("low") == "1"
    if low_only:
        parts = db.fetch_all("""
            SELECT p.*, s.name AS supplier_name
            FROM parts p JOIN suppliers s ON s.supplier_id = p.supplier_id
            WHERE p.stock_quantity <= p.min_stock_level
            ORDER BY p.stock_quantity ASC;
        """)
    else:
        parts = db.fetch_all("""
            SELECT p.*, s.name AS supplier_name
            FROM parts p JOIN suppliers s ON s.supplier_id = p.supplier_id
            ORDER BY p.part_id;
        """)
    return render_template("parts.html", parts=parts, low_only=low_only)


@app.route("/parts/<int:part_id>/restock", methods=["POST"])
@roles_required("admin", "manager")
def part_restock(part_id):
    amount = request.form.get("amount", type=int) or 0
    if amount <= 0:
        flash("Кількість поповнення має бути додатною.", "danger")
        return redirect(url_for("parts_list"))
    try:
        db.execute("UPDATE parts SET stock_quantity = stock_quantity + %s WHERE part_id = %s;", (amount, part_id))
        _audit("RESTOCK", "parts", part_id, f"Поповнено склад на +{amount} шт.")
        flash(f"Склад поповнено на {amount} шт.", "success")
    except psycopg2.Error as exc:
        flash(exc.diag.message_primary or str(exc), "danger")
    return redirect(url_for("parts_list"))


# ---------------------------------------------------------------------------
# Analytics, Reports, Audit Logs & Backups (Level 3)
# ---------------------------------------------------------------------------

@app.route("/analytics")
@login_required
def analytics():
    mechanics = db.fetch_all("SELECT * FROM v_mechanic_workload ORDER BY total_revenue DESC;")
    top_clients = db.fetch_all("""
        SELECT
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
        ORDER BY total_paid DESC
        LIMIT 8;
    """)
    return render_template(
        "analytics.html",
        mechanics=mechanics,
        top_clients=top_clients,
        revenue_chart=create_monthly_revenue_chart(db),
        status_chart=create_orders_by_status_chart(db),
        mechanic_chart=create_mechanic_revenue_chart(db),
        category_chart=create_top_categories_chart(db),
    )


@app.route("/reports/<fmt>")
@login_required
def export_report(fmt):
    if fmt == "excel":
        stream, filename, mimetype = generate_orders_excel(db)
    elif fmt == "pdf":
        stream, filename, mimetype = generate_orders_pdf(db)
    else:
        stream, filename, mimetype = generate_orders_csv(db)
    _audit("EXPORT", "reports", None, f"Експорт звіту: {filename}")
    return send_file(stream, as_attachment=True, download_name=filename, mimetype=mimetype)


@app.route("/audit")
@roles_required("admin", "manager")
def audit_logs():
    logs = db.fetch_all("SELECT * FROM operation_logs ORDER BY created_at DESC LIMIT 100;")
    backups = list_backups()
    return render_template("audit_logs.html", logs=logs, backups=backups)


@app.route("/backup/create", methods=["POST"])
@roles_required("admin")
def trigger_backup():
    ok, msg, filename = create_backup()
    if ok:
        _audit("BACKUP", "system", None, f"Створено резервну копію: {filename}")
        flash(msg, "success")
    else:
        flash(f"Не вдалося створити бекап: {msg}", "danger")
    return redirect(url_for("audit_logs"))


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def not_found(err):
    return render_template("error.html", code=404, message="Сторінку не знайдено"), 404


@app.errorhandler(500)
def server_error(err):
    return render_template("error.html", code=500, message="Внутрішня помилка сервера"), 500


if __name__ == "__main__":
    port = int(os.environ.get("FLASK_PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
