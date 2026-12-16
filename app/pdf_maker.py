from datetime import datetime
from pathlib import Path
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from app.schemas import QuoteSummary


def generate_quote_pdf(quote: QuoteSummary, output_dir: str = "output") -> str:
    """Render an A4 quotation/invoice PDF in clean English and rupee figures."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    file_path = out_path / f"{quote.quote_id}.pdf"

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Shop Header
    pdf.set_fill_color(62, 36, 21)
    pdf.rect(0, 0, 210, 32, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_xy(12, 7)
    pdf.cell(0, 8, "SRI SRINIVASA PLYWOOD, HARDWARE & ELECTRICALS", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(12)
    pdf.cell(
        0,
        6,
        "Main Road, Dondavaram, Andhra Pradesh  |  Plywood, Doors, Fasteners, Electricals & Paints",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    # Quote Metadata
    pdf.set_text_color(20, 20, 20)
    pdf.set_y(38)
    pdf.set_font("Helvetica", "B", 12)
    doc_label = "INVOICE" if quote.status in ("INVOICED", "PAID") else "ESTIMATE / QUOTATION"
    pdf.cell(100, 7, f"{doc_label}: {quote.quote_id}")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        7,
        f"Date: {datetime.now().strftime('%d-%b-%Y %I:%M %p')}",
        align="R",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    pdf.cell(100, 6, f"Customer: {quote.customer_name}")
    pdf.cell(
        0,
        6,
        f"Phone: {quote.customer_phone or 'N/A'}  |  Status: {quote.status}",
        align="R",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(4)

    # Itemized Table Header
    col_widths = [12, 74, 42, 28, 30]
    headers = ["#", "Item Description", "Size / Qty", "Rate (Rs.)", "Total (Rs.)"]
    pdf.set_fill_color(239, 228, 212)
    pdf.set_font("Helvetica", "B", 9.5)
    for width, title in zip(col_widths, headers):
        align = "R" if "Rs." in title else ("C" if title == "#" else "L")
        pdf.cell(width, 8, title, border=1, fill=True, align=align)
    pdf.ln()

    # Table Rows
    pdf.set_font("Helvetica", "", 9.5)
    for idx, line in enumerate(quote.lines, start=1):
        pdf.cell(col_widths[0], 8, str(idx), border=1, align="C")
        pdf.cell(col_widths[1], 8, line.item_name[:40], border=1)
        pdf.cell(col_widths[2], 8, line.dimensions_label[:24], border=1)
        pdf.cell(col_widths[3], 8, f"{line.unit_rate_inr:,.2f}", border=1, align="R")
        pdf.cell(col_widths[4], 8, f"{line.line_total_inr:,.2f}", border=1, align="R")
        pdf.ln()

    # Totals & Balance Summary
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.cell(156, 7, "Subtotal:", align="R")
    pdf.cell(30, 7, f"Rs. {quote.subtotal_inr:,.2f}", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("Helvetica", "", 10)
    pdf.cell(156, 7, "Advance Paid:", align="R")
    pdf.cell(30, 7, f"Rs. {quote.advance_paid_inr:,.2f}", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_fill_color(250, 244, 235)
    pdf.cell(156, 9, "Balance Due:", align="R")
    pdf.cell(
        30,
        9,
        f"Rs. {quote.balance_due_inr:,.2f}",
        border=1,
        fill=True,
        align="R",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    pdf.ln(8)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(
        0,
        5,
        "Thank you for visiting Sri Srinivasa Plywood, Hardware & Electricals, Dondavaram.",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    pdf.output(str(file_path))
    return f"/output/{quote.quote_id}.pdf"