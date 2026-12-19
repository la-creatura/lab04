"""Authentication, password hashing, and role-based access control (RBAC)."""

from functools import wraps
from flask import session, redirect, url_for, flash, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash


ROLES_LABEL = {
    "admin": "Адміністратор",
    "manager": "Менеджер",
    "mechanic": "Механік",
    "viewer": "Гість",
}


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="pbkdf2:sha256")


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def current_user():
    """Return active user dict from Flask session or None."""
    if "user_id" not in session:
        return None
    return {
        "user_id": session.get("user_id"),
        "username": session.get("username"),
        "full_name": session.get("full_name"),
        "role": session.get("role", "viewer"),
    }


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Будь ласка, увійдіть у систему для доступу до цієї сторінки.", "warning")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)
    return wrapped


def roles_required(*allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Потрібна авторизація.", "warning")
                return redirect(url_for("login", next=request.path))
            role = session.get("role", "viewer")
            if role not in allowed_roles:
                flash("У вас недостатньо прав для виконання цієї операції.", "danger")
                return redirect(url_for("dashboard"))
            return view_func(*args, **kwargs)
        return wrapped
    return decorator


def api_auth_required(db, fallback_key: str):
    """Decorator factory validating X-API-Key header against DB or env fallback."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            # Allow authenticated browser session for convenience
            if "user_id" in session:
                return view_func(*args, **kwargs)

            key = request.headers.get("X-API-Key", "").strip()
            if not key:
                return jsonify({"success": False, "error": "Missing X-API-Key header"}), 401

            if fallback_key and key == fallback_key:
                return view_func(*args, **kwargs)

            try:
                row = db.fetch_one(
                    "SELECT key_id FROM api_keys WHERE api_key = %s AND is_active = TRUE;",
                    (key,),
                )
                if row:
                    return view_func(*args, **kwargs)
            except Exception:
                pass

            return jsonify({"success": False, "error": "Invalid API key"}), 403
        return wrapped
    return decorator
