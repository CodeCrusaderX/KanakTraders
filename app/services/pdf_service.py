"""PDF generation service for 1/4th A4 (top-left 105mm x 147mm quadrant on A4) white-labeled prints using fpdf2."""

from __future__ import annotations

from pathlib import Path
from typing import Literal
import uuid

from fpdf import FPDF

from app.db import REPORTS_DIR
from app.models import Sale

A4_WIDTH = 210.0
A4_HEIGHT = 297.0
QUAD_WIDTH = 105.0
QUAD_HEIGHT = 147.0
MARGIN = 8.0
LEFT_MARGIN = (A4_WIDTH - QUAD_WIDTH) / 2.0 + MARGIN  # 60.5 mm (centered 105mm sheet)
RIGHT_MARGIN = (A4_WIDTH - QUAD_WIDTH) / 2.0 + MARGIN  # 60.5 mm (keeps x <= 149.5mm)
BOTTOM_MARGIN = A4_HEIGHT - QUAD_HEIGHT + MARGIN  # 158.0 mm (auto page break at y = 139mm)
USABLE_W = QUAD_WIDTH - 2 * MARGIN  # 89.0 mm (x: 60.5mm..149.5mm)


def _safe_filename(text: str) -> str:
    return "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in text)


def _new_quarter_a4_pdf() -> FPDF:
    """Create an A4 FPDF instance constrained to the top-left 1/4th A4 quadrant (105mm x 147mm)."""
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(LEFT_MARGIN, MARGIN, RIGHT_MARGIN)
    pdf.set_auto_page_break(auto=True, margin=BOTTOM_MARGIN)
    pdf.add_page()
    return pdf


def _fmt_date(val) -> str:
    """Format a date or ISO date string as DD-MMM-YY (e.g. 18-Dec-26)."""
    if not val:
        return ""
    if hasattr(val, "strftime"):
        return val.strftime("%d-%b-%y")
    s = str(val).strip()
    try:
        from datetime import datetime
        return datetime.strptime(s[:10], "%Y-%m-%d").strftime("%d-%b-%y")
    except ValueError:
        return s


def _new_full_a4_pdf() -> FPDF:
    """Create a full standard A4 FPDF instance (210mm x 297mm) with 10mm margins."""
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(10.0, 10.0, 10.0)
    pdf.set_auto_page_break(auto=True, margin=10.0)
    pdf.add_page()
    return pdf


