"""Report generators (Excel XLSX, PDF, and CSV fallback) for AutoCare Pro."""

import csv
import io
from datetime import datetime


def _fetch_orders_for_report(db):
    return db.fetch_all("""
        SELECT order_id, client_name, client_phone, vehicle_name, license_plate,
               mechanic_name, status, total_amount, paid_amount,
               TO_CHAR(created_at, 'YYYY-MM-DD HH24:MI') AS created_at
        FROM v_order_details
        ORDER BY order_id DESC;
    """)


def generate_orders_csv(db):
    rows = _fetch_orders_for_report(db)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "ID", "Клієнт", "Телефон", "Автомобіль", "Держномер",
        "Механік", "Статус", "Сума (грн)", "Оплачено (грн)", "Дата створення",
    ])
    for r in rows:
        writer.writerow([
            r["order_id"], r["client_name"], r["client_phone"], r["vehicle_name"],
            r["license_plate"], r["mechanic_name"], r["status"],
            f"{r['total_amount']:.2f}", f"{r['paid_amount']:.2f}", r["created_at"],
        ])
    data = buf.getvalue().encode("utf-8-sig")
    return io.BytesIO(data), "autocare_orders.csv", "text/csv; charset=utf-8"


def generate_orders_excel(db):
    """Generate a styled Excel workbook (.xlsx) using openpyxl."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        return generate_orders_csv(db)

    rows = _fetch_orders_for_report(db)
    wb = Workbook()
    ws = wb.active
    ws.title = "Замовлення-наряди"

    headers = [
        "ID", "Клієнт", "Телефон", "Автомобіль", "Держномер",
        "Механік", "Статус", "Сума (грн)", "Оплачено (грн)", "Дата створення",
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for r in rows:
        ws.append([
            r["order_id"], r["client_name"], r["client_phone"], r["vehicle_name"],
            r["license_plate"], r["mechanic_name"], r["status"],
            float(r["total_amount"]), float(r["paid_amount"]), r["created_at"],
        ])

    for col in ws.columns:
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 34)

    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return out, "autocare_orders.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def generate_orders_pdf(db):
    """Generate a printable PDF summary report using ReportLab."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    except ImportError:
        return generate_orders_csv(db)

    rows = _fetch_orders_for_report(db)
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()

    elements = [
        Paragraph("AutoCare Pro — Звіт по замовленнях-нарядах", styles["Title"]),
        Paragraph(f"Згенеровано: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles["Normal"]),
        Spacer(1, 12),
    ]

    data = [["ID", "Client", "Vehicle", "Plate", "Mechanic", "Status", "Total (UAH)", "Paid (UAH)", "Date"]]
    for r in rows:
        data.append([
            str(r["order_id"]),
            r["client_name"],
            r["vehicle_name"],
            r["license_plate"],
            r["mechanic_name"],
            r["status"],
            f"{r['total_amount']:.2f}",
            f"{r['paid_amount']:.2f}",
            r["created_at"],
        ])

    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(table)
    doc.build(elements)
    out.seek(0)
    return out, "autocare_orders.pdf", "application/pdf"
