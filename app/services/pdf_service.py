"""PDF generation service for Delivery Challan and Challan Rate using fpdf2."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fpdf import FPDF

from app.db import REPORTS_DIR
from app.models import Sale


def _safe_filename(text: str) -> str:
    return "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in text)


def generate_sale_pdf(sale: Sale, mode: Literal["delivery_challan", "challan_rate"]) -> Path:
    """Generate Delivery Challan (no rates) or Challan Rate (with rates & totals) PDF."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    prefix = "Delivery_Challan" if mode == "delivery_challan" else "Challan_Rate"
    filename = f"{prefix}_{_safe_filename(sale.bill_no)}.pdf"
    output_path = REPORTS_DIR / filename

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Header
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 8, "KANAK TRADERS", new_x="LMARGIN", new_y="NEXT", align="C")

    title = "DELIVERY CHALLAN" if mode == "delivery_challan" else "CHALLAN / ESTIMATE (WITH RATE)"
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(3)

    # Bill & Party Info Box
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(95, 6, f"Bill / Challan No: {sale.bill_no}", border=1)
    pdf.cell(95, 6, f"Date: {sale.bill_date.strftime('%d-%m-%Y')}", border=1, new_x="LMARGIN", new_y="NEXT")

    pdf.cell(190, 6, f"Party Name: {sale.party_name}", border=1, new_x="LMARGIN", new_y="NEXT")
    if sale.party_address:
        pdf.cell(190, 6, f"Address: {sale.party_address}", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(95, 6, f"Mobile: {sale.party_mobile or '-'}", border=1)
    pdf.cell(95, 6, f"GSTIN: {sale.party_gstin or '-'}", border=1, new_x="LMARGIN", new_y="NEXT")
    if mode == "challan_rate":
        pdf.cell(95, 6, f"Payment Mode: {sale.payment_mode}", border=1)
        pdf.cell(95, 6, f"Remarks: {sale.remarks or '-'}", border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Table Header
    pdf.set_font("Helvetica", "B", 10)
    if mode == "delivery_challan":
        col_widths = [20, 120, 25, 25]
        headers = ["S.No", "Item Name", "Unit", "Qty"]
    else:
        col_widths = [15, 85, 20, 20, 25, 25]
        headers = ["S.No", "Item Name", "Unit", "Qty", "Rate", "Amount"]

    for w, h in zip(col_widths, headers):
        align = "C" if h in ("S.No", "Unit") else ("R" if h in ("Qty", "Rate", "Amount") else "L")
        pdf.cell(w, 7, h, border=1, align=align)
    pdf.ln()

    # Table Rows
    pdf.set_font("Helvetica", "", 10)
    for item in sale.items:
        pdf.cell(col_widths[0], 6, str(item.s_no), border=1, align="C")
        pdf.cell(col_widths[1], 6, item.item_name[:48], border=1, align="L")
        pdf.cell(col_widths[2], 6, item.unit, border=1, align="C")
        pdf.cell(col_widths[3], 6, f"{float(item.qty):.3f}", border=1, align="R")
        if mode == "challan_rate":
            pdf.cell(col_widths[4], 6, f"{float(item.rate):.2f}", border=1, align="R")
            pdf.cell(col_widths[5], 6, f"{float(item.amount):.2f}", border=1, align="R")
        pdf.ln()

    pdf.ln(2)

    # Totals
    pdf.set_font("Helvetica", "B", 10)
    if mode == "delivery_challan":
        pdf.cell(165, 7, "Total Quantity:", border=1, align="R")
        pdf.cell(25, 7, f"{float(sale.total_qty):.3f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(140, 6, "Total Qty:", border=1, align="R")
        pdf.cell(50, 6, f"{float(sale.total_qty):.3f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(140, 6, "Sub Total:", border=1, align="R")
        pdf.cell(50, 6, f"{float(sale.sub_total):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(140, 6, "Discount:", border=1, align="R")
        pdf.cell(50, 6, f"{float(sale.discount_amount):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(140, 6, "Other Charges:", border=1, align="R")
        pdf.cell(50, 6, f"{float(sale.other_charges):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(140, 7, "Net Total:", border=1, align="R")
        pdf.cell(50, 7, f"{float(sale.net_total):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(12)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(95, 6, "Receiver's Signature", align="L")
    pdf.cell(95, 6, "For KANAK TRADERS", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(output_path))
    return output_path
