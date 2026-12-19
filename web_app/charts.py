"""Server-side statistical charts rendered as base64 PNGs with Matplotlib."""

import base64
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


BG_COLOR = "#0f172a"
PANEL_COLOR = "#111827"
TEXT_COLOR = "#e2e8f0"
MUTED_COLOR = "#94a3b8"
GRID_COLOR = "#1e293b"


def _fig_to_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight", facecolor=BG_COLOR)
    buf.seek(0)
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    plt.close(fig)
    return encoded


def _style_axes(ax, title, xlabel="", ylabel=""):
    ax.set_facecolor(PANEL_COLOR)
    ax.set_title(title, color=TEXT_COLOR, fontsize=12, fontweight="bold", pad=12)
    ax.set_xlabel(xlabel, color=MUTED_COLOR, fontsize=9.5)
    ax.set_ylabel(ylabel, color=MUTED_COLOR, fontsize=9.5)
    ax.tick_params(colors=MUTED_COLOR, labelsize=8.5)
    for spine in ax.spines.values():
        spine.set_color("#334155")
    ax.grid(axis="y", color=GRID_COLOR, linewidth=0.8, linestyle="--", alpha=0.8)


def create_monthly_revenue_chart(db):
    rows = db.fetch_all("SELECT month_label, total_revenue FROM v_monthly_revenue ORDER BY month_start;")
    if not rows:
        return None

    labels = [r["month_label"] for r in rows]
    values = [float(r["total_revenue"]) for r in rows]

    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    fig.patch.set_facecolor(BG_COLOR)
    bars = ax.bar(labels, values, color="#f59e0b", width=0.58, zorder=3)
    ax.plot(labels, values, color="#38bdf8", marker="o", linewidth=2, zorder=4)

    for bar in bars:
        h = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2, h + max(values) * 0.02,
            f"{h:,.0f}", ha="center", va="bottom", color=TEXT_COLOR, fontsize=8
        )

    _style_axes(ax, "Помісячна виручка (грн)", "Місяць", "Сума, грн")
    fig.tight_layout()
    return _fig_to_base64(fig)


def create_orders_by_status_chart(db):
    rows = db.fetch_all("""
        SELECT status, COUNT(*) AS cnt
        FROM work_orders
        GROUP BY status
        ORDER BY cnt DESC;
    """)
    if not rows:
        return None

    status_map = {
        "completed": ("Завершено", "#10b981"),
        "in_progress": ("В роботі", "#38bdf8"),
        "pending": ("Очікує", "#f59e0b"),
        "waiting_parts": ("Очікує запчастини", "#a78bfa"),
        "cancelled": ("Скасовано", "#f43f5e"),
    }
    labels = [status_map.get(r["status"], (r["status"], "#64748b"))[0] for r in rows]
    colors = [status_map.get(r["status"], (r["status"], "#64748b"))[1] for r in rows]
    counts = [int(r["cnt"]) for r in rows]

    fig, ax = plt.subplots(figsize=(5.5, 3.8))
    fig.patch.set_facecolor(BG_COLOR)
    ax.set_facecolor(BG_COLOR)
    wedges, texts, autotexts = ax.pie(
        counts,
        labels=labels,
        colors=colors,
        autopct="%1.0f%%",
        startangle=140,
        wedgeprops=dict(width=0.45, edgecolor=BG_COLOR, linewidth=2),
        textprops=dict(color=TEXT_COLOR, fontsize=8.5),
    )
    for t in autotexts:
        t.set_color("#0b1120")
        t.set_fontweight("bold")
    ax.set_title("Розподіл замовлень за статусом", color=TEXT_COLOR, fontsize=12, fontweight="bold", pad=10)
    fig.tight_layout()
    return _fig_to_base64(fig)


def create_mechanic_revenue_chart(db):
    rows = db.fetch_all("""
        SELECT mechanic_name, total_revenue
        FROM v_mechanic_workload
        WHERE total_revenue > 0
        ORDER BY total_revenue DESC
        LIMIT 8;
    """)
    if not rows:
        return None

    names = [r["mechanic_name"] for r in rows][::-1]
    revenues = [float(r["total_revenue"]) for r in rows][::-1]

    fig, ax = plt.subplots(figsize=(6.8, 3.8))
    fig.patch.set_facecolor(BG_COLOR)
    bars = ax.barh(names, revenues, color="#10b981", height=0.58, zorder=3)
    for bar in bars:
        w = bar.get_width()
        ax.text(
            w + max(revenues) * 0.015, bar.get_y() + bar.get_height() / 2,
            f"{w:,.0f} грн", va="center", color=TEXT_COLOR, fontsize=8
        )
    _style_axes(ax, "Виручка за механіками", "Сума, грн", "")
    ax.grid(axis="x", color=GRID_COLOR, linewidth=0.8, linestyle="--", alpha=0.8)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    return _fig_to_base64(fig)


def create_top_categories_chart(db):
    rows = db.fetch_all("""
        SELECT sc.name, COALESCE(SUM(os.quantity * os.price_at_order), 0) AS revenue
        FROM service_categories sc
        LEFT JOIN services s ON s.category_id = sc.category_id
        LEFT JOIN order_services os ON os.service_id = s.service_id
        GROUP BY sc.category_id, sc.name
        HAVING COALESCE(SUM(os.quantity * os.price_at_order), 0) > 0
        ORDER BY revenue DESC
        LIMIT 8;
    """)
    if not rows:
        return None

    labels = [r["name"] for r in rows]
    values = [float(r["revenue"]) for r in rows]

    fig, ax = plt.subplots(figsize=(6.8, 3.8))
    fig.patch.set_facecolor(BG_COLOR)
    ax.bar(labels, values, color="#8b5cf6", width=0.58, zorder=3)
    _style_axes(ax, "Дохід за категоріями послуг", "Категорія", "Сума, грн")
    ax.tick_params(axis="x", rotation=25)
    fig.tight_layout()
    return _fig_to_base64(fig)