def generate_sale_pdf(
    sale: Sale,
    mode: Literal["delivery_challan", "challan_rate", "d_challan", "rate_bill"],
    old_balance: float = 0.0,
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
        col_widths = [10.0, 59.0, 20.0]
        headers = ["S.No", "Item", "Qty."]
    else:
        col_widths = [9.0, 34.0, 14.0, 15.0, 17.0]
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
        pdf.cell(69.0, 5, "Total Qty:", border=1, align="R")
        pdf.cell(20.0, 5, f"{float(sale.total_qty):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    else:
        label_w = 57.0
        val_w = 32.0
        pdf.cell(label_w, 4.5, "Sub Total:", border=1, align="R")
        pdf.cell(val_w, 4.5, f"{float(sale.sub_total):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(label_w, 4.5, "Adj.:", border=1, align="R")
        pdf.cell(val_w, 4.5, f"{float(sale.adj_amount):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(label_w, 5, "Net Total:", border=1, align="R")
        pdf.cell(val_w, 5, f"{float(sale.net_total):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(label_w, 4.5, "Old Balance:", border=1, align="R")
        pdf.cell(val_w, 4.5, f"{float(old_balance):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        grand_total = float(old_balance) + float(sale.net_total or 0)
        pdf.cell(label_w, 5, "Grand Total:", border=1, align="R")
        pdf.cell(val_w, 5, f"{grand_total:.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font("Helvetica", "", 7)
    pdf.cell(half_w, 4, "Receiver's Signature", align="L")
    pdf.cell(half_w, 4, "Authorised Signatory", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(output_path))
    return output_path


def _generate_tx_details_pdf(data: dict, title: str, filename_prefix: str) -> Path:
    """Generate a full A4 PDF for Sale Detail or Purchase Detail reports grouped by Party and Item."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / f"{filename_prefix}_{uuid.uuid4().hex[:8]}.pdf"
    pdf = _new_full_a4_pdf()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13.0)
    pdf.cell(0, 7, f"Kanak Traders - {title}", new_x="LMARGIN", new_y="NEXT", align="C")

    filters = []
    if data.get("bill_no"):
        filters.append(f"Bill No: {data['bill_no']}")
    if data.get("date_from"):
        filters.append(f"From: {_fmt_date(data['date_from'])}")
    if data.get("date_to"):
        filters.append(f"To: {_fmt_date(data['date_to'])}")
    if data.get("party_name"):
        filters.append(f"Party: {data['party_name']}")
    if data.get("item_name"):
        filters.append(f"Item: {data['item_name']}")
    if filters:
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(0, 5, " | ".join(filters), new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    is_sale = filename_prefix == "sale_details"
    col_widths = [22, 22, 42, 46, 18, 18, 22]
    headers = (
        ["SaleNo", "SaleDate", "SaleParty", "Item", "Qty", "Rate", "Item Amt"]
        if is_sale
        else ["PurNo", "PurDate", "PurParty", "Item", "Qty", "Rate", "Item Amt"]
    )
    aligns = ["L", "C", "L", "L", "R", "R", "R"]

    def _draw_table_header():
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_fill_color(238, 242, 247)
        pdf.set_text_color(0, 0, 0)
        for w, h, a in zip(col_widths, headers, aligns):
            pdf.cell(w, 6.0, h, border=1, align=a, fill=True)
        pdf.ln()

    _draw_table_header()

    # Group rows by party_name, then by item_name
    parties: dict[str, dict[str, list[dict]]] = {}
    for r in data.get("rows", []):
        p_name = str(r.get("party_name", ""))
        i_name = str(r.get("item_name", ""))
        parties.setdefault(p_name, {}).setdefault(i_name, []).append(r)

    grand_qty = 0.0
    grand_amt = 0.0

    for p_name, items_map in parties.items():
        party_qty = 0.0
        party_amt = 0.0
        for i_name, item_rows in items_map.items():
            item_qty = 0.0
            item_amt = 0.0
            for r in item_rows:
                if pdf.get_y() > 272:
                    pdf.add_page()
                    _draw_table_header()
                q_val = float(r.get("qty", 0) or 0)
                a_val = float(r.get("amount", 0) or 0)
                item_qty += q_val
                item_amt += a_val

                pdf.set_font("Helvetica", "", 8.0)
                pdf.set_text_color(0, 0, 0)
                vals = [
                    str(r.get("bill_no", ""))[:12],
                    _fmt_date(str(r.get("bill_date", ""))),
                    p_name[:24],
                    i_name[:26],
                    f"{q_val:.2f}",
                    str(r.get("rate", "0.00")),
                    f"{a_val:.2f}",
                ]
                for w, v, a in zip(col_widths, vals, aligns):
                    pdf.cell(w, 5.6, v, border=1, align=a)
                pdf.ln()

            party_qty += item_qty
            party_amt += item_amt

            if pdf.get_y() > 272:
                pdf.add_page()
                _draw_table_header()
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(0, 0, 180)
            pdf.cell(sum(col_widths[:4]), 5.8, f"Item Total {i_name}"[:58], border=1, align="R")
            pdf.cell(col_widths[4], 5.8, f"{item_qty:.2f}", border=1, align="R")
            pdf.cell(col_widths[5], 5.8, "", border=1, align="R")
            pdf.cell(col_widths[6], 5.8, f"{item_amt:.2f}", border=1, align="R")
            pdf.ln()

        grand_qty += party_qty
        grand_amt += party_amt

        if pdf.get_y() > 272:
            pdf.add_page()
            _draw_table_header()
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(180, 0, 0)
        pdf.cell(sum(col_widths[:4]), 6.0, f"Party Total {p_name}"[:58], border=1, align="R")
        pdf.cell(col_widths[4], 6.0, f"{party_qty:.2f}", border=1, align="R")
        pdf.cell(col_widths[5], 6.0, "", border=1, align="R")
        pdf.cell(col_widths[6], 6.0, f"{party_amt:.2f}", border=1, align="R")
        pdf.ln()

    if pdf.get_y() > 268:
        pdf.add_page()
        _draw_table_header()
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(0, 0, 0)
    pdf.set_fill_color(240, 243, 247)
    pdf.cell(sum(col_widths[:4]), 6.2, "Grand Total", border=1, align="R", fill=True)
    pdf.cell(col_widths[4], 6.2, f"{grand_qty:.2f}", border=1, align="R", fill=True)
    pdf.cell(col_widths[5], 6.2, "", border=1, align="R", fill=True)
    pdf.cell(col_widths[6], 6.2, f"{grand_amt:.2f}", border=1, align="R", fill=True)
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def generate_sale_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Sale Detail Report", "sale_details")


def generate_purchase_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Purchase Detail Report", "purchase_details")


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

    col_widths = [9.0, 34.0, 14.0, 15.0, 17.0]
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
    label_w, val_w = 57.0, 32.0
    pdf.cell(label_w, 4.5, "Sub Total:", border=1, align="R")
    pdf.cell(val_w, 4.5, f"{float(purchase.sub_total):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(label_w, 4.5, "Adj.:", border=1, align="R")
    pdf.cell(val_w, 4.5, f"{float(purchase.adj_amount):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(label_w, 5, "Net Total:", border=1, align="R")
    pdf.cell(val_w, 5, f"{float(purchase.net_total):.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(output_path))
    return output_path


def _generate_tx_details_pdf(data: dict, title: str, filename_prefix: str) -> Path:
    """Generate a full A4 PDF for Sale Detail or Purchase Detail reports grouped by Party and Item."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / f"{filename_prefix}_{uuid.uuid4().hex[:8]}.pdf"
    pdf = _new_full_a4_pdf()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13.0)
    pdf.cell(0, 7, f"Kanak Traders - {title}", new_x="LMARGIN", new_y="NEXT", align="C")

    filters = []
    if data.get("bill_no"):
        filters.append(f"Bill No: {data['bill_no']}")
    if data.get("date_from"):
        filters.append(f"From: {_fmt_date(data['date_from'])}")
    if data.get("date_to"):
        filters.append(f"To: {_fmt_date(data['date_to'])}")
    if data.get("party_name"):
        filters.append(f"Party: {data['party_name']}")
    if data.get("item_name"):
        filters.append(f"Item: {data['item_name']}")
    if filters:
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(0, 5, " | ".join(filters), new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    is_sale = filename_prefix == "sale_details"
    col_widths = [22, 22, 42, 46, 18, 18, 22]
    headers = (
        ["SaleNo", "SaleDate", "SaleParty", "Item", "Qty", "Rate", "Item Amt"]
        if is_sale
        else ["PurNo", "PurDate", "PurParty", "Item", "Qty", "Rate", "Item Amt"]
    )
    aligns = ["L", "C", "L", "L", "R", "R", "R"]

    def _draw_table_header():
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_fill_color(238, 242, 247)
        pdf.set_text_color(0, 0, 0)
        for w, h, a in zip(col_widths, headers, aligns):
            pdf.cell(w, 6.0, h, border=1, align=a, fill=True)
        pdf.ln()

    _draw_table_header()

    # Group rows by party_name, then by item_name
    parties: dict[str, dict[str, list[dict]]] = {}
    for r in data.get("rows", []):
        p_name = str(r.get("party_name", ""))
        i_name = str(r.get("item_name", ""))
        parties.setdefault(p_name, {}).setdefault(i_name, []).append(r)

    grand_qty = 0.0
    grand_amt = 0.0

    for p_name, items_map in parties.items():
        party_qty = 0.0
        party_amt = 0.0
        for i_name, item_rows in items_map.items():
            item_qty = 0.0
            item_amt = 0.0
            for r in item_rows:
                if pdf.get_y() > 272:
                    pdf.add_page()
                    _draw_table_header()
                q_val = float(r.get("qty", 0) or 0)
                a_val = float(r.get("amount", 0) or 0)
                item_qty += q_val
                item_amt += a_val

                pdf.set_font("Helvetica", "", 8.0)
                pdf.set_text_color(0, 0, 0)
                vals = [
                    str(r.get("bill_no", ""))[:12],
                    _fmt_date(str(r.get("bill_date", ""))),
                    p_name[:24],
                    i_name[:26],
                    f"{q_val:.2f}",
                    str(r.get("rate", "0.00")),
                    f"{a_val:.2f}",
                ]
                for w, v, a in zip(col_widths, vals, aligns):
                    pdf.cell(w, 5.6, v, border=1, align=a)
                pdf.ln()

            party_qty += item_qty
            party_amt += item_amt

            if pdf.get_y() > 272:
                pdf.add_page()
                _draw_table_header()
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(0, 0, 180)
            pdf.cell(sum(col_widths[:4]), 5.8, f"Item Total {i_name}"[:58], border=1, align="R")
            pdf.cell(col_widths[4], 5.8, f"{item_qty:.2f}", border=1, align="R")
            pdf.cell(col_widths[5], 5.8, "", border=1, align="R")
            pdf.cell(col_widths[6], 5.8, f"{item_amt:.2f}", border=1, align="R")
            pdf.ln()

        grand_qty += party_qty
        grand_amt += party_amt

        if pdf.get_y() > 272:
            pdf.add_page()
            _draw_table_header()
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(180, 0, 0)
        pdf.cell(sum(col_widths[:4]), 6.0, f"Party Total {p_name}"[:58], border=1, align="R")
        pdf.cell(col_widths[4], 6.0, f"{party_qty:.2f}", border=1, align="R")
        pdf.cell(col_widths[5], 6.0, "", border=1, align="R")
        pdf.cell(col_widths[6], 6.0, f"{party_amt:.2f}", border=1, align="R")
        pdf.ln()

    if pdf.get_y() > 268:
        pdf.add_page()
        _draw_table_header()
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(0, 0, 0)
    pdf.set_fill_color(240, 243, 247)
    pdf.cell(sum(col_widths[:4]), 6.2, "Grand Total", border=1, align="R", fill=True)
    pdf.cell(col_widths[4], 6.2, f"{grand_qty:.2f}", border=1, align="R", fill=True)
    pdf.cell(col_widths[5], 6.2, "", border=1, align="R", fill=True)
    pdf.cell(col_widths[6], 6.2, f"{grand_amt:.2f}", border=1, align="R", fill=True)
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def generate_sale_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Sale Detail Report", "sale_details")


def generate_purchase_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Purchase Detail Report", "purchase_details")


def generate_report_pdf(
    title: str,
    rows: list,
    date_from=None,
    date_to=None,
    report_mode: str | None = None,
    party_name: str | None = None,
) -> Path:
    """Generate full A4 Sale Report or Purchase Report PDF."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{_safe_filename(title)}.pdf"
    output_path = REPORTS_DIR / filename

    pdf = _new_full_a4_pdf()
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(190.0, 7, title.upper(), new_x="LMARGIN", new_y="NEXT", align="C")

    mode_labels = {
        "datewise": "DateWise",
        "partywise": "PartyWise",
        "datewisepartywise": "DateWisePartyWise",
    }
    if report_mode in mode_labels:
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(190.0, 5, f"Report Type: {mode_labels[report_mode]}", new_x="LMARGIN", new_y="NEXT", align="C")

    if party_name:
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(190.0, 5, f"Party: {party_name}", new_x="LMARGIN", new_y="NEXT", align="C")

    if date_from or date_to:
        pdf.set_font("Helvetica", "", 9)
        d_from = date_from.strftime("%d-%m-%Y") if date_from else "Start"
        d_to = date_to.strftime("%d-%m-%Y") if date_to else "End"
        pdf.cell(190.0, 5, f"Period: {d_from} to {d_to}", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    col_widths = [14.0, 26.0, 26.0, 90.0, 34.0]
    headers = ["S.No", "Date", "Bill No", "Party", "Net Amt"]
    pdf.set_font("Helvetica", "B", 9)
    for w, h in zip(col_widths, headers):
        align = "C" if h == "S.No" else ("R" if h == "Net Amt" else "L")
        pdf.cell(w, 6, h, border=1, align=align)
    pdf.ln()

    pdf.set_font("Helvetica", "", 8.5)
    grand_total = 0.0
    for idx, row in enumerate(rows, start=1):
        amt = float(row.net_total)
        grand_total += amt
        pdf.cell(col_widths[0], 5.5, str(idx), border=1, align="C")
        pdf.cell(col_widths[1], 5.5, _fmt_date(row.bill_date), border=1, align="L")
        pdf.cell(col_widths[2], 5.5, row.bill_no[:14], border=1, align="L")
        pdf.cell(col_widths[3], 5.5, row.party_name[:48], border=1, align="L")
        pdf.cell(col_widths[4], 5.5, f"{amt:.2f}", border=1, align="R")
        pdf.ln()

    pdf.set_font("Helvetica", "B", 7.5)
    pdf.cell(71.0, 5, "Grand Total:", border=1, align="R")
    pdf.cell(18.0, 5, f"{grand_total:.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(output_path))
    return output_path


def _generate_tx_details_pdf(data: dict, title: str, filename_prefix: str) -> Path:
    """Generate a full A4 PDF for Sale Detail or Purchase Detail reports grouped by Party and Item."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / f"{filename_prefix}_{uuid.uuid4().hex[:8]}.pdf"
    pdf = _new_full_a4_pdf()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13.0)
    pdf.cell(0, 7, f"Kanak Traders - {title}", new_x="LMARGIN", new_y="NEXT", align="C")

    filters = []
    if data.get("bill_no"):
        filters.append(f"Bill No: {data['bill_no']}")
    if data.get("date_from"):
        filters.append(f"From: {_fmt_date(data['date_from'])}")
    if data.get("date_to"):
        filters.append(f"To: {_fmt_date(data['date_to'])}")
    if data.get("party_name"):
        filters.append(f"Party: {data['party_name']}")
    if data.get("item_name"):
        filters.append(f"Item: {data['item_name']}")
    if filters:
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(0, 5, " | ".join(filters), new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    is_sale = filename_prefix == "sale_details"
    col_widths = [22, 22, 42, 46, 18, 18, 22]
    headers = (
        ["SaleNo", "SaleDate", "SaleParty", "Item", "Qty", "Rate", "Item Amt"]
        if is_sale
        else ["PurNo", "PurDate", "PurParty", "Item", "Qty", "Rate", "Item Amt"]
    )
    aligns = ["L", "C", "L", "L", "R", "R", "R"]

    def _draw_table_header():
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_fill_color(238, 242, 247)
        pdf.set_text_color(0, 0, 0)
        for w, h, a in zip(col_widths, headers, aligns):
            pdf.cell(w, 6.0, h, border=1, align=a, fill=True)
        pdf.ln()

    _draw_table_header()

    # Group rows by party_name, then by item_name
    parties: dict[str, dict[str, list[dict]]] = {}
    for r in data.get("rows", []):
        p_name = str(r.get("party_name", ""))
        i_name = str(r.get("item_name", ""))
        parties.setdefault(p_name, {}).setdefault(i_name, []).append(r)

    grand_qty = 0.0
    grand_amt = 0.0

    for p_name, items_map in parties.items():
        party_qty = 0.0
        party_amt = 0.0
        for i_name, item_rows in items_map.items():
            item_qty = 0.0
            item_amt = 0.0
            for r in item_rows:
                if pdf.get_y() > 272:
                    pdf.add_page()
                    _draw_table_header()
                q_val = float(r.get("qty", 0) or 0)
                a_val = float(r.get("amount", 0) or 0)
                item_qty += q_val
                item_amt += a_val

                pdf.set_font("Helvetica", "", 8.0)
                pdf.set_text_color(0, 0, 0)
                vals = [
                    str(r.get("bill_no", ""))[:12],
                    _fmt_date(str(r.get("bill_date", ""))),
                    p_name[:24],
                    i_name[:26],
                    f"{q_val:.2f}",
                    str(r.get("rate", "0.00")),
                    f"{a_val:.2f}",
                ]
                for w, v, a in zip(col_widths, vals, aligns):
                    pdf.cell(w, 5.6, v, border=1, align=a)
                pdf.ln()

            party_qty += item_qty
            party_amt += item_amt

            if pdf.get_y() > 272:
                pdf.add_page()
                _draw_table_header()
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(0, 0, 180)
            pdf.cell(sum(col_widths[:4]), 5.8, f"Item Total {i_name}"[:58], border=1, align="R")
            pdf.cell(col_widths[4], 5.8, f"{item_qty:.2f}", border=1, align="R")
            pdf.cell(col_widths[5], 5.8, "", border=1, align="R")
            pdf.cell(col_widths[6], 5.8, f"{item_amt:.2f}", border=1, align="R")
            pdf.ln()

        grand_qty += party_qty
        grand_amt += party_amt

        if pdf.get_y() > 272:
            pdf.add_page()
            _draw_table_header()
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(180, 0, 0)
        pdf.cell(sum(col_widths[:4]), 6.0, f"Party Total {p_name}"[:58], border=1, align="R")
        pdf.cell(col_widths[4], 6.0, f"{party_qty:.2f}", border=1, align="R")
        pdf.cell(col_widths[5], 6.0, "", border=1, align="R")
        pdf.cell(col_widths[6], 6.0, f"{party_amt:.2f}", border=1, align="R")
        pdf.ln()

    if pdf.get_y() > 268:
        pdf.add_page()
        _draw_table_header()
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(0, 0, 0)
    pdf.set_fill_color(240, 243, 247)
    pdf.cell(sum(col_widths[:4]), 6.2, "Grand Total", border=1, align="R", fill=True)
    pdf.cell(col_widths[4], 6.2, f"{grand_qty:.2f}", border=1, align="R", fill=True)
    pdf.cell(col_widths[5], 6.2, "", border=1, align="R", fill=True)
    pdf.cell(col_widths[6], 6.2, f"{grand_amt:.2f}", border=1, align="R", fill=True)
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def generate_sale_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Sale Detail Report", "sale_details")


def generate_purchase_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Purchase Detail Report", "purchase_details")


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


def _generate_tx_details_pdf(data: dict, title: str, filename_prefix: str) -> Path:
    """Generate a full A4 PDF for Sale Detail or Purchase Detail reports grouped by Party and Item."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / f"{filename_prefix}_{uuid.uuid4().hex[:8]}.pdf"
    pdf = _new_full_a4_pdf()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13.0)
    pdf.cell(0, 7, f"Kanak Traders - {title}", new_x="LMARGIN", new_y="NEXT", align="C")

    filters = []
    if data.get("bill_no"):
        filters.append(f"Bill No: {data['bill_no']}")
    if data.get("date_from"):
        filters.append(f"From: {_fmt_date(data['date_from'])}")
    if data.get("date_to"):
        filters.append(f"To: {_fmt_date(data['date_to'])}")
    if data.get("party_name"):
        filters.append(f"Party: {data['party_name']}")
    if data.get("item_name"):
        filters.append(f"Item: {data['item_name']}")
    if filters:
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(0, 5, " | ".join(filters), new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    is_sale = filename_prefix == "sale_details"
    col_widths = [22, 22, 42, 46, 18, 18, 22]
    headers = (
        ["SaleNo", "SaleDate", "SaleParty", "Item", "Qty", "Rate", "Item Amt"]
        if is_sale
        else ["PurNo", "PurDate", "PurParty", "Item", "Qty", "Rate", "Item Amt"]
    )
    aligns = ["L", "C", "L", "L", "R", "R", "R"]

    def _draw_table_header():
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_fill_color(238, 242, 247)
        pdf.set_text_color(0, 0, 0)
        for w, h, a in zip(col_widths, headers, aligns):
            pdf.cell(w, 6.0, h, border=1, align=a, fill=True)
        pdf.ln()

    _draw_table_header()

    # Group rows by party_name, then by item_name
    parties: dict[str, dict[str, list[dict]]] = {}
    for r in data.get("rows", []):
        p_name = str(r.get("party_name", ""))
        i_name = str(r.get("item_name", ""))
        parties.setdefault(p_name, {}).setdefault(i_name, []).append(r)

    grand_qty = 0.0
    grand_amt = 0.0

    for p_name, items_map in parties.items():
        party_qty = 0.0
        party_amt = 0.0
        for i_name, item_rows in items_map.items():
            item_qty = 0.0
            item_amt = 0.0
            for r in item_rows:
                if pdf.get_y() > 272:
                    pdf.add_page()
                    _draw_table_header()
                q_val = float(r.get("qty", 0) or 0)
                a_val = float(r.get("amount", 0) or 0)
                item_qty += q_val
                item_amt += a_val

                pdf.set_font("Helvetica", "", 8.0)
                pdf.set_text_color(0, 0, 0)
                vals = [
                    str(r.get("bill_no", ""))[:12],
                    _fmt_date(str(r.get("bill_date", ""))),
                    p_name[:24],
                    i_name[:26],
                    f"{q_val:.2f}",
                    str(r.get("rate", "0.00")),
                    f"{a_val:.2f}",
                ]
                for w, v, a in zip(col_widths, vals, aligns):
                    pdf.cell(w, 5.6, v, border=1, align=a)
                pdf.ln()

            party_qty += item_qty
            party_amt += item_amt

            if pdf.get_y() > 272:
                pdf.add_page()
                _draw_table_header()
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(0, 0, 180)
            pdf.cell(sum(col_widths[:4]), 5.8, f"Item Total {i_name}"[:58], border=1, align="R")
            pdf.cell(col_widths[4], 5.8, f"{item_qty:.2f}", border=1, align="R")
            pdf.cell(col_widths[5], 5.8, "", border=1, align="R")
            pdf.cell(col_widths[6], 5.8, f"{item_amt:.2f}", border=1, align="R")
            pdf.ln()

        grand_qty += party_qty
        grand_amt += party_amt

        if pdf.get_y() > 272:
            pdf.add_page()
            _draw_table_header()
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(180, 0, 0)
        pdf.cell(sum(col_widths[:4]), 6.0, f"Party Total {p_name}"[:58], border=1, align="R")
        pdf.cell(col_widths[4], 6.0, f"{party_qty:.2f}", border=1, align="R")
        pdf.cell(col_widths[5], 6.0, "", border=1, align="R")
        pdf.cell(col_widths[6], 6.0, f"{party_amt:.2f}", border=1, align="R")
        pdf.ln()

    if pdf.get_y() > 268:
        pdf.add_page()
        _draw_table_header()
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(0, 0, 0)
    pdf.set_fill_color(240, 243, 247)
    pdf.cell(sum(col_widths[:4]), 6.2, "Grand Total", border=1, align="R", fill=True)
    pdf.cell(col_widths[4], 6.2, f"{grand_qty:.2f}", border=1, align="R", fill=True)
    pdf.cell(col_widths[5], 6.2, "", border=1, align="R", fill=True)
    pdf.cell(col_widths[6], 6.2, f"{grand_amt:.2f}", border=1, align="R", fill=True)
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def generate_sale_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Sale Detail Report", "sale_details")


def generate_purchase_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Purchase Detail Report", "purchase_details")


def generate_party_statement_pdf(data: dict) -> Path:
    """Generate 1/4th A4 Party Statement PDF."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    party = data["party"]
    filename = f"Party_Statement_{_safe_filename(party['party_name'])}.pdf"
    output_path = REPORTS_DIR / filename

    ps_left = (A4_WIDTH - QUAD_WIDTH) / 2.0 + 1.0  # 53.5 mm (1mm margin inside 105mm sheet)
    ps_right = ps_left
    ps_w = QUAD_WIDTH - 2.0  # 103.0 mm

    class _PartyStatementPDF(FPDF):
        def header(self):
            self.set_font("Helvetica", "I", 7)
            self.cell(20.0, 5.5, f"Page {self.page_no()}", align="L")
            if self.page_no() == 1:
                self.set_font("Helvetica", "B", 10)
                self.cell(ps_w - 40.0, 5.5, "PARTY STATEMENT", align="C")
            else:
                self.cell(ps_w - 40.0, 5.5, "", align="C")
            self.cell(20.0, 5.5, "", new_x="LMARGIN", new_y="NEXT")

    pdf = _PartyStatementPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(ps_left, MARGIN, ps_right)
    pdf.set_auto_page_break(auto=True, margin=BOTTOM_MARGIN)
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_font("Helvetica", "", 7.5)
    pdf.cell(ps_w, 4.5, f"Party: {party['party_name'][:48]}", new_x="LMARGIN", new_y="NEXT")
    date_range = f"From: {data['from_date'] or 'Start'}  To: {data['to_date'] or 'All'}"
    pdf.cell(ps_w, 4.5, date_range, new_x="LMARGIN", new_y="NEXT")
    def _rs(val) -> str:
        return str(round(float(val or 0)))

    pdf.set_font("Helvetica", "B", 7.5)
    pdf.cell(ps_w, 4.5, f"Opening Balance: {_rs(data['opening_balance'])}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    col_widths = [9.0, 14.0, 8.8, 18.2, 17.0, 17.0, 19.0]  # 103.0 mm
    headers = ["No.", "Date", "Type", "Remark", "Debit", "Credit", "Balance"]
    pdf.set_font("Helvetica", "B", 7.5)
    for w, h in zip(col_widths, headers):
        align = "C" if h in ("No.", "Type") else ("R" if h in ("Debit", "Credit", "Balance") else "L")
        pdf.cell(w, 6.0, h, border=1, align=align)
    pdf.ln()

    pdf.set_font("Helvetica", "", 7.5)
    for r in data["rows"]:
        t_label = "Pay" if r["type"] == "Payment" else ("Rec" if r["type"] == "Receipt" else ("Pur" if r["type"] == "Purchase" else r["type"][:8]))
        pdf.cell(col_widths[0], 5.5, r["ref_no"][:7], border=1, align="C")
        pdf.cell(col_widths[1], 5.5, _fmt_date(r["date"]), border=1, align="L")
        pdf.cell(col_widths[2], 5.5, t_label, border=1, align="C")
        pdf.cell(col_widths[3], 5.5, (r.get("remark") or "")[:14], border=1, align="L")
        dr_txt = "" if float(r["debit"] or 0) == 0 else _rs(r["debit"])
        cr_txt = "" if float(r["credit"] or 0) == 0 else _rs(r["credit"])
        pdf.cell(col_widths[4], 5.5, dr_txt, border=1, align="R")
        pdf.cell(col_widths[5], 5.5, cr_txt, border=1, align="R")
        pdf.cell(col_widths[6], 5.5, _rs(r["running_balance"]), border=1, align="R")
        pdf.ln()

    pdf.set_font("Helvetica", "B", 7.5)
    pdf.cell(col_widths[0] + col_widths[1] + col_widths[2] + col_widths[3], 6.5, "Closing Balance", border=1, align="R")
    pdf.set_font("Helvetica", "B", 8.0)
    pdf.cell(col_widths[4], 6.5, _rs(data["total_debit"]), border=1, align="R")
    pdf.cell(col_widths[5], 6.5, _rs(data["total_credit"]), border=1, align="R")
    pdf.set_font("Helvetica", "B", 10.0)
    pdf.cell(col_widths[6], 6.5, _rs(data["closing_balance"]), border=1, align="R")
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def _generate_tx_details_pdf(data: dict, title: str, filename_prefix: str) -> Path:
    """Generate a full A4 PDF for Sale Detail or Purchase Detail reports grouped by Party and Item."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / f"{filename_prefix}_{uuid.uuid4().hex[:8]}.pdf"
    pdf = _new_full_a4_pdf()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13.0)
    pdf.cell(0, 7, f"Kanak Traders - {title}", new_x="LMARGIN", new_y="NEXT", align="C")

    filters = []
    if data.get("bill_no"):
        filters.append(f"Bill No: {data['bill_no']}")
    if data.get("date_from"):
        filters.append(f"From: {_fmt_date(data['date_from'])}")
    if data.get("date_to"):
        filters.append(f"To: {_fmt_date(data['date_to'])}")
    if data.get("party_name"):
        filters.append(f"Party: {data['party_name']}")
    if data.get("item_name"):
        filters.append(f"Item: {data['item_name']}")
    if filters:
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(0, 5, " | ".join(filters), new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    is_sale = filename_prefix == "sale_details"
    col_widths = [22, 22, 42, 46, 18, 18, 22]
    headers = (
        ["SaleNo", "SaleDate", "SaleParty", "Item", "Qty", "Rate", "Item Amt"]
        if is_sale
        else ["PurNo", "PurDate", "PurParty", "Item", "Qty", "Rate", "Item Amt"]
    )
    aligns = ["L", "C", "L", "L", "R", "R", "R"]

    def _draw_table_header():
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_fill_color(238, 242, 247)
        pdf.set_text_color(0, 0, 0)
        for w, h, a in zip(col_widths, headers, aligns):
            pdf.cell(w, 6.0, h, border=1, align=a, fill=True)
        pdf.ln()

    _draw_table_header()

    # Group rows by party_name, then by item_name
    parties: dict[str, dict[str, list[dict]]] = {}
    for r in data.get("rows", []):
        p_name = str(r.get("party_name", ""))
        i_name = str(r.get("item_name", ""))
        parties.setdefault(p_name, {}).setdefault(i_name, []).append(r)

    grand_qty = 0.0
    grand_amt = 0.0

    for p_name, items_map in parties.items():
        party_qty = 0.0
        party_amt = 0.0
        for i_name, item_rows in items_map.items():
            item_qty = 0.0
            item_amt = 0.0
            for r in item_rows:
                if pdf.get_y() > 272:
                    pdf.add_page()
                    _draw_table_header()
                q_val = float(r.get("qty", 0) or 0)
                a_val = float(r.get("amount", 0) or 0)
                item_qty += q_val
                item_amt += a_val

                pdf.set_font("Helvetica", "", 8.0)
                pdf.set_text_color(0, 0, 0)
                vals = [
                    str(r.get("bill_no", ""))[:12],
                    _fmt_date(str(r.get("bill_date", ""))),
                    p_name[:24],
                    i_name[:26],
                    f"{q_val:.2f}",
                    str(r.get("rate", "0.00")),
                    f"{a_val:.2f}",
                ]
                for w, v, a in zip(col_widths, vals, aligns):
                    pdf.cell(w, 5.6, v, border=1, align=a)
                pdf.ln()

            party_qty += item_qty
            party_amt += item_amt

            if pdf.get_y() > 272:
                pdf.add_page()
                _draw_table_header()
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(0, 0, 180)
            pdf.cell(sum(col_widths[:4]), 5.8, f"Item Total {i_name}"[:58], border=1, align="R")
            pdf.cell(col_widths[4], 5.8, f"{item_qty:.2f}", border=1, align="R")
            pdf.cell(col_widths[5], 5.8, "", border=1, align="R")
            pdf.cell(col_widths[6], 5.8, f"{item_amt:.2f}", border=1, align="R")
            pdf.ln()

        grand_qty += party_qty
        grand_amt += party_amt

        if pdf.get_y() > 272:
            pdf.add_page()
            _draw_table_header()
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(180, 0, 0)
        pdf.cell(sum(col_widths[:4]), 6.0, f"Party Total {p_name}"[:58], border=1, align="R")
        pdf.cell(col_widths[4], 6.0, f"{party_qty:.2f}", border=1, align="R")
        pdf.cell(col_widths[5], 6.0, "", border=1, align="R")
        pdf.cell(col_widths[6], 6.0, f"{party_amt:.2f}", border=1, align="R")
        pdf.ln()

    if pdf.get_y() > 268:
        pdf.add_page()
        _draw_table_header()
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(0, 0, 0)
    pdf.set_fill_color(240, 243, 247)
    pdf.cell(sum(col_widths[:4]), 6.2, "Grand Total", border=1, align="R", fill=True)
    pdf.cell(col_widths[4], 6.2, f"{grand_qty:.2f}", border=1, align="R", fill=True)
    pdf.cell(col_widths[5], 6.2, "", border=1, align="R", fill=True)
    pdf.cell(col_widths[6], 6.2, f"{grand_amt:.2f}", border=1, align="R", fill=True)
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def generate_sale_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Sale Detail Report", "sale_details")


def generate_purchase_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Purchase Detail Report", "purchase_details")


def generate_all_party_balance_pdf(data: dict) -> Path:
    """Generate full A4 (210mm x 297mm) All Party Balance PDF."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / "All_Party_Balance.pdf"

    a4_usable_w = 190.0
    pdf = _new_full_a4_pdf()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(a4_usable_w, 8.0, "ALL PARTY BALANCE", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(3)

    col_widths = [14.0, 76.0, 25.0, 25.0, 25.0, 25.0]
    headers = ["S.No", "Party Name", "Op. Bal", "Sale + Pay", "Pur + Rec", "Balance"]
    pdf.set_fill_color(240, 243, 247)
    pdf.set_font("Helvetica", "B", 9.5)
    for w, h in zip(col_widths, headers):
        align = "C" if h == "S.No" else ("L" if h == "Party Name" else "R")
        pdf.cell(w, 7.0, h, border=1, align=align, fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 9)
    for r in data["rows"]:
        dr_tot = float(r["total_sale"]) + float(r["total_payment"])
        cr_tot = float(r["total_purchase"]) + float(r["total_receipt"])
        lines = pdf.multi_cell(col_widths[1], 5.0, r["party_name"], split_only=True) or [""]
        row_h = max(6.0, len(lines) * 5.0)
        if pdf.get_y() + row_h > 285.0:
            pdf.add_page()
        x0, y0 = pdf.get_x(), pdf.get_y()
        pdf.cell(col_widths[0], row_h, str(r["s_no"]), border=1, align="C")
        pdf.set_xy(x0 + col_widths[0], y0)
        pdf.multi_cell(col_widths[1], row_h / len(lines), "\n".join(lines), border=1, align="L")
        pdf.set_xy(x0 + col_widths[0] + col_widths[1], y0)
        pdf.cell(col_widths[2], row_h, r["opening_balance"], border=1, align="R")
        pdf.cell(col_widths[3], row_h, f"{dr_tot:.2f}", border=1, align="R")
        pdf.cell(col_widths[4], row_h, f"{cr_tot:.2f}", border=1, align="R")
        pdf.cell(col_widths[5], row_h, r["current_balance"], border=1, align="R")
        pdf.set_xy(x0, y0 + row_h)

    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_fill_color(240, 243, 247)
    pdf.cell(sum(col_widths[:-1]), 6.5, "Total Balance", border=1, align="R", fill=True)
    pdf.cell(col_widths[-1], 6.5, data["total_balance"], border=1, align="R", fill=True)
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def _generate_tx_details_pdf(data: dict, title: str, filename_prefix: str) -> Path:
    """Generate a full A4 PDF for Sale Detail or Purchase Detail reports grouped by Party and Item."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / f"{filename_prefix}_{uuid.uuid4().hex[:8]}.pdf"
    pdf = _new_full_a4_pdf()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13.0)
    pdf.cell(0, 7, f"Kanak Traders - {title}", new_x="LMARGIN", new_y="NEXT", align="C")

    filters = []
    if data.get("bill_no"):
        filters.append(f"Bill No: {data['bill_no']}")
    if data.get("date_from"):
        filters.append(f"From: {_fmt_date(data['date_from'])}")
    if data.get("date_to"):
        filters.append(f"To: {_fmt_date(data['date_to'])}")
    if data.get("party_name"):
        filters.append(f"Party: {data['party_name']}")
    if data.get("item_name"):
        filters.append(f"Item: {data['item_name']}")
    if filters:
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(0, 5, " | ".join(filters), new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    is_sale = filename_prefix == "sale_details"
    col_widths = [22, 22, 42, 46, 18, 18, 22]
    headers = (
        ["SaleNo", "SaleDate", "SaleParty", "Item", "Qty", "Rate", "Item Amt"]
        if is_sale
        else ["PurNo", "PurDate", "PurParty", "Item", "Qty", "Rate", "Item Amt"]
    )
    aligns = ["L", "C", "L", "L", "R", "R", "R"]

    def _draw_table_header():
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_fill_color(238, 242, 247)
        pdf.set_text_color(0, 0, 0)
        for w, h, a in zip(col_widths, headers, aligns):
            pdf.cell(w, 6.0, h, border=1, align=a, fill=True)
        pdf.ln()

    _draw_table_header()

    # Group rows by party_name, then by item_name
    parties: dict[str, dict[str, list[dict]]] = {}
    for r in data.get("rows", []):
        p_name = str(r.get("party_name", ""))
        i_name = str(r.get("item_name", ""))
        parties.setdefault(p_name, {}).setdefault(i_name, []).append(r)

    grand_qty = 0.0
    grand_amt = 0.0

    for p_name, items_map in parties.items():
        party_qty = 0.0
        party_amt = 0.0
        for i_name, item_rows in items_map.items():
            item_qty = 0.0
            item_amt = 0.0
            for r in item_rows:
                if pdf.get_y() > 272:
                    pdf.add_page()
                    _draw_table_header()
                q_val = float(r.get("qty", 0) or 0)
                a_val = float(r.get("amount", 0) or 0)
                item_qty += q_val
                item_amt += a_val

                pdf.set_font("Helvetica", "", 8.0)
                pdf.set_text_color(0, 0, 0)
                vals = [
                    str(r.get("bill_no", ""))[:12],
                    _fmt_date(str(r.get("bill_date", ""))),
                    p_name[:24],
                    i_name[:26],
                    f"{q_val:.2f}",
                    str(r.get("rate", "0.00")),
                    f"{a_val:.2f}",
                ]
                for w, v, a in zip(col_widths, vals, aligns):
                    pdf.cell(w, 5.6, v, border=1, align=a)
                pdf.ln()

            party_qty += item_qty
            party_amt += item_amt

            if pdf.get_y() > 272:
                pdf.add_page()
                _draw_table_header()
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(0, 0, 180)
            pdf.cell(sum(col_widths[:4]), 5.8, f"Item Total {i_name}"[:58], border=1, align="R")
            pdf.cell(col_widths[4], 5.8, f"{item_qty:.2f}", border=1, align="R")
            pdf.cell(col_widths[5], 5.8, "", border=1, align="R")
            pdf.cell(col_widths[6], 5.8, f"{item_amt:.2f}", border=1, align="R")
            pdf.ln()

        grand_qty += party_qty
        grand_amt += party_amt

        if pdf.get_y() > 272:
            pdf.add_page()
            _draw_table_header()
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(180, 0, 0)
        pdf.cell(sum(col_widths[:4]), 6.0, f"Party Total {p_name}"[:58], border=1, align="R")
        pdf.cell(col_widths[4], 6.0, f"{party_qty:.2f}", border=1, align="R")
        pdf.cell(col_widths[5], 6.0, "", border=1, align="R")
        pdf.cell(col_widths[6], 6.0, f"{party_amt:.2f}", border=1, align="R")
        pdf.ln()

    if pdf.get_y() > 268:
        pdf.add_page()
        _draw_table_header()
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(0, 0, 0)
    pdf.set_fill_color(240, 243, 247)
    pdf.cell(sum(col_widths[:4]), 6.2, "Grand Total", border=1, align="R", fill=True)
    pdf.cell(col_widths[4], 6.2, f"{grand_qty:.2f}", border=1, align="R", fill=True)
    pdf.cell(col_widths[5], 6.2, "", border=1, align="R", fill=True)
    pdf.cell(col_widths[6], 6.2, f"{grand_amt:.2f}", border=1, align="R", fill=True)
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def generate_sale_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Sale Detail Report", "sale_details")


def generate_purchase_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Purchase Detail Report", "purchase_details")


def generate_item_statement_pdf(data: dict) -> Path:
    """Generate 1/4th A4 Item Statement PDF."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    item = data["item"]
    filename = f"Item_Statement_{_safe_filename(item['item_name'])}.pdf"
    output_path = REPORTS_DIR / filename

    pdf = _new_quarter_a4_pdf()
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(USABLE_W, 5.5, "ITEM STATEMENT", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", "", 7.5)
    pdf.cell(USABLE_W, 4.5, f"Item: {item['item_name'][:48]}", new_x="LMARGIN", new_y="NEXT")
    date_range = f"From: {data['from_date'] or 'Start'}  To: {data['to_date'] or 'All'}"
    pdf.cell(USABLE_W, 4.5, date_range, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 7.5)
    pdf.cell(USABLE_W, 4.5, f"Opening Stock: {data['opening_stock']}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    col_widths = [15.0, 12.0, 14.0, 18.0, 10.0, 10.0, 10.0]
    headers = ["Date", "Type", "Bill No", "Party", "In", "Out", "Stock"]
    pdf.set_font("Helvetica", "B", 6)
    for w, h in zip(col_widths, headers):
        align = "R" if h in ("In", "Out", "Stock") else "L"
        pdf.cell(w, 4.5, h, border=1, align=align)
    pdf.ln()

    pdf.set_font("Helvetica", "", 6)
    for r in data["rows"]:
        pdf.cell(col_widths[0], 4.2, _fmt_date(r["date"]), border=1, align="L")
        pdf.cell(col_widths[1], 4.2, r["type"][:8], border=1, align="L")
        pdf.cell(col_widths[2], 4.2, r["bill_no"][:10], border=1, align="L")
        pdf.cell(col_widths[3], 4.2, r["party_name"][:13], border=1, align="L")
        pdf.cell(col_widths[4], 4.2, r["in_qty"], border=1, align="R")
        pdf.cell(col_widths[5], 4.2, r["out_qty"], border=1, align="R")
        pdf.cell(col_widths[6], 4.2, r["running_stock"], border=1, align="R")
        pdf.ln()

    pdf.set_font("Helvetica", "B", 6.5)
    pdf.cell(sum(col_widths[:4]), 4.8, "Closing Stock", border=1, align="R")
    pdf.cell(col_widths[4], 4.8, data["total_in"], border=1, align="R")
    pdf.cell(col_widths[5], 4.8, data["total_out"], border=1, align="R")
    pdf.cell(col_widths[6], 4.8, data["closing_stock"], border=1, align="R")
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def _generate_tx_details_pdf(data: dict, title: str, filename_prefix: str) -> Path:
    """Generate a full A4 PDF for Sale Detail or Purchase Detail reports grouped by Party and Item."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / f"{filename_prefix}_{uuid.uuid4().hex[:8]}.pdf"
    pdf = _new_full_a4_pdf()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13.0)
    pdf.cell(0, 7, f"Kanak Traders - {title}", new_x="LMARGIN", new_y="NEXT", align="C")

    filters = []
    if data.get("bill_no"):
        filters.append(f"Bill No: {data['bill_no']}")
    if data.get("date_from"):
        filters.append(f"From: {_fmt_date(data['date_from'])}")
    if data.get("date_to"):
        filters.append(f"To: {_fmt_date(data['date_to'])}")
    if data.get("party_name"):
        filters.append(f"Party: {data['party_name']}")
    if data.get("item_name"):
        filters.append(f"Item: {data['item_name']}")
    if filters:
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(0, 5, " | ".join(filters), new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    is_sale = filename_prefix == "sale_details"
    col_widths = [22, 22, 42, 46, 18, 18, 22]
    headers = (
        ["SaleNo", "SaleDate", "SaleParty", "Item", "Qty", "Rate", "Item Amt"]
        if is_sale
        else ["PurNo", "PurDate", "PurParty", "Item", "Qty", "Rate", "Item Amt"]
    )
    aligns = ["L", "C", "L", "L", "R", "R", "R"]

    def _draw_table_header():
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_fill_color(238, 242, 247)
        pdf.set_text_color(0, 0, 0)
        for w, h, a in zip(col_widths, headers, aligns):
            pdf.cell(w, 6.0, h, border=1, align=a, fill=True)
        pdf.ln()

    _draw_table_header()

    # Group rows by party_name, then by item_name
    parties: dict[str, dict[str, list[dict]]] = {}
    for r in data.get("rows", []):
        p_name = str(r.get("party_name", ""))
        i_name = str(r.get("item_name", ""))
        parties.setdefault(p_name, {}).setdefault(i_name, []).append(r)

    grand_qty = 0.0
    grand_amt = 0.0

    for p_name, items_map in parties.items():
        party_qty = 0.0
        party_amt = 0.0
        for i_name, item_rows in items_map.items():
            item_qty = 0.0
            item_amt = 0.0
            for r in item_rows:
                if pdf.get_y() > 272:
                    pdf.add_page()
                    _draw_table_header()
                q_val = float(r.get("qty", 0) or 0)
                a_val = float(r.get("amount", 0) or 0)
                item_qty += q_val
                item_amt += a_val

                pdf.set_font("Helvetica", "", 8.0)
                pdf.set_text_color(0, 0, 0)
                vals = [
                    str(r.get("bill_no", ""))[:12],
                    _fmt_date(str(r.get("bill_date", ""))),
                    p_name[:24],
                    i_name[:26],
                    f"{q_val:.2f}",
                    str(r.get("rate", "0.00")),
                    f"{a_val:.2f}",
                ]
                for w, v, a in zip(col_widths, vals, aligns):
                    pdf.cell(w, 5.6, v, border=1, align=a)
                pdf.ln()

            party_qty += item_qty
            party_amt += item_amt

            if pdf.get_y() > 272:
                pdf.add_page()
                _draw_table_header()
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(0, 0, 180)
            pdf.cell(sum(col_widths[:4]), 5.8, f"Item Total {i_name}"[:58], border=1, align="R")
            pdf.cell(col_widths[4], 5.8, f"{item_qty:.2f}", border=1, align="R")
            pdf.cell(col_widths[5], 5.8, "", border=1, align="R")
            pdf.cell(col_widths[6], 5.8, f"{item_amt:.2f}", border=1, align="R")
            pdf.ln()

        grand_qty += party_qty
        grand_amt += party_amt

        if pdf.get_y() > 272:
            pdf.add_page()
            _draw_table_header()
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(180, 0, 0)
        pdf.cell(sum(col_widths[:4]), 6.0, f"Party Total {p_name}"[:58], border=1, align="R")
        pdf.cell(col_widths[4], 6.0, f"{party_qty:.2f}", border=1, align="R")
        pdf.cell(col_widths[5], 6.0, "", border=1, align="R")
        pdf.cell(col_widths[6], 6.0, f"{party_amt:.2f}", border=1, align="R")
        pdf.ln()

    if pdf.get_y() > 268:
        pdf.add_page()
        _draw_table_header()
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(0, 0, 0)
    pdf.set_fill_color(240, 243, 247)
    pdf.cell(sum(col_widths[:4]), 6.2, "Grand Total", border=1, align="R", fill=True)
    pdf.cell(col_widths[4], 6.2, f"{grand_qty:.2f}", border=1, align="R", fill=True)
    pdf.cell(col_widths[5], 6.2, "", border=1, align="R", fill=True)
    pdf.cell(col_widths[6], 6.2, f"{grand_amt:.2f}", border=1, align="R", fill=True)
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def generate_sale_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Sale Detail Report", "sale_details")


def generate_purchase_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Purchase Detail Report", "purchase_details")


def generate_all_item_stock_pdf(data: dict) -> Path:
    """Generate full A4 (210mm x 297mm) All Item Stock PDF."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / "All_Item_Stock.pdf"

    a4_usable_w = 190.0
    pdf = _new_full_a4_pdf()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(a4_usable_w, 8.0, "ALL ITEM STOCK", new_x="LMARGIN", new_y="NEXT", align="C")
    cat_label = data.get("category_name") or "All Categories"
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(a4_usable_w, 6.0, f"Category: {cat_label}", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(3)

    col_widths = [14.0, 76.0, 25.0, 25.0, 25.0, 25.0]
    headers = ["S.No", "Item Name", "Opening Stock", "Purchased", "Sold", "Current Stock"]
    pdf.set_fill_color(240, 243, 247)
    pdf.set_font("Helvetica", "B", 9.5)
    for w, h in zip(col_widths, headers):
        align = "C" if h == "S.No" else ("L" if h == "Item Name" else "R")
        pdf.cell(w, 7.0, h, border=1, align=align, fill=True)
    pdf.ln()

    groups = data.get("groups") or []
    is_all = cat_label == "All Categories"

    if is_all and groups:
        for g in groups:
            sub = g["subtotal"]
            pdf.set_fill_color(235, 238, 242)
            pdf.set_font("Helvetica", "B", 9)
            pdf.cell(col_widths[0], 6.5, "", border=1, align="C", fill=True)
            pdf.cell(col_widths[1], 6.5, f"{g['category_name'][:40]} (Subtotal)", border=1, align="L", fill=True)
            pdf.cell(col_widths[2], 6.5, sub["opening_stock"], border=1, align="R", fill=True)
            pdf.cell(col_widths[3], 6.5, sub["purchased"], border=1, align="R", fill=True)
            pdf.cell(col_widths[4], 6.5, sub["sold"], border=1, align="R", fill=True)
            pdf.cell(col_widths[5], 6.5, sub["current_stock"], border=1, align="R", fill=True)
            pdf.ln()

            pdf.set_font("Helvetica", "", 9)
            for r in g["items"]:
                pdf.cell(col_widths[0], 6.0, str(r["s_no"]), border=1, align="C")
                pdf.cell(col_widths[1], 6.0, f"  {r['item_name'][:45]}", border=1, align="L")
                pdf.cell(col_widths[2], 6.0, r["opening_stock"], border=1, align="R")
                pdf.cell(col_widths[3], 6.0, r["total_purchased"], border=1, align="R")
                pdf.cell(col_widths[4], 6.0, r["total_sold"], border=1, align="R")
                pdf.cell(col_widths[5], 6.0, r["current_stock"], border=1, align="R")
                pdf.ln()

        gt = data.get("grand_total")
        if gt:
            pdf.set_fill_color(220, 225, 232)
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.cell(col_widths[0], 7.0, "", border=1, align="C", fill=True)
            pdf.cell(col_widths[1], 7.0, "Grand Total", border=1, align="L", fill=True)
            pdf.cell(col_widths[2], 7.0, gt["opening_stock"], border=1, align="R", fill=True)
            pdf.cell(col_widths[3], 7.0, gt["purchased"], border=1, align="R", fill=True)
            pdf.cell(col_widths[4], 7.0, gt["sold"], border=1, align="R", fill=True)
            pdf.cell(col_widths[5], 7.0, gt["current_stock"], border=1, align="R", fill=True)
            pdf.ln()
    else:
        pdf.set_font("Helvetica", "", 9)
        for r in data["rows"]:
            pdf.cell(col_widths[0], 6.0, str(r["s_no"]), border=1, align="C")
            pdf.cell(col_widths[1], 6.0, r["item_name"][:45], border=1, align="L")
            pdf.cell(col_widths[2], 6.0, r["opening_stock"], border=1, align="R")
            pdf.cell(col_widths[3], 6.0, r["total_purchased"], border=1, align="R")
            pdf.cell(col_widths[4], 6.0, r["total_sold"], border=1, align="R")
            pdf.cell(col_widths[5], 6.0, r["current_stock"], border=1, align="R")
            pdf.ln()
        if groups:
            g = groups[0]
            sub = g["subtotal"]
            pdf.set_fill_color(235, 238, 242)
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.cell(col_widths[0], 7.0, "", border=1, align="C", fill=True)
            pdf.cell(col_widths[1], 7.0, f"{g['category_name'][:40]} (Subtotal)", border=1, align="L", fill=True)
            pdf.cell(col_widths[2], 7.0, sub["opening_stock"], border=1, align="R", fill=True)
            pdf.cell(col_widths[3], 7.0, sub["purchased"], border=1, align="R", fill=True)
            pdf.cell(col_widths[4], 7.0, sub["sold"], border=1, align="R", fill=True)
            pdf.cell(col_widths[5], 7.0, sub["current_stock"], border=1, align="R", fill=True)
            pdf.ln()

    pdf.output(str(output_path))
    return output_path


def _generate_tx_details_pdf(data: dict, title: str, filename_prefix: str) -> Path:
    """Generate a full A4 PDF for Sale Detail or Purchase Detail reports grouped by Party and Item."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / f"{filename_prefix}_{uuid.uuid4().hex[:8]}.pdf"
    pdf = _new_full_a4_pdf()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13.0)
    pdf.cell(0, 7, f"Kanak Traders - {title}", new_x="LMARGIN", new_y="NEXT", align="C")

    filters = []
    if data.get("bill_no"):
        filters.append(f"Bill No: {data['bill_no']}")
    if data.get("date_from"):
        filters.append(f"From: {_fmt_date(data['date_from'])}")
    if data.get("date_to"):
        filters.append(f"To: {_fmt_date(data['date_to'])}")
    if data.get("party_name"):
        filters.append(f"Party: {data['party_name']}")
    if data.get("item_name"):
        filters.append(f"Item: {data['item_name']}")
    if filters:
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(0, 5, " | ".join(filters), new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    is_sale = filename_prefix == "sale_details"
    col_widths = [22, 22, 42, 46, 18, 18, 22]
    headers = (
        ["SaleNo", "SaleDate", "SaleParty", "Item", "Qty", "Rate", "Item Amt"]
        if is_sale
        else ["PurNo", "PurDate", "PurParty", "Item", "Qty", "Rate", "Item Amt"]
    )
    aligns = ["L", "C", "L", "L", "R", "R", "R"]

    def _draw_table_header():
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_fill_color(238, 242, 247)
        pdf.set_text_color(0, 0, 0)
        for w, h, a in zip(col_widths, headers, aligns):
            pdf.cell(w, 6.0, h, border=1, align=a, fill=True)
        pdf.ln()

    _draw_table_header()

    # Group rows by party_name, then by item_name
    parties: dict[str, dict[str, list[dict]]] = {}
    for r in data.get("rows", []):
        p_name = str(r.get("party_name", ""))
        i_name = str(r.get("item_name", ""))
        parties.setdefault(p_name, {}).setdefault(i_name, []).append(r)

    grand_qty = 0.0
    grand_amt = 0.0

    for p_name, items_map in parties.items():
        party_qty = 0.0
        party_amt = 0.0
        for i_name, item_rows in items_map.items():
            item_qty = 0.0
            item_amt = 0.0
            for r in item_rows:
                if pdf.get_y() > 272:
                    pdf.add_page()
                    _draw_table_header()
                q_val = float(r.get("qty", 0) or 0)
                a_val = float(r.get("amount", 0) or 0)
                item_qty += q_val
                item_amt += a_val

                pdf.set_font("Helvetica", "", 8.0)
                pdf.set_text_color(0, 0, 0)
                vals = [
                    str(r.get("bill_no", ""))[:12],
                    _fmt_date(str(r.get("bill_date", ""))),
                    p_name[:24],
                    i_name[:26],
                    f"{q_val:.2f}",
                    str(r.get("rate", "0.00")),
                    f"{a_val:.2f}",
                ]
                for w, v, a in zip(col_widths, vals, aligns):
                    pdf.cell(w, 5.6, v, border=1, align=a)
                pdf.ln()

            party_qty += item_qty
            party_amt += item_amt

            if pdf.get_y() > 272:
                pdf.add_page()
                _draw_table_header()
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(0, 0, 180)
            pdf.cell(sum(col_widths[:4]), 5.8, f"Item Total {i_name}"[:58], border=1, align="R")
            pdf.cell(col_widths[4], 5.8, f"{item_qty:.2f}", border=1, align="R")
            pdf.cell(col_widths[5], 5.8, "", border=1, align="R")
            pdf.cell(col_widths[6], 5.8, f"{item_amt:.2f}", border=1, align="R")
            pdf.ln()

        grand_qty += party_qty
        grand_amt += party_amt

        if pdf.get_y() > 272:
            pdf.add_page()
            _draw_table_header()
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(180, 0, 0)
        pdf.cell(sum(col_widths[:4]), 6.0, f"Party Total {p_name}"[:58], border=1, align="R")
        pdf.cell(col_widths[4], 6.0, f"{party_qty:.2f}", border=1, align="R")
        pdf.cell(col_widths[5], 6.0, "", border=1, align="R")
        pdf.cell(col_widths[6], 6.0, f"{party_amt:.2f}", border=1, align="R")
        pdf.ln()

    if pdf.get_y() > 268:
        pdf.add_page()
        _draw_table_header()
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(0, 0, 0)
    pdf.set_fill_color(240, 243, 247)
    pdf.cell(sum(col_widths[:4]), 6.2, "Grand Total", border=1, align="R", fill=True)
    pdf.cell(col_widths[4], 6.2, f"{grand_qty:.2f}", border=1, align="R", fill=True)
    pdf.cell(col_widths[5], 6.2, "", border=1, align="R", fill=True)
    pdf.cell(col_widths[6], 6.2, f"{grand_amt:.2f}", border=1, align="R", fill=True)
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def generate_sale_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Sale Detail Report", "sale_details")


def generate_purchase_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Purchase Detail Report", "purchase_details")


def generate_parties_by_city_pdf(data: dict) -> Path:
    """Generate full A4 (210mm x 297mm) Party by City PDF."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / "Parties_By_City.pdf"

    a4_usable_w = 190.0
    pdf = _new_full_a4_pdf()
    pdf.set_font("Helvetica", "B", 14)
    city_label = data.get("city") or "All Cities"
    pdf.cell(a4_usable_w, 8.0, f"PARTY BY CITY ({city_label})", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(3)

    col_widths = [12.0, 44.0, 44.0, 24.0, 20.0, 22.0, 24.0]
    headers = ["S.No", "Party Name", "Address", "City", "State", "Mobile", "Current Balance"]
    pdf.set_fill_color(240, 243, 247)
    pdf.set_font("Helvetica", "B", 8.5)
    for w, h in zip(col_widths, headers):
        align = "C" if h == "S.No" else ("R" if h == "Current Balance" else "L")
        pdf.cell(w, 7.0, h, border=1, align=align, fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 8.0)
    for r in data["rows"]:
        name_lines = pdf.multi_cell(col_widths[1], 4.5, r["party_name"], dry_run=True, output="LINES") or [""]
        addr_lines = pdf.multi_cell(col_widths[2], 4.5, r["address"], dry_run=True, output="LINES") or [""]
        max_lines = max(len(name_lines), len(addr_lines))
        row_h = max(6.0, max_lines * 4.5)
        if pdf.get_y() + row_h > 285.0:
            pdf.add_page()
        x0, y0 = pdf.get_x(), pdf.get_y()
        pdf.cell(col_widths[0], row_h, str(r["s_no"]), border=1, align="C")
        pdf.set_xy(x0 + col_widths[0], y0)
        pdf.multi_cell(col_widths[1], row_h / len(name_lines), "\n".join(name_lines), border=1, align="L")
        pdf.set_xy(x0 + col_widths[0] + col_widths[1], y0)
        pdf.multi_cell(col_widths[2], row_h / len(addr_lines), "\n".join(addr_lines), border=1, align="L")
        pdf.set_xy(x0 + col_widths[0] + col_widths[1] + col_widths[2], y0)
        pdf.cell(col_widths[3], row_h, r["city"][:16], border=1, align="L")
        pdf.cell(col_widths[4], row_h, r["state"][:14], border=1, align="L")
        pdf.cell(col_widths[5], row_h, r["mobile"][:15], border=1, align="L")
        pdf.cell(col_widths[6], row_h, r["current_balance"], border=1, align="R")
        pdf.set_xy(x0, y0 + row_h)

    pdf.set_font("Helvetica", "B", 9.0)
    pdf.set_fill_color(240, 243, 247)
    pdf.cell(sum(col_widths[:-1]), 6.5, "Total Balance", border=1, align="R", fill=True)
    pdf.cell(col_widths[-1], 6.5, data["total_balance"], border=1, align="R", fill=True)
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def _generate_tx_details_pdf(data: dict, title: str, filename_prefix: str) -> Path:
    """Generate a full A4 PDF for Sale Detail or Purchase Detail reports grouped by Party and Item."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = REPORTS_DIR / f"{filename_prefix}_{uuid.uuid4().hex[:8]}.pdf"
    pdf = _new_full_a4_pdf()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13.0)
    pdf.cell(0, 7, f"Kanak Traders - {title}", new_x="LMARGIN", new_y="NEXT", align="C")

    filters = []
    if data.get("bill_no"):
        filters.append(f"Bill No: {data['bill_no']}")
    if data.get("date_from"):
        filters.append(f"From: {_fmt_date(data['date_from'])}")
    if data.get("date_to"):
        filters.append(f"To: {_fmt_date(data['date_to'])}")
    if data.get("party_name"):
        filters.append(f"Party: {data['party_name']}")
    if data.get("item_name"):
        filters.append(f"Item: {data['item_name']}")
    if filters:
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(0, 5, " | ".join(filters), new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(2)

    is_sale = filename_prefix == "sale_details"
    col_widths = [22, 22, 42, 46, 18, 18, 22]
    headers = (
        ["SaleNo", "SaleDate", "SaleParty", "Item", "Qty", "Rate", "Item Amt"]
        if is_sale
        else ["PurNo", "PurDate", "PurParty", "Item", "Qty", "Rate", "Item Amt"]
    )
    aligns = ["L", "C", "L", "L", "R", "R", "R"]

    def _draw_table_header():
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_fill_color(238, 242, 247)
        pdf.set_text_color(0, 0, 0)
        for w, h, a in zip(col_widths, headers, aligns):
            pdf.cell(w, 6.0, h, border=1, align=a, fill=True)
        pdf.ln()

    _draw_table_header()

    # Group rows by party_name, then by item_name
    parties: dict[str, dict[str, list[dict]]] = {}
    for r in data.get("rows", []):
        p_name = str(r.get("party_name", ""))
        i_name = str(r.get("item_name", ""))
        parties.setdefault(p_name, {}).setdefault(i_name, []).append(r)

    grand_qty = 0.0
    grand_amt = 0.0

    for p_name, items_map in parties.items():
        party_qty = 0.0
        party_amt = 0.0
        for i_name, item_rows in items_map.items():
            item_qty = 0.0
            item_amt = 0.0
            for r in item_rows:
                if pdf.get_y() > 272:
                    pdf.add_page()
                    _draw_table_header()
                q_val = float(r.get("qty", 0) or 0)
                a_val = float(r.get("amount", 0) or 0)
                item_qty += q_val
                item_amt += a_val

                pdf.set_font("Helvetica", "", 8.0)
                pdf.set_text_color(0, 0, 0)
                vals = [
                    str(r.get("bill_no", ""))[:12],
                    _fmt_date(str(r.get("bill_date", ""))),
                    p_name[:24],
                    i_name[:26],
                    f"{q_val:.2f}",
                    str(r.get("rate", "0.00")),
                    f"{a_val:.2f}",
                ]
                for w, v, a in zip(col_widths, vals, aligns):
                    pdf.cell(w, 5.6, v, border=1, align=a)
                pdf.ln()

            party_qty += item_qty
            party_amt += item_amt

            if pdf.get_y() > 272:
                pdf.add_page()
                _draw_table_header()
            pdf.set_font("Helvetica", "B", 8.0)
            pdf.set_text_color(0, 0, 180)
            pdf.cell(sum(col_widths[:4]), 5.8, f"Item Total {i_name}"[:58], border=1, align="R")
            pdf.cell(col_widths[4], 5.8, f"{item_qty:.2f}", border=1, align="R")
            pdf.cell(col_widths[5], 5.8, "", border=1, align="R")
            pdf.cell(col_widths[6], 5.8, f"{item_amt:.2f}", border=1, align="R")
            pdf.ln()

        grand_qty += party_qty
        grand_amt += party_amt

        if pdf.get_y() > 272:
            pdf.add_page()
            _draw_table_header()
        pdf.set_font("Helvetica", "B", 8.0)
        pdf.set_text_color(180, 0, 0)
        pdf.cell(sum(col_widths[:4]), 6.0, f"Party Total {p_name}"[:58], border=1, align="R")
        pdf.cell(col_widths[4], 6.0, f"{party_qty:.2f}", border=1, align="R")
        pdf.cell(col_widths[5], 6.0, "", border=1, align="R")
        pdf.cell(col_widths[6], 6.0, f"{party_amt:.2f}", border=1, align="R")
        pdf.ln()

    if pdf.get_y() > 268:
        pdf.add_page()
        _draw_table_header()
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(0, 0, 0)
    pdf.set_fill_color(240, 243, 247)
    pdf.cell(sum(col_widths[:4]), 6.2, "Grand Total", border=1, align="R", fill=True)
    pdf.cell(col_widths[4], 6.2, f"{grand_qty:.2f}", border=1, align="R", fill=True)
    pdf.cell(col_widths[5], 6.2, "", border=1, align="R", fill=True)
    pdf.cell(col_widths[6], 6.2, f"{grand_amt:.2f}", border=1, align="R", fill=True)
    pdf.ln()

    pdf.output(str(output_path))
    return output_path


def generate_sale_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Sale Detail Report", "sale_details")


def generate_purchase_details_pdf(data: dict) -> Path:
    return _generate_tx_details_pdf(data, "Purchase Detail Report", "purchase_details")
