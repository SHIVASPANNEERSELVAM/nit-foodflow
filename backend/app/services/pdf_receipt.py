"""Official Payment Receipt PDF Generator using fpdf2 for FOODFLOW ERP."""

from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List
from fpdf import FPDF
from fpdf.enums import XPos, YPos

from app.services.gst import SELLER_NAME, SELLER_GSTIN, SELLER_ADDRESS, SELLER_STATE, SELLER_STATE_CODE, number_to_words_inr

RECEIPT_DIR = Path(__file__).resolve().parent.parent.parent / "invoices" / "receipts"
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)


class PaymentReceiptPDF(FPDF):
    def __init__(self):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.set_auto_page_break(auto=True, margin=15)

    def header(self):
        pass

    def footer(self):
        self.set_y(-15)
        self.set_font("helvetica", "I", 8)
        self.set_text_color(128, 128, 128)
        self.cell(
            0,
            10,
            f"Page {self.page_no()} | Official Money Receipt - FOODFLOW ERP Accounting Engine",
            align="C",
            new_x=XPos.RIGHT,
            new_y=YPos.TOP,
        )


def _clean_str(text: Any) -> str:
    """Sanitizes text to prevent latin-1 encoding errors with standard PDF fonts."""
    if text is None:
        return ""
    s = str(text).replace("₹", "INR ").replace("—", "-").replace("–", "-")
    return s.encode("latin-1", errors="replace").decode("latin-1")


