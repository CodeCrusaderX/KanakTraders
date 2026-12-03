"""PDF generation service for 1/4th A4 (105mm x 148.5mm) white-labeled prints using fpdf2."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fpdf import FPDF

from app.db import REPORTS_DIR
from app.models import Sale

A6_WIDTH = 105.0
A6_HEIGHT = 148.5
MARGIN = 5.0
USABLE_W = A6_WIDTH - 2 * MARGIN  # 95.0 mm


def _safe_filename(text: str) -> str:
    return "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in text)


def _new_quarter_a4_pdf() -> FPDF:
    """Create an FPDF instance sized to 1/4th A4 (105mm x 148.5mm)."""
    pdf = FPDF(orientation="P", unit="mm", format=(A6_WIDTH, A6_HEIGHT))
    pdf.set_margins(MARGIN, MARGIN, MARGIN)
    pdf.set_auto_page_break(auto=True, margin=6)
    pdf.add_page()
    return pdf


def generate_sale_pdf(
    sale: Sale,
    mode: Literal["delivery_challan", "challan_rate", "d_challan", "rate_bill"],
) -> Path:
    """Generate 1/4th A4 Delivery Challan (no rates) or Rate Bill (with rates & totals) PDF."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    is_challan = mode in ("delivery_challan", "d_challan")
    prefix = "D_Challan" if is_challan else "Rate_Bill"
    filename = f"{prefix}_{_safe_filename(sale.bill_no)}.pdf"
    output_path = REPORTS_DIR / filename

    pdf = _new_quarter_a4_pdf()

    title = "DELIVERY CHALLAN" if is_challan else "RATE BILL / ESTIMATE"
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(USABLE_W, 5.5, title, new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(1)

    # Bill & Party Info
    pdf.set_font("Helvetica", "", 7.5)
    half_w = USABLE_W / 2
    pdf.cell(half_w, 4.5, f"Bill No: {sale.bill_no}", border=1)
    pdf.cell(half_w, 4.5, f"Date: {sale.bill_date.strftime('%d-%m-%Y')}", border=1, new_x="LMARGIN", new_y="NEXT")

    pdf.cell(USABLE_W, 4.5, f"Party: {sale.party_name[:48]}", border=1, new_x="LMARGIN", new_y="NEXT")
    addr_parts = [p for p in (sale.party_address, sale.party_city, sale.party_state) if p]
    if addr_parts:
        pdf.cell(USABLE_W, 4.5, f"Addr: {', '.join(addr_parts)[:52]}", border=1, new_x="LMARGIN", new_y="NEXT")
    if sale.party_mobile:
        pdf.cell(USABLE_W, 4.5, f"Mob: {sale.party_mobile}", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Table Header
    pdf.set_font("Helvetica", "B", 7.5)
    if is_challan:
        col_widths = [10.0, 65.0, 20.0]
        headers = ["S.No", "Item", "Qty."]
    else:
        col_widths = [9.0, 40.0, 14.0, 15.0, 17.0]
        headers = ["S.No", "Item", "Qty.", "Rate", "Amount"]

    for w, h in zip(col_widths, headers):
        align = "C" if h == "S.No" else ("R" if h in ("Qty.", "Rate", "Amount") else "L")
        pdf.cell(w, 5, h, border=1, align=align)
    pdf.ln()

    # Table Rows
    pdf.set_font("Helvetica", "", 7.5)
    for item in sale.items:
        pdf.cell(col_widths[0], 4.5, str(item.s_no), border=1, align="C")
        max_len = 36 if is_challan else 22
        pdf.cell(col_widths[1], 4.5, item.item_name[:max_len], border=1, align="L")
        pdf.cell(col_widths[2], 4.5, f"{float(item.qty):.2f}", border=1, align="R")
        if not is_challan:
            pdf.cell(col_widths[3], 4.5, f"{float(item.rate):.2f}", border=1, align="R")
            pdf.cell(col_widths[4], 4.5, f"{float(item.amount):.2f}", border=1, align="R")
        pdf.ln()

    pdf.ln(1.5)

    # Totals
    pdf.set_font("Helvetica", "B", 7.5)
    if is_challan:
        pdf.cell(75.0, 5, "Total Qty:", border=1, align="R")
        pdf.cell(20.0, 5, f"{float(sale.total_qty):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    else:
        label_w = 63.0
        val_w = 32.0
        pdf.cell(label_w, 4.5, "Sub Total:", border=1, align="R")
        pdf.cell(val_w, 4.5, f"{float(sale.sub_total):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(label_w, 4.5, "Adj.:", border=1, align="R")
        pdf.cell(val_w, 4.5, f"{float(sale.adj_amount):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(label_w, 5, "Net Total:", border=1, align="R")
        pdf.cell(val_w, 5, f"{float(sale.net_total):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font("Helvetica", "", 7)
    pdf.cell(half_w, 4, "Receiver's Signature", align="L")
    pdf.cell(half_w, 4, "Authorised Signatory", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(output_path))
    return output_path


def generate_purchase_pdf(purchase) -> Path:
    """Generate 1/4th A4 Purchase Bill PDF (no Kanak Traders branding)."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"Purchase_{_safe_filename(purchase.bill_no)}.pdf"
    output_path = REPORTS_DIR / filename

    pdf = _new_quarter_a4_pdf()
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(USABLE_W, 5.5, "PURCHASE BILL", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(1)

    pdf.set_font("Helvetica", "", 7.5)
    half_w = USABLE_W / 2
    pdf.cell(half_w, 4.5, f"Bill No: {purchase.bill_no}", border=1)
    pdf.cell(half_w, 4.5, f"Date: {purchase.bill_date.strftime('%d-%m-%Y')}", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(USABLE_W, 4.5, f"Supplier: {purchase.party_name[:46]}", border=1, new_x="LMARGIN", new_y="NEXT")
    addr_parts = [p for p in (purchase.party_address, purchase.party_city, purchase.party_state) if p]
    if addr_parts:
        pdf.cell(USABLE_W, 4.5, f"Addr: {', '.join(addr_parts)[:52]}", border=1, new_x="LMARGIN", new_y="NEXT")
    if purchase.party_mobile:
        pdf.cell(USABLE_W, 4.5, f"Mob: {purchase.party_mobile}", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    col_widths = [9.0, 40.0, 14.0, 15.0, 17.0]
    headers = ["S.No", "Item", "Qty.", "Rate", "Amount"]
    pdf.set_font("Helvetica", "B", 7.5)
    for w, h in zip(col_widths, headers):
        align = "C" if h == "S.No" else ("R" if h in ("Qty.", "Rate", "Amount") else "L")
        pdf.cell(w, 5, h, border=1, align=align)
    pdf.ln()

    pdf.set_font("Helvetica", "", 7.5)
    for item in purchase.items:
        pdf.cell(col_widths[0], 4.5, str(item.s_no), border=1, align="C")
        pdf.cell(col_widths[1], 4.5, item.item_name[:22], border=1, align="L")
        pdf.cell(col_widths[2], 4.5, f"{float(item.qty):.2f}", border=1, align="R")
        pdf.cell(col_widths[3], 4.5, f"{float(item.rate):.2f}", border=1, align="R")
        pdf.cell(col_widths[4], 4.5, f"{float(item.amount):.2f}", border=1, align="R")
        pdf.ln()

    pdf.ln(1.5)
    pdf.set_font("Helvetica", "B", 7.5)
    label_w, val_w = 63.0, 32.0
    pdf.cell(label_w, 4.5, "Sub Total:", border=1, align="R")
    pdf.cell(val_w, 4.5, f"{float(purchase.sub_total):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(label_w, 4.5, "Adj.:", border=1, align="R")
    pdf.cell(val_w, 4.5, f"{float(purchase.adj_amount):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(label_w, 5, "Net Total:", border=1, align="R")
    pdf.cell(val_w, 5, f"{float(purchase.net_total):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(output_path))
    return output_path


def generate_report_pdf(
    title: str,
    rows: list,
    date_from=None,
    date_to=None,
    report_mode: str | None = None,
    party_name: str | None = None,
) -> Path:
    """Generate 1/4th A4 Sale Report or Purchase Report PDF."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{_safe_filename(title)}.pdf"
    output_path = REPORTS_DIR / filename

    pdf = _new_quarter_a4_pdf()
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(USABLE_W, 5.5, title.upper(), new_x="LMARGIN", new_y="NEXT", align="C")

    mode_labels = {
        "datewise": "DateWise",
        "partywise": "PartyWise",
        "datewisepartywise": "DateWisePartyWise",
    }
    if report_mode in mode_labels:
        pdf.set_font("Helvetica", "B", 7)
        pdf.cell(USABLE_W, 4, f"Report Type: {mode_labels[report_mode]}", new_x="LMARGIN", new_y="NEXT", align="C")

    if party_name:
        pdf.set_font("Helvetica", "", 7)
        pdf.cell(USABLE_W, 4, f"Party: {party_name}", new_x="LMARGIN", new_y="NEXT", align="C")

    if date_from or date_to:
        pdf.set_font("Helvetica", "", 7)
        d_from = date_from.strftime("%d-%m-%Y") if date_from else "Start"
        d_to = date_to.strftime("%d-%m-%Y") if date_to else "End"
        pdf.cell(USABLE_W, 4, f"Period: {d_from} to {d_to}", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(1.5)

    col_widths = [9.0, 18.0, 18.0, 32.0, 18.0]
    headers = ["S.No", "Date", "Bill No", "Party", "Net Amt"]
    pdf.set_font("Helvetica", "B", 7)
    for w, h in zip(col_widths, headers):
        align = "C" if h == "S.No" else ("R" if h == "Net Amt" else "L")
        pdf.cell(w, 4.5, h, border=1, align=align)
    pdf.ln()

    pdf.set_font("Helvetica", "", 7)
    grand_total = 0.0
    for idx, row in enumerate(rows, start=1):
        amt = float(row.net_total)
        grand_total += amt
        pdf.cell(col_widths[0], 4.2, str(idx), border=1, align="C")
        pdf.cell(col_widths[1], 4.2, row.bill_date.strftime("%d-%m-%y"), border=1, align="L")
        pdf.cell(col_widths[2], 4.2, row.bill_no[:10], border=1, align="L")
        pdf.cell(col_widths[3], 4.2, row.party_name[:18], border=1, align="L")
        pdf.cell(col_widths[4], 4.2, f"{amt:.2f}", border=1, align="R")
        pdf.ln()

    pdf.set_font("Helvetica", "B", 7.5)
    pdf.cell(77.0, 5, "Grand Total:", border=1, align="R")
    pdf.cell(18.0, 5, f"{grand_total:.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(output_path))
    return output_path


def generate_voucher_pdf(
    title: str,
    voucher_no: str,
    voucher_date,
    party_name: str,
    amount,
    payment_mode: str,
    remark: str,
) -> Path:
    """Generate 1/4th A4 Receipt or Payment Voucher PDF."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{_safe_filename(title)}_{_safe_filename(voucher_no)}.pdf"
    output_path = REPORTS_DIR / filename

    pdf = _new_quarter_a4_pdf()
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(USABLE_W, 5.5, title.upper(), new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 8)
    half_w = USABLE_W / 2
    pdf.cell(half_w, 5, f"No: {voucher_no}", border=1)
    pdf.cell(half_w, 5, f"Date: {voucher_date.strftime('%d-%m-%Y')}", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(USABLE_W, 5, f"Party: {party_name[:46]}", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(half_w, 5, f"Mode: {payment_mode}", border=1)
    pdf.set_font("Helvetica", "B", 8)
    pdf.cell(half_w, 5, f"Amount: {float(amount):.2f}", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8)
    if remark:
        pdf.cell(USABLE_W, 5, f"Remark: {remark[:46]}", border=1, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(10)
    pdf.set_font("Helvetica", "", 7)
    pdf.cell(half_w, 4, "Receiver's Signature", align="L")
    pdf.cell(half_w, 4, "Authorised Signatory", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(output_path))
    return output_path
