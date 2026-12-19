"""Generate a clean, publication-ready conceptual ER diagram for AutoCare Pro.

Outputs: docs/conceptual_model.png
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch


def draw_entity(ax, x, y, w, h, title, fields, header_color, body_color="#111827", border_color="#334155"):
    """Draw a rounded entity box with header and field list."""
    # Main body
    body = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.14",
        linewidth=1.5,
        edgecolor=border_color,
        facecolor=body_color,
        zorder=3,
    )
    ax.add_patch(body)

    # Header band
    header_h = 0.56
    header = FancyBboxPatch(
        (x, y + h - header_h), w, header_h,
        boxstyle="round,pad=0.02,rounding_size=0.14",
        linewidth=0,
        facecolor=header_color,
        zorder=4,
    )
    ax.add_patch(header)

    # Square off bottom corners of header
    ax.add_patch(plt.Rectangle(
        (x - 0.02, y + h - header_h - 0.02), w + 0.04, 0.22,
        linewidth=0, facecolor=header_color, zorder=4
    ))

    # Title
    ax.text(
        x + w / 2, y + h - header_h / 2 + 0.02, title,
        color="#ffffff", fontsize=9.5, fontweight="bold",
        ha="center", va="center", zorder=5, family="DejaVu Sans"
    )

    # Fields
    start_y = y + h - header_h - 0.28
    step = (h - header_h - 0.36) / max(len(fields), 1)
    for idx, (tag, name) in enumerate(fields):
        fy = start_y - idx * step
        if tag:
            tag_color = "#f59e0b" if tag == "PK" else "#38bdf8" if tag == "FK" else "#a78bfa"
            ax.text(
                x + 0.14, fy, tag,
                color=tag_color, fontsize=6.8, fontweight="bold",
                ha="left", va="center", zorder=5, family="DejaVu Sans Mono"
            )
            ax.text(
                x + 0.72, fy, name,
                color="#e5e7eb", fontsize=7.6,
                ha="left", va="center", zorder=5, family="DejaVu Sans"
            )
        else:
            ax.text(
                x + 0.72, fy, name,
                color="#cbd5e1", fontsize=7.6,
                ha="left", va="center", zorder=5, family="DejaVu Sans"
            )


def draw_relation(ax, p1, p2, label="", color="#64748b", rad=0.0, label_offset=(0, 0)):
    """Draw a relationship connector with cardinality label."""
    arrow = FancyArrowPatch(
        p1, p2,
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle="-|>,head_length=5,head_width=3",
        linewidth=1.4,
        color=color,
        zorder=2,
    )
    ax.add_patch(arrow)
    if label:
        mx = (p1[0] + p2[0]) / 2 + label_offset[0]
        my = (p1[1] + p2[1]) / 2 + label_offset[1]
        ax.text(
            mx, my, label,
            color="#f8fafc", fontsize=7.2, fontweight="bold",
            ha="center", va="center", zorder=6,
            bbox=dict(boxstyle="round,pad=0.18", facecolor="#1e293b", edgecolor=color, linewidth=0.9),
        )


def main():
    out_path = Path(__file__).resolve().parent.parent / "docs" / "conceptual_model.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(18, 11.5))
    fig.patch.set_facecolor("#0b1120")
    ax.set_facecolor("#0b1120")
    ax.set_xlim(0, 22)
    ax.set_ylim(0, 13.8)
    ax.axis("off")

    # Title banner
    ax.text(
        11, 13.15,
        "AutoCare Pro — Концептуальна ER-діаграма (3НФ)",
        color="#f8fafc", fontsize=19, fontweight="bold", ha="center", va="center"
    )
    ax.text(
        11, 12.62,
        "Система обліку автосервісу  •  PostgreSQL 17  •  11 предметних сутностей + аудит та користувачі",
        color="#94a3b8", fontsize=10.5, ha="center", va="center"
    )

    # Row 1: Clients -> Vehicles -> Work Orders <- Mechanics
    draw_entity(
        ax, 0.5, 8.7, 3.6, 3.1, "CLIENTS (Клієнти)",
        [
            ("PK", "client_id : INT"),
            ("", "first_name, last_name"),
            ("UQ", "phone : VARCHAR"),
            ("UQ", "email : VARCHAR"),
            ("", "address : VARCHAR"),
            ("", "created_at : TIMESTAMP"),
        ],
        header_color="#2563eb", border_color="#3b82f6"
    )

    draw_entity(
        ax, 5.1, 8.4, 3.7, 3.4, "VEHICLES (Автомобілі)",
        [
            ("PK", "vehicle_id : INT"),
            ("FK", "client_id → clients"),
            ("", "make, model, year"),
            ("UQ", "vin : VARCHAR(17)"),
            ("UQ", "license_plate : VARCHAR"),
            ("", "color : VARCHAR"),
            ("", "mileage : INT"),
        ],
        header_color="#0284c7", border_color="#38bdf8"
    )

    draw_entity(
        ax, 9.8, 7.6, 4.1, 4.2, "WORK_ORDERS (Замовлення)",
        [
            ("PK", "order_id : INT"),
            ("FK", "vehicle_id → vehicles"),
            ("FK", "mechanic_id → mechanics"),
            ("", "status : VARCHAR(20)"),
            ("", "problem_description"),
            ("", "created_at / updated_at"),
            ("", "completed_at : TIMESTAMP"),
            ("", "total_amount : DECIMAL"),
            ("", "notes : TEXT"),
        ],
        header_color="#d97706", border_color="#f59e0b"
    )

    draw_entity(
        ax, 15.1, 8.5, 3.7, 3.3, "MECHANICS (Механіки)",
        [
            ("PK", "mechanic_id : INT"),
            ("", "first_name, last_name"),
            ("", "specialization : VARCHAR"),
            ("UQ", "phone / email"),
            ("", "hourly_rate : DECIMAL"),
            ("", "hire_date : DATE"),
            ("", "is_active : BOOLEAN"),
        ],
        header_color="#059669", border_color="#10b981"
    )

    # Row 2: Order Services, Order Parts, Payments
    draw_entity(
        ax, 5.0, 4.5, 3.8, 2.5, "ORDER_SERVICES (M:N)",
        [
            ("PK,FK", "order_id → work_orders"),
            ("PK,FK", "service_id → services"),
            ("", "quantity : INT"),
            ("", "price_at_order : DECIMAL"),
        ],
        header_color="#7c3aed", border_color="#8b5cf6"
    )

    draw_entity(
        ax, 9.95, 4.5, 3.8, 2.5, "ORDER_PARTS (M:N)",
        [
            ("PK,FK", "order_id → work_orders"),
            ("PK,FK", "part_id → parts"),
            ("", "quantity : INT"),
            ("", "unit_price_at_order"),
        ],
        header_color="#7c3aed", border_color="#8b5cf6"
    )

    draw_entity(
        ax, 15.1, 4.2, 3.7, 2.8, "PAYMENTS (Оплати)",
        [
            ("PK", "payment_id : INT"),
            ("FK", "order_id → work_orders"),
            ("", "amount : DECIMAL"),
            ("", "payment_method : VARCHAR"),
            ("", "payment_status : VARCHAR"),
            ("", "paid_at : TIMESTAMP"),
        ],
        header_color="#0d9488", border_color="#14b8a6"
    )

    # Row 3: Categories, Services, Parts, Suppliers
    draw_entity(
        ax, 0.5, 0.85, 3.5, 2.6, "SERVICE_CATEGORIES",
        [
            ("PK", "category_id : INT"),
            ("UQ", "name : VARCHAR"),
            ("", "description : TEXT"),
        ],
        header_color="#4f46e5", border_color="#6366f1"
    )

    draw_entity(
        ax, 5.0, 0.7, 3.8, 2.9, "SERVICES (Послуги)",
        [
            ("PK", "service_id : INT"),
            ("FK", "category_id → categories"),
            ("UQ", "name : VARCHAR"),
            ("", "base_price : DECIMAL"),
            ("", "duration_minutes : INT"),
        ],
        header_color="#4338ca", border_color="#6366f1"
    )

    draw_entity(
        ax, 9.95, 0.65, 3.8, 3.05, "PARTS (Запчастини)",
        [
            ("PK", "part_id : INT"),
            ("FK", "supplier_id → suppliers"),
            ("UQ", "sku : VARCHAR"),
            ("", "name, brand"),
            ("", "unit_price : DECIMAL"),
            ("", "stock / min_stock_level"),
        ],
        header_color="#be123c", border_color="#f43f5e"
    )

    draw_entity(
        ax, 15.1, 0.75, 3.7, 2.85, "SUPPLIERS (Постачальники)",
        [
            ("PK", "supplier_id : INT"),
            ("UQ", "name : VARCHAR"),
            ("", "contact_person"),
            ("", "phone / email"),
            ("", "city : VARCHAR"),
        ],
        header_color="#9f1239", border_color="#fb7185"
    )

    # Right sidebar: System / Level 3 entities
    draw_entity(
        ax, 19.35, 8.1, 2.35, 3.2, "USERS (L3)",
        [
            ("PK", "user_id"),
            ("UQ", "username"),
            ("UQ", "email"),
            ("", "password_hash"),
            ("", "role"),
            ("", "is_active"),
        ],
        header_color="#334155", border_color="#64748b"
    )
    draw_entity(
        ax, 19.35, 4.4, 2.35, 2.6, "API_KEYS (L3)",
        [
            ("PK", "key_id"),
            ("FK", "user_id"),
            ("UQ", "api_key"),
            ("", "label"),
        ],
        header_color="#334155", border_color="#64748b"
    )
    draw_entity(
        ax, 19.35, 1.0, 2.35, 2.6, "OPERATION_LOGS",
        [
            ("PK", "log_id"),
            ("FK", "user_id → users"),
            ("", "action"),
            ("", "entity / details"),
        ],
        header_color="#334155", border_color="#64748b"
    )

    # Relationships
    draw_relation(ax, (4.1, 10.2), (5.1, 10.2), "1 : N", "#38bdf8", label_offset=(0, 0.35))
    draw_relation(ax, (8.8, 10.0), (9.8, 10.0), "1 : N", "#f59e0b", label_offset=(0, 0.35))
    draw_relation(ax, (15.1, 10.0), (13.9, 10.0), "1 : N", "#10b981", label_offset=(0, 0.35))

    draw_relation(ax, (10.6, 7.6), (7.6, 7.0), "1 : N", "#a78bfa", label_offset=(-0.3, 0.35))
    draw_relation(ax, (11.85, 7.6), (11.85, 7.0), "1 : N", "#a78bfa", label_offset=(0.55, 0))
    draw_relation(ax, (13.9, 8.2), (15.1, 6.2), "1 : N", "#14b8a6", label_offset=(0.45, 0.15))

    draw_relation(ax, (4.0, 2.15), (5.0, 2.15), "1 : N", "#818cf8", label_offset=(0, 0.32))
    draw_relation(ax, (6.9, 3.6), (6.9, 4.5), "1 : N", "#a78bfa", label_offset=(0.55, 0))
    draw_relation(ax, (11.85, 3.7), (11.85, 4.5), "1 : N", "#a78bfa", label_offset=(0.55, 0))
    draw_relation(ax, (15.1, 2.15), (13.75, 2.15), "1 : N", "#fb7185", label_offset=(0, 0.32))

    # L3 links (both API_KEYS and OPERATION_LOGS reference USERS)
    draw_relation(ax, (20.5, 8.1), (20.5, 7.0), "1 : N", "#64748b", label_offset=(0.48, 0))
    draw_relation(ax, (19.35, 8.4), (19.35, 3.2), "1 : N", "#64748b", rad=0.14, label_offset=(-0.48, -0.3))

    # Legend
    legend_y = 0.2
    ax.text(0.5, legend_y, "Умовні позначення:", color="#94a3b8", fontsize=8.5, fontweight="bold", va="center")
    items = [
        ("PK", "#f59e0b", "Первинний ключ"),
        ("FK", "#38bdf8", "Зовнішній ключ"),
        ("UQ", "#a78bfa", "Унікальне обмеження"),
        ("1 : N", "#cbd5e1", "Один-до-багатьох"),
        ("M : N", "#8b5cf6", "Багато-до-багатьох (через проміжну таблицю)"),
    ]
    lx = 3.2
    for tag, col, desc in items:
        ax.text(lx, legend_y, tag, color=col, fontsize=8, fontweight="bold", va="center", family="DejaVu Sans Mono")
        ax.text(lx + 0.58, legend_y, desc, color="#cbd5e1", fontsize=8, va="center")
        lx += len(desc) * 0.145 + 1.2

    plt.tight_layout(pad=0.3)
    plt.savefig(out_path, dpi=180, facecolor="#0b1120")
    plt.close()
    print(f"Saved ER diagram to {out_path}")


if __name__ == "__main__":
    main()