def generate_receipt_pdf(receipt_data: Dict[str, Any]) -> str:
    """
    Generates a professional Payment Receipt PDF.
    Returns the absolute file path to the generated PDF.
    """
    pdf = PaymentReceiptPDF()
    pdf.add_page()
    pdf.set_margins(12, 12, 12)

    # 1. Company Brand & Title Bar
    pdf.set_fill_color(15, 118, 110)  # Emerald #0f766e
    pdf.rect(12, 12, 186, 22, "F")

    pdf.set_xy(16, 14)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("helvetica", "B", 15)
    pdf.cell(100, 7, _clean_str(SELLER_NAME), new_x=XPos.RIGHT, new_y=YPos.TOP)

    pdf.set_font("helvetica", "B", 13)
    pdf.cell(75, 7, "PAYMENT RECEIPT", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_xy(16, 21)
    pdf.set_font("helvetica", "", 8.5)
    pdf.cell(
        100,
        5,
        _clean_str(f"{SELLER_ADDRESS} | GSTIN: {SELLER_GSTIN} (State: {SELLER_STATE} - {SELLER_STATE_CODE})"),
        new_x=XPos.RIGHT,
        new_y=YPos.TOP,
    )
    pdf.cell(75, 5, "(Customer Copy)", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_text_color(30, 41, 59)  # Slate 800
    pdf.set_y(38)

    # 2. Receipt Details & Customer Info
    y_start = 38
    # Left box: Received From
    pdf.set_fill_color(248, 250, 252)
    pdf.rect(12, y_start, 98, 38, "F")
    pdf.rect(12, y_start, 98, 38, "D")

    pdf.set_xy(15, y_start + 3)
    pdf.set_font("helvetica", "B", 9)
    pdf.set_text_color(15, 118, 110)
    pdf.cell(90, 4.5, "RECEIVED FROM (CUSTOMER):", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_text_color(15, 23, 42)
    pdf.set_font("helvetica", "B", 10.5)
    pdf.set_x(15)
    pdf.cell(90, 5, _clean_str(receipt_data.get("customer_name", "Valued Customer")), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("helvetica", "", 8.5)
    gstin = receipt_data.get("customer_gstin") or "Unregistered / Consumer"
    pdf.set_x(15)
    pdf.cell(90, 4.2, _clean_str(f"GSTIN: {gstin}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    addr = receipt_data.get("customer_address") or "Coimbatore, Tamil Nadu"
    pdf.set_x(15)
    pdf.cell(90, 4.2, _clean_str(f"Address: {addr[:45]}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    phone = receipt_data.get("customer_phone") or ""
    if phone:
        pdf.set_x(15)
        pdf.cell(90, 4.2, _clean_str(f"Contact: {phone}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Right box: Receipt Metadata
    pdf.set_fill_color(248, 250, 252)
    pdf.rect(114, y_start, 84, 38, "F")
    pdf.rect(114, y_start, 84, 38, "D")

    pdf.set_xy(117, y_start + 3)
    pdf.set_font("helvetica", "B", 9)
    pdf.set_text_color(15, 118, 110)
    pdf.cell(78, 4.5, "RECEIPT DETAILS:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    receipt_meta = [
        ("Receipt No:", _clean_str(receipt_data.get("receipt_number", ""))),
        ("Payment Date:", _clean_str(receipt_data.get("payment_date", ""))),
        ("Payment Method:", _clean_str(receipt_data.get("payment_method", "Bank Transfer")).upper()),
        ("Reference / UTR:", _clean_str(receipt_data.get("transaction_reference", "N/A"))),
        ("Status:", _clean_str(receipt_data.get("status", "POSTED")).upper()),
    ]

    for label, val in receipt_meta:
        pdf.set_x(117)
        pdf.set_font("helvetica", "B", 8)
        pdf.set_text_color(71, 85, 105)
        pdf.cell(32, 4.2, label, new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.set_font("helvetica", "B", 8)
        if label == "Status:":
            pdf.set_text_color(5, 150, 105)
        else:
            pdf.set_text_color(15, 23, 42)
        pdf.cell(46, 4.2, val, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # 3. Highlight Amount Received Banner
    pdf.set_y(80)
    pdf.set_fill_color(240, 253, 250)  # Light mint
    pdf.rect(12, 80, 186, 16, "F")
    pdf.set_draw_color(153, 246, 228)
    pdf.rect(12, 80, 186, 16, "D")

    pdf.set_xy(16, 82)
    pdf.set_font("helvetica", "B", 9)
    pdf.set_text_color(15, 118, 110)
    pdf.cell(100, 5, "TOTAL AMOUNT RECEIVED:", new_x=XPos.RIGHT, new_y=YPos.TOP)

    amount = Decimal(str(receipt_data.get("amount_received", "0.00")))
    pdf.set_font("helvetica", "B", 14)
    pdf.set_text_color(4, 120, 87)
    pdf.cell(75, 5, f"INR {amount:,.2f}", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    words = _clean_str(receipt_data.get("amount_in_words") or number_to_words_inr(amount))
    pdf.set_xy(16, 88)
    pdf.set_font("helvetica", "I", 8.5)
    pdf.set_text_color(51, 65, 85)
    pdf.cell(178, 5, f"({words})", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # 4. Allocations Table
    pdf.set_y(102)
    pdf.set_font("helvetica", "B", 10)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(186, 6, "INVOICE ALLOCATION BREAKDOWN", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Table Header
    pdf.set_fill_color(241, 245, 249)
    pdf.set_text_color(51, 65, 85)
    pdf.set_font("helvetica", "B", 8)
    pdf.set_draw_color(226, 232, 240)

    pdf.cell(10, 7, "#", border=1, fill=True, align="C", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(48, 7, "Invoice Number", border=1, fill=True, align="L", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(28, 7, "Invoice Date", border=1, fill=True, align="C", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(32, 7, "Invoice Total", border=1, fill=True, align="R", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(34, 7, "Amount Allocated", border=1, fill=True, align="R", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(34, 7, "Balance Due", border=1, fill=True, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("helvetica", "", 8)
    pdf.set_text_color(15, 23, 42)

    allocations: List[Dict[str, Any]] = receipt_data.get("allocations", [])
    total_allocated = Decimal("0.00")

    if not allocations:
        pdf.cell(
            186,
            8,
            "No direct invoice allocations. Entire amount credited as Unallocated Customer Advance.",
            border=1,
            align="C",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
    else:
        for idx, alloc in enumerate(allocations, 1):
            alloc_amt = Decimal(str(alloc.get("allocated_amount", "0.00")))
            inv_total = Decimal(str(alloc.get("invoice_total", "0.00")))
            rem_due = Decimal(str(alloc.get("remaining_outstanding", "0.00")))
            total_allocated += alloc_amt

            pdf.cell(10, 6.5, str(idx), border=1, align="C", new_x=XPos.RIGHT, new_y=YPos.TOP)
            pdf.cell(48, 6.5, _clean_str(alloc.get("invoice_number", "INV-N/A")), border=1, align="L", new_x=XPos.RIGHT, new_y=YPos.TOP)
            pdf.cell(28, 6.5, _clean_str(alloc.get("invoice_date", "-")), border=1, align="C", new_x=XPos.RIGHT, new_y=YPos.TOP)
            pdf.cell(32, 6.5, f"INR {inv_total:,.2f}", border=1, align="R", new_x=XPos.RIGHT, new_y=YPos.TOP)
            pdf.cell(34, 6.5, f"INR {alloc_amt:,.2f}", border=1, align="R", new_x=XPos.RIGHT, new_y=YPos.TOP)
            pdf.cell(34, 6.5, f"INR {rem_due:,.2f}", border=1, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Summary Row
    unallocated_advance = amount - total_allocated
    if unallocated_advance < Decimal("0.00"):
        unallocated_advance = Decimal("0.00")

    pdf.set_font("helvetica", "B", 8)
    pdf.set_fill_color(248, 250, 252)
    pdf.cell(118, 6.5, "TOTAL ALLOCATED TOWARDS INVOICES", border=1, fill=True, align="R", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(34, 6.5, f"INR {total_allocated:,.2f}", border=1, fill=True, align="R", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(34, 6.5, "", border=1, fill=True, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if unallocated_advance > Decimal("0.00"):
        pdf.set_font("helvetica", "B", 8)
        pdf.set_fill_color(255, 251, 235)  # Light amber
        pdf.cell(118, 6.5, "UNALLOCATED CUSTOMER ADVANCE BALANCE", border=1, fill=True, align="R", new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.cell(34, 6.5, f"INR {unallocated_advance:,.2f}", border=1, fill=True, align="R", new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.cell(34, 6.5, "(Advance)", border=1, fill=True, align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # 5. Bank and Notes Footer
    pdf.set_y(pdf.get_y() + 8)
    notes = _clean_str(receipt_data.get("notes") or "Thank you for your prompt business payment.")
    bank = _clean_str(receipt_data.get("bank_details") or "State Bank of India | A/C: 39820019482 | IFSC: SBIN0001234")

    pdf.set_font("helvetica", "B", 8)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(100, 4, "Deposit Bank Details:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("helvetica", "", 8)
    pdf.cell(100, 4, bank, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("helvetica", "B", 8)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(100, 4, "Notes & Remarks:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("helvetica", "", 8)
    pdf.cell(100, 4, notes, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Signature Block
    pdf.set_xy(125, pdf.get_y() - 10)
    pdf.set_font("helvetica", "B", 8)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(65, 4, _clean_str(f"For {SELLER_NAME}"), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_xy(125, pdf.get_y() + 12)
    pdf.set_font("helvetica", "I", 8)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(65, 4, "Authorized Signatory / Accounts Desk", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Save PDF
    receipt_no = str(receipt_data.get("receipt_number", "REC-TEMP")).replace("/", "-")
    filename = f"{receipt_no}.pdf"
    file_path = RECEIPT_DIR / filename
    pdf.output(str(file_path))
    return str(file_path)
