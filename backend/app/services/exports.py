"""Phase 6: Multi-format Report Export Engine (CSV, XLSX, PDF)."""

import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


def _clean_str(val: Any) -> str:
    if val is None:
        return ""
    s = str(val).replace("₹", "INR ").replace("—", "-").replace("–", "-")
    return s.encode("latin-1", "replace").decode("latin-1")


def _extract_export_dataset(report_name: str, data: Dict[str, Any]) -> Tuple[str, str, List[Tuple[str, str]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Normalizes any report dict into:
    (title, period, columns[(key, label)], rows, summary_dict)
    """
    title = data.get("report_name", report_name.replace("_", " ").title())
    period = data.get("period", "All Time")

    if report_name == "gst_outward":
        cols = [
            ("invoice_number", "Invoice #"),
            ("invoice_date", "Date"),
            ("customer_name", "Customer"),
            ("customer_gstin", "GSTIN"),
            ("place_of_supply", "Place of Supply"),
            ("supply_type", "Supply Type"),
            ("hsn_code", "HSN"),
            ("taxable_value", "Taxable (INR)"),
            ("gst_rate", "GST %"),
            ("cgst", "CGST (INR)"),
            ("sgst", "SGST (INR)"),
            ("igst", "IGST (INR)"),
            ("invoice_total", "Total (INR)"),
            ("invoice_status", "Status"),
        ]
        return title, period, cols, data.get("items", []), data.get("summary", {})

    if report_name == "gst_inward":
        cols = [
            ("purchase_number", "Purchase #"),
            ("supplier_invoice_no", "Supplier Inv #"),
            ("purchase_date", "Date"),
            ("supplier_name", "Supplier"),
            ("supplier_gstin", "GSTIN"),
            ("supply_type", "Supply Type"),
            ("taxable_value", "Taxable (INR)"),
            ("input_cgst", "CGST (INR)"),
            ("input_sgst", "SGST (INR)"),
            ("input_igst", "IGST (INR)"),
            ("recorded_tax_amount", "Recorded Tax (INR)"),
            ("total_amount", "Total (INR)"),
        ]
        return title, period, cols, data.get("items", []), data.get("summary", {})

    if report_name == "gst_hsn":
        cols = [
            ("hsn_code", "HSN Code"),
            ("total_quantity", "Qty"),
            ("taxable_value", "Taxable (INR)"),
            ("cgst", "CGST (INR)"),
            ("sgst", "SGST (INR)"),
            ("igst", "IGST (INR)"),
            ("total_tax", "Total Tax (INR)"),
            ("total_value", "Total Value (INR)"),
        ]
        return title, period, cols, data.get("items", []), {"total_hsn_codes": data.get("total_count", 0)}

    if report_name == "gst_reconciliation":
        rows = [
            {"category": "Output GST (Sales)", "cgst": data["output_tax"]["cgst"], "sgst": data["output_tax"]["sgst"], "igst": data["output_tax"]["igst"], "total": data["output_tax"]["total"]},
            {"category": "Recorded Input Tax (Purchases)", "cgst": data["recorded_input_tax"]["cgst"], "sgst": data["recorded_input_tax"]["sgst"], "igst": data["recorded_input_tax"]["igst"], "total": data["recorded_input_tax"]["total"]},
            {"category": "Potential Net Tax Position", "cgst": "-", "sgst": "-", "igst": "-", "total": data["potential_net_tax_position"]},
        ]
        cols = [("category", "Tax Category"), ("cgst", "CGST (INR)"), ("sgst", "SGST (INR)"), ("igst", "IGST (INR)"), ("total", "Total (INR)")]
        return title, period, cols, rows, {"potential_net_tax_position": data["potential_net_tax_position"]}

    if report_name == "sales_register":
        cols = [
            ("invoice_number", "Invoice #"),
            ("invoice_date", "Date"),
            ("order_number", "Order #"),
            ("customer_name", "Customer"),
            ("salesman", "Salesman"),
            ("product_name", "Product"),
            ("hsn_code", "HSN"),
            ("quantity", "Qty"),
            ("unit_selling_price", "Rate (INR)"),
            ("taxable_amount", "Taxable (INR)"),
            ("cgst", "CGST (INR)"),
            ("sgst", "SGST (INR)"),
            ("igst", "IGST (INR)"),
            ("invoice_total", "Inv Total (INR)"),
            ("paid_amount", "Paid (INR)"),
            ("outstanding_amount", "Outstanding (INR)"),
            ("invoice_status", "Status"),
        ]
        return title, period, cols, data.get("items", []), data.get("totals", {})

    if report_name == "purchase_register":
        cols = [
            ("purchase_number", "PO #"),
            ("supplier_invoice_no", "Supplier Inv #"),
            ("supplier_name", "Supplier"),
            ("purchase_date", "Date"),
            ("item_name", "Item"),
            ("quantity", "Qty"),
            ("unit", "Unit"),
            ("unit_price", "Unit Price (INR)"),
            ("taxable_value", "Taxable (INR)"),
            ("cgst", "CGST (INR)"),
            ("sgst", "SGST (INR)"),
            ("igst", "IGST (INR)"),
            ("total_purchase_value", "Total (INR)"),
        ]
        return title, period, cols, data.get("items", []), data.get("totals", {})

    if report_name == "inventory_summary":
        cols = [
            ("item_code", "Code"),
            ("item_name", "Item Name"),
            ("category", "Category"),
            ("unit", "Unit"),
            ("opening_quantity", "Opening"),
            ("total_inward", "Inward"),
            ("total_outward", "Outward"),
            ("adjustments", "Adjustments"),
            ("closing_quantity", "Closing"),
            ("avg_unit_cost", "Avg Cost (INR)"),
            ("stock_value", "Stock Value (INR)"),
        ]
        return title, period, cols, data.get("items", []), {"total_stock_value": data.get("total_stock_value", 0)}

    if report_name == "inventory_ledger":
        cols = [
            ("date", "Date"),
            ("reference_number", "Reference #"),
            ("transaction_type", "Type"),
            ("source_document", "Source"),
            ("item_name", "Item"),
            ("inward_quantity", "Inward"),
            ("outward_quantity", "Outward"),
            ("running_balance", "Balance"),
            ("unit_cost", "Unit Cost (INR)"),
            ("transaction_value", "Value (INR)"),
            ("created_by", "Created By"),
        ]
        return title, period, cols, data.get("items", []), {"total_entries": data.get("total_count", 0)}

    if report_name == "inventory_valuation":
        cols = [
            ("item_code", "Code"),
            ("item_name", "Item Name"),
            ("category", "Category"),
            ("unit", "Unit"),
            ("quantity_on_hand", "Qty on Hand"),
            ("avg_unit_cost", "Avg Unit Cost (INR)"),
            ("total_valuation", "Total Valuation (INR)"),
        ]
        return title, period, cols, data.get("items", []), {"total_valuation": data.get("total_valuation", 0)}

    if report_name == "inventory_reconciliation":
        cols = [
            ("item_code", "Code"),
            ("item_name", "Item Name"),
            ("unit", "Unit"),
            ("ledger_closing_balance", "Ledger Balance"),
            ("stored_stock_balance", "Stored Balance"),
            ("discrepancy", "Discrepancy"),
            ("status", "Status"),
        ]
        return title, period, cols, data.get("items", []), {"is_fully_reconciled": data.get("is_fully_reconciled"), "discrepancy_count": data.get("discrepancy_count")}

    if report_name == "production_summary":
        cols = [
            ("work_order_number", "WO #"),
            ("product_name", "Product"),
            ("production_date", "Date"),
            ("status", "Status"),
            ("planned_output", "Planned"),
            ("good_output", "Good Output"),
            ("rejected_quantity", "Rejected"),
            ("damaged_packaging", "Dmg Pkg"),
            ("total_cost", "Total Cost (INR)"),
            ("cost_per_packet", "Cost/Pkt (INR)"),
        ]
        return title, period, cols, data.get("run_register", []), data.get("kpis", {})

    if report_name == "production_variance":
        cols = [
            ("work_order_number", "WO #"),
            ("product_name", "Product"),
            ("variance_type", "Variance Type"),
            ("item_name", "Item"),
            ("planned_quantity", "Planned"),
            ("actual_quantity", "Actual"),
            ("quantity_variance", "Var Qty"),
            ("percentage_variance", "Var %"),
            ("status", "Status"),
        ]
        return title, period, cols, data.get("variances", []), data.get("kpis", {})

    if report_name == "receivables_ageing":
        cols = [
            ("invoice_number", "Invoice #"),
            ("customer_name", "Customer"),
            ("due_date", "Due Date"),
            ("days_overdue", "Days Overdue"),
            ("bucket", "Ageing Bucket"),
            ("invoice_total", "Invoice Total (INR)"),
            ("paid_amount", "Paid (INR)"),
            ("outstanding_amount", "Outstanding (INR)"),
        ]
        rows = [
            {
                **inv,
                "invoice_total": float(inv["invoice_total"]),
                "paid_amount": float(inv["paid_amount"]),
                "outstanding_amount": float(inv["outstanding_amount"]),
                "due_date": inv["due_date"].isoformat() if hasattr(inv["due_date"], "isoformat") else str(inv["due_date"]),
            }
            for inv in data.get("invoice_ageing", [])
        ]
        return "Accounts Receivable Ageing Report", "As of Today", cols, rows, {"total_outstanding": float(data.get("overall_summary", {}).get("total_outstanding", 0))}

    if report_name == "receivables_collections":
        cols = [
            ("receipt_number", "Receipt #"),
            ("payment_date", "Date"),
            ("customer_name", "Customer"),
            ("payment_method", "Method"),
            ("transaction_reference", "Reference"),
            ("amount_received", "Received (INR)"),
            ("allocated_amount", "Allocated (INR)"),
            ("unallocated_amount", "Advance (INR)"),
        ]
        return title, period, cols, data.get("payments", []), data.get("summary", {})

    if report_name == "financial_summary":
        rows = [
            {"section": "Revenue", "metric": "Gross Invoiced Sales", "amount": data["revenue_summary"]["gross_invoiced_sales"]},
            {"section": "Revenue", "metric": "Discounts", "amount": data["revenue_summary"]["discounts"]},
            {"section": "Revenue", "metric": "Net Sales Before GST", "amount": data["revenue_summary"]["net_sales_before_gst"]},
            {"section": "Revenue", "metric": "Output GST", "amount": data["revenue_summary"]["output_gst"]},
            {"section": "Collections", "metric": "Total Payments Received", "amount": data["collection_summary"]["total_payments_received"]},
            {"section": "Collections", "metric": "Unallocated Advances", "amount": data["collection_summary"]["unallocated_advances"]},
            {"section": "Collections", "metric": "Outstanding Receivables", "amount": data["collection_summary"]["outstanding_receivables"]},
            {"section": "Production Cost", "metric": "Raw Material Cost", "amount": data["production_cost_summary"]["raw_material_cost"]},
            {"section": "Production Cost", "metric": "Packaging Cost", "amount": data["production_cost_summary"]["packaging_cost"]},
            {"section": "Production Cost", "metric": "Labour Cost", "amount": data["production_cost_summary"]["labour_cost"]},
            {"section": "Production Cost", "metric": "Utilities Cost", "amount": data["production_cost_summary"]["utilities_cost"]},
            {"section": "Production Cost", "metric": "Total Recorded Production Cost", "amount": data["production_cost_summary"]["total_recorded_production_cost"]},
            {"section": "Profitability", "metric": "Estimated Gross Contribution", "amount": data["profitability_overview"]["estimated_gross_contribution"]},
        ]
        cols = [("section", "Section"), ("metric", "Financial Metric"), ("amount", "Amount (INR)")]
        return title, period, cols, rows, data.get("profitability_overview", {})

    if report_name == "audit_logs":
        cols = [
            ("timestamp", "Timestamp"),
            ("user_name", "User"),
            ("role", "Role"),
            ("action", "Action"),
            ("module", "Module"),
            ("source_record", "Record ID"),
            ("action_result", "Result"),
            ("details", "Details"),
        ]
        return title, period, cols, data.get("items", []), {"total_records": data.get("total_count", 0)}

    raise ValueError(f"Unsupported report export: {report_name}")


def export_report_csv(report_name: str, data: Dict[str, Any]) -> bytes:
    title, period, cols, rows, _ = _extract_export_dataset(report_name, data)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([f"FOODFLOW ERP - {title}"])
    writer.writerow([f"Period: {period}", f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"])
    writer.writerow([])
    writer.writerow([label for _, label in cols])
    for row in rows:
        writer.writerow([row.get(k, "") for k, _ in cols])
    return buf.getvalue().encode("utf-8-sig")


def export_report_xlsx(report_name: str, data: Dict[str, Any], filters_desc: str = "") -> bytes:
    title, period, cols, rows, summary = _extract_export_dataset(report_name, data)
    wb = Workbook()

    # Summary Sheet
    ws_sum = wb.active
    ws_sum.title = "Summary"
    header_fill = PatternFill(start_color="0F766E", end_color="0F766E", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=14, bold=True, color="0F766E")
    bold_font = Font(name="Calibri", size=10, bold=True)
    thin_border = Border(
        left=Side(style="thin", color="E2E8F0"),
        right=Side(style="thin", color="E2E8F0"),
        top=Side(style="thin", color="E2E8F0"),
        bottom=Side(style="thin", color="E2E8F0"),
    )

    ws_sum["A1"] = f"FOODFLOW ERP — {title}"
    ws_sum["A1"].font = title_font
    ws_sum["A2"] = f"Reporting Period: {period}"
    ws_sum["A3"] = f"Generated At: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
    ws_sum["A4"] = f"Applied Filters: {filters_desc or 'None'}"

    ws_sum["A6"] = "Summary Metric"
    ws_sum["B6"] = "Value"
    ws_sum["A6"].fill = header_fill
    ws_sum["A6"].font = header_font
    ws_sum["B6"].fill = header_fill
    ws_sum["B6"].font = header_font

    r_idx = 7
    for k, v in summary.items():
        ws_sum.cell(row=r_idx, column=1, value=str(k).replace("_", " ").title()).font = bold_font
        c = ws_sum.cell(row=r_idx, column=2, value=v if not isinstance(v, (dict, list)) else str(v))
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            c.number_format = "#,##0.00"
        r_idx += 1

    ws_sum.column_dimensions["A"].width = 34
    ws_sum.column_dimensions["B"].width = 28

    # Data Sheet
    ws_data = wb.create_sheet(title="Report Data")
    for c_idx, (_, label) in enumerate(cols, start=1):
        cell = ws_data.cell(row=1, column=c_idx, value=label)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    numeric_keys = {k for k, label in cols if "(INR)" in label or k in {"quantity", "total_quantity", "opening_quantity", "total_inward", "total_outward", "adjustments", "closing_quantity", "inward_quantity", "outward_quantity", "running_balance", "quantity_on_hand", "planned_output", "good_output", "rejected_quantity", "damaged_packaging", "planned_quantity", "actual_quantity", "quantity_variance", "percentage_variance", "gst_rate"}}

    for r_i, row in enumerate(rows, start=2):
        for c_i, (k, label) in enumerate(cols, start=1):
            val = row.get(k, "")
            if isinstance(val, str) and ("T" in val and len(val) >= 10) and k.endswith("date"):
                val = val[:10]
            cell = ws_data.cell(row=r_i, column=c_i, value=val)
            cell.border = thin_border
            if k in numeric_keys and isinstance(val, (int, float)):
                cell.number_format = "#,##0.00"
                cell.alignment = Alignment(horizontal="right")

    # Totals row for numeric INR columns
    if rows:
        tot_row = len(rows) + 2
        ws_data.cell(row=tot_row, column=1, value="TOTAL").font = bold_font
        for c_i, (k, label) in enumerate(cols, start=1):
            if "(INR)" in label:
                col_letter = get_column_letter(c_i)
                cell = ws_data.cell(row=tot_row, column=c_i, value=f"=SUM({col_letter}2:{col_letter}{tot_row - 1})")
                cell.font = bold_font
                cell.number_format = "#,##0.00"
                cell.border = thin_border

        ws_data.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(rows) + 1}"

    for c_i, (_, label) in enumerate(cols, start=1):
        max_len = max([len(label)] + [len(str(r.get(cols[c_i - 1][0], ""))) for r in rows[:50]])
        ws_data.column_dimensions[get_column_letter(c_i)].width = min(40, max(12, max_len + 4))

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


class _ReportPDF(FPDF):
    def __init__(self, title: str, period: str, filters_desc: str):
        super().__init__(orientation="L", unit="mm", format="A4")
        self.report_title = title
        self.period = period
        self.filters_desc = filters_desc
        self.alias_nb_pages()

    def header(self):
        self.set_fill_color(15, 118, 110)
        self.rect(0, 0, 297, 18, "F")
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 13)
        self.set_xy(10, 4)
        self.cell(180, 6, _clean_str(f"FOODFLOW ERP  |  {self.report_title}"), new_x=XPos.RIGHT, new_y=YPos.TOP)
        self.set_font("Helvetica", "", 8)
        self.cell(97, 6, _clean_str(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_xy(10, 11)
        self.cell(277, 5, _clean_str(f"Period: {self.period}   |   Filters: {self.filters_desc or 'None'}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(15, 23, 42)
        self.ln(4)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(0, 8, f"FOODFLOW Packaged Foods Pvt Ltd  |  Page {self.page_no()} of {{nb}}", align="C")


def export_report_pdf(report_name: str, data: Dict[str, Any], filters_desc: str = "") -> bytes:
    title, period, cols, rows, summary = _extract_export_dataset(report_name, data)
    pdf = _ReportPDF(title, period, filters_desc)
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()

    # Summary strip
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(241, 245, 249)
    sum_text = "   |   ".join([f"{str(k).replace('_', ' ').title()}: {v}" for k, v in list(summary.items())[:5] if not isinstance(v, (dict, list))])
    if sum_text:
        pdf.cell(277, 7, _clean_str(sum_text), border=1, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(3)

    # Calculate column widths across 277mm printable width
    usable_w = 277.0
    display_cols = cols[:12]  # cap columns for readable landscape PDF
    col_w = usable_w / max(1, len(display_cols))

    # Table Header
    pdf.set_fill_color(15, 118, 110)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 7.5)
    for _, label in display_cols:
        pdf.cell(col_w, 6.5, _clean_str(label[:20]), border=1, fill=True, align="C")
    pdf.ln()

    # Table Rows
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "", 7)
    for idx, row in enumerate(rows[:500]):
        if idx % 2 == 1:
            pdf.set_fill_color(248, 250, 252)
            fill = True
        else:
            fill = False
        for k, label in display_cols:
            val = row.get(k, "")
            if isinstance(val, float):
                txt = f"{val:,.2f}"
                align = "R"
            else:
                txt = str(val or "")[:24]
                if "T" in txt and len(txt) >= 10 and k.endswith("date"):
                    txt = txt[:10]
                align = "L"
            pdf.cell(col_w, 5.5, _clean_str(txt), border=1, fill=fill, align=align)
        pdf.ln()

    return bytes(pdf.output())
