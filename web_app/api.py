"""RESTful JSON API Blueprint for AutoCare Pro integrations (Level 3)."""

from decimal import Decimal
from flask import Blueprint, jsonify, request
import psycopg2
from auth import api_auth_required


def _serialize(row):
    if row is None:
        return None
    out = {}
    for k, v in dict(row).items():
        if isinstance(v, Decimal):
            out[k] = float(v)
        elif hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


def create_api_blueprint(db, fallback_api_key=""):
    api = Blueprint("api", __name__, url_prefix="/api")
    protected = api_auth_required(db, fallback_api_key)

    @api.route("/health", methods=["GET"])
    def health():
        try:
            row = db.fetch_one("SELECT NOW() AS server_time, current_database() AS database;")
            return jsonify({"status": "ok", "db": _serialize(row)})
        except Exception as exc:
            return jsonify({"status": "error", "message": str(exc)}), 503

    @api.route("/stats", methods=["GET"])
    @protected
    def stats():
        summary = db.fetch_one("""
            SELECT
                (SELECT COUNT(*) FROM clients) AS clients,
                (SELECT COUNT(*) FROM vehicles) AS vehicles,
                (SELECT COUNT(*) FROM work_orders) AS total_orders,
                (SELECT COUNT(*) FROM work_orders WHERE status IN ('pending','in_progress','waiting_parts')) AS active_orders,
                (SELECT COALESCE(SUM(total_amount), 0) FROM work_orders WHERE status = 'completed') AS total_revenue,
                (SELECT COUNT(*) FROM v_low_stock_parts) AS low_stock_count;
        """)
        return jsonify({"success": True, "data": _serialize(summary)})

    @api.route("/orders", methods=["GET"])
    @protected
    def list_orders():
        status = request.args.get("status", "").strip()
        q = request.args.get("q", "").strip()
        sql = "SELECT * FROM v_order_details WHERE 1=1"
        params = []
        if status:
            sql += " AND status = %s"
            params.append(status)
        if q:
            like = f"%{q}%"
            sql += " AND (client_name ILIKE %s OR vehicle_name ILIKE %s OR license_plate ILIKE %s)"
            params.extend([like, like, like])
        sql += " ORDER BY order_id DESC;"
        rows = db.fetch_all(sql, params)
        return jsonify({"success": True, "count": len(rows), "data": [_serialize(r) for r in rows]})

    @api.route("/orders/<int:order_id>", methods=["GET"])
    @protected
    def order_detail(order_id):
        order = db.fetch_one("SELECT * FROM v_order_details WHERE order_id = %s;", (order_id,))
        if not order:
            return jsonify({"success": False, "error": "Order not found"}), 404
        services = db.fetch_all("""
            SELECT s.service_id, s.name, os.quantity, os.price_at_order
            FROM order_services os
            JOIN services s ON s.service_id = os.service_id
            WHERE os.order_id = %s;
        """, (order_id,))
        parts = db.fetch_all("""
            SELECT p.part_id, p.sku, p.name, op.quantity, op.unit_price_at_order
            FROM order_parts op
            JOIN parts p ON p.part_id = op.part_id
            WHERE op.order_id = %s;
        """, (order_id,))
        return jsonify({
            "success": True,
            "data": {
                **_serialize(order),
                "services": [_serialize(s) for s in services],
                "parts": [_serialize(p) for p in parts],
            },
        })

    @api.route("/clients", methods=["GET"])
    @protected
    def list_clients():
        rows = db.fetch_all("SELECT * FROM clients ORDER BY client_id DESC;")
        return jsonify({"success": True, "count": len(rows), "data": [_serialize(r) for r in rows]})

    @api.route("/clients", methods=["POST"])
    @protected
    def create_client():
        data = request.get_json(silent=True) or {}
        required = ("first_name", "last_name", "phone")
        missing = [f for f in required if not str(data.get(f, "")).strip()]
        if missing:
            return jsonify({"success": False, "error": f"Missing fields: {', '.join(missing)}"}), 400
        try:
            row = db.execute_returning(
                """
                INSERT INTO clients (first_name, last_name, phone, email, address)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING *;
                """,
                (
                    data["first_name"].strip(),
                    data["last_name"].strip(),
                    data["phone"].strip(),
                    (data.get("email") or "").strip() or None,
                    (data.get("address") or "").strip() or None,
                ),
            )
            return jsonify({"success": True, "data": _serialize(row)}), 201
        except psycopg2.Error as exc:
            return jsonify({"success": False, "error": exc.diag.message_primary or str(exc)}), 400

    @api.route("/parts/low-stock", methods=["GET"])
    @protected
    def low_stock():
        rows = db.fetch_all("SELECT * FROM v_low_stock_parts;")
        return jsonify({"success": True, "count": len(rows), "data": [_serialize(r) for r in rows]})

    return api
