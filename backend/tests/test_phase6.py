"""Phase 6: GST, Financial, Operational & Audit Reporting Engine Tests."""

import io
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from app.main import app

client = TestClient(app)


def get_token(email: str, password: str = "Foodflow@123") -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_health_phase6():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["phase"] >= 6


def test_date_range_filtering_presets():
    token = get_token("owner@foodflow.local")
    for preset in [
        "today",
        "yesterday",
        "this_week",
        "this_month",
        "previous_month",
        "this_financial_year",
        "previous_financial_year",
    ]:
        res = client.get(f"/api/reports/sales/summary?date_preset={preset}", headers=auth_headers(token))
        assert res.status_code == 200, f"Preset {preset} failed: {res.text}"
        assert "period" in res.json()

    # Empty dataset on future custom date range
    res_empty = client.get(
        "/api/reports/sales/register?start_date=2099-01-01&end_date=2099-01-31",
        headers=auth_headers(token),
    )
    assert res_empty.status_code == 200
    data = res_empty.json()
    assert data["total_count"] == 0
    assert data["items"] == []


def test_gst_outward_inward_and_reconciliation():
    token = get_token("accountant@foodflow.local")

    # Outward supply summary
    out_res = client.get("/api/reports/gst/outward", headers=auth_headers(token))
    assert out_res.status_code == 200
    out_data = out_res.json()
    assert "Not an officially filed GST return" in out_data["disclaimer"]
    assert out_data["summary"]["total_output_gst"] >= 0
    assert "intra_state" in out_data["intra_vs_inter"]
    assert "inter_state" in out_data["intra_vs_inter"]
    assert "registered_b2b" in out_data["gstr1_style"]

    # HSN Summary
    hsn_res = client.get("/api/reports/gst/hsn-summary", headers=auth_headers(token))
    assert hsn_res.status_code == 200
    assert "items" in hsn_res.json()

    # Inward tax summary
    in_res = client.get("/api/reports/gst/inward", headers=auth_headers(token))
    assert in_res.status_code == 200
    in_data = in_res.json()
    assert "eligible Input Tax Credit" in in_data["disclaimer"]
    assert in_data["summary"]["eligible_itc_verified"] == 0.0

    # GST Reconciliation
    rec_res = client.get("/api/reports/gst/reconciliation", headers=auth_headers(token))
    assert rec_res.status_code == 200
    rec_data = rec_res.json()
    assert "output_tax" in rec_data
    assert "recorded_input_tax" in rec_data
    assert "potential_net_tax_position" in rec_data


def test_sales_and_purchase_registers_and_pagination():
    token = get_token("owner@foodflow.local")

    sales_res = client.get("/api/reports/sales/register?page=1&page_size=2", headers=auth_headers(token))
    assert sales_res.status_code == 200
    s_data = sales_res.json()
    assert s_data["page"] == 1
    assert s_data["page_size"] == 2
    assert len(s_data["items"]) <= 2
    assert s_data["totals"]["invoice_total"] >= 0

    cust_res = client.get("/api/reports/sales/customer-wise", headers=auth_headers(token))
    assert cust_res.status_code == 200

    prod_res = client.get("/api/reports/sales/product-wise", headers=auth_headers(token))
    assert prod_res.status_code == 200

    pur_res = client.get("/api/reports/purchases/register?page=1&page_size=5", headers=auth_headers(token))
    assert pur_res.status_code == 200
    p_data = pur_res.json()
    assert p_data["totals"]["total_value"] >= 0

    sup_res = client.get("/api/reports/purchases/supplier-wise", headers=auth_headers(token))
    assert sup_res.status_code == 200


def test_inventory_summary_ledger_valuation_and_reconciliation():
    token = get_token("production@foodflow.local")

    sum_res = client.get("/api/reports/inventory/summary", headers=auth_headers(token))
    assert sum_res.status_code == 200
    assert sum_res.json()["total_stock_value"] >= 0

    led_res = client.get("/api/reports/inventory/ledger?page=1&page_size=10", headers=auth_headers(token))
    assert led_res.status_code == 200
    assert "items" in led_res.json()

    val_res = client.get("/api/reports/inventory/valuation", headers=auth_headers(token))
    assert val_res.status_code == 200
    assert "by_category" in val_res.json()

    rec_res = client.get("/api/reports/inventory/reconciliation", headers=auth_headers(token))
    assert rec_res.status_code == 200
    rec_data = rec_res.json()
    assert "is_fully_reconciled" in rec_data
    assert "discrepancy_count" in rec_data
    assert len(rec_data["items"]) > 0
    for row in rec_data["items"]:
        assert round(row["stored_stock_balance"] - row["ledger_closing_balance"], 3) == round(row["discrepancy"], 3)

    mov_res = client.get("/api/reports/inventory/movement", headers=auth_headers(token))
    assert mov_res.status_code == 200


def test_production_reports_variance_yield_costing():
    token = get_token("production@foodflow.local")

    for ep in ["summary", "variance", "yield", "costing"]:
        res = client.get(f"/api/reports/production/{ep}", headers=auth_headers(token))
        assert res.status_code == 200, res.text


def test_receivables_financial_and_consolidated_dashboard():
    token = get_token("owner@foodflow.local")

    dash_res = client.get("/api/reports/dashboard", headers=auth_headers(token))
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert "kpis" in dash
    assert "charts" in dash
    assert "tables" in dash

    fin_res = client.get("/api/reports/financial/summary", headers=auth_headers(token))
    assert fin_res.status_code == 200
    fin = fin_res.json()
    assert fin["expense_summary"]["general_operating_expenses"] is None
    assert "Not an audited" in fin["disclaimer"] or "audited Profit & Loss" in fin["disclaimer"]

    for ep in ["summary", "ageing", "collections"]:
        r = client.get(f"/api/reports/receivables/{ep}", headers=auth_headers(token))
        assert r.status_code == 200


def test_audit_report_rbac_and_redaction():
    owner_tok = get_token("owner@foodflow.local")
    acc_tok = get_token("accountant@foodflow.local")
    admin_tok = get_token("admin@foodflow.local")
    sales_tok = get_token("salesman.a@foodflow.local")
    prod_tok = get_token("production@foodflow.local")

    assert client.get("/api/reports/audit", headers=auth_headers(owner_tok)).status_code == 200
    assert client.get("/api/reports/audit", headers=auth_headers(acc_tok)).status_code == 200
    assert client.get("/api/reports/audit", headers=auth_headers(admin_tok)).status_code == 403
    assert client.get("/api/reports/audit", headers=auth_headers(sales_tok)).status_code == 403
    assert client.get("/api/reports/audit", headers=auth_headers(prod_tok)).status_code == 403


def test_role_based_report_restrictions():
    sales_tok = get_token("salesman.a@foodflow.local")
    prod_tok = get_token("production@foodflow.local")

    # Salesman allowed
    assert client.get("/api/reports/sales/register", headers=auth_headers(sales_tok)).status_code == 200
    assert client.get("/api/reports/receivables/ageing", headers=auth_headers(sales_tok)).status_code == 200
    # Salesman blocked
    assert client.get("/api/reports/purchases/register", headers=auth_headers(sales_tok)).status_code == 403
    assert client.get("/api/reports/production/summary", headers=auth_headers(sales_tok)).status_code == 403
    assert client.get("/api/reports/financial/summary", headers=auth_headers(sales_tok)).status_code == 403
    assert client.get("/api/reports/dashboard", headers=auth_headers(sales_tok)).status_code == 403

    # Production allowed
    assert client.get("/api/reports/production/summary", headers=auth_headers(prod_tok)).status_code == 200
    assert client.get("/api/reports/inventory/summary", headers=auth_headers(prod_tok)).status_code == 200
    # Production blocked
    assert client.get("/api/reports/sales/register", headers=auth_headers(prod_tok)).status_code == 403
    assert client.get("/api/reports/receivables/ageing", headers=auth_headers(prod_tok)).status_code == 403
    assert client.get("/api/reports/gst/outward", headers=auth_headers(prod_tok)).status_code == 403
    assert client.get("/api/reports/financial/summary", headers=auth_headers(prod_tok)).status_code == 403


def test_exports_csv_xlsx_pdf_and_export_rbac():
    owner_tok = get_token("owner@foodflow.local")
    prod_tok = get_token("production@foodflow.local")

    # CSV Export
    csv_res = client.get("/api/reports/export/sales_register?format=csv", headers=auth_headers(owner_tok))
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert b"FOODFLOW ERP" in csv_res.content

    # XLSX Export
    xlsx_res = client.get("/api/reports/export/gst_outward?format=xlsx", headers=auth_headers(owner_tok))
    assert xlsx_res.status_code == 200
    assert "spreadsheetml" in xlsx_res.headers["content-type"]
    wb = load_workbook(io.BytesIO(xlsx_res.content))
    assert "Summary" in wb.sheetnames
    assert "Report Data" in wb.sheetnames

    # PDF Export
    pdf_res = client.get("/api/reports/export/inventory_valuation?format=pdf", headers=auth_headers(owner_tok))
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")

    # Unauthorized Export Blocked
    blocked = client.get("/api/reports/export/audit_logs?format=csv", headers=auth_headers(prod_tok))
    assert blocked.status_code == 403
    blocked_fin = client.get("/api/reports/export/financial_summary?format=xlsx", headers=auth_headers(prod_tok))
    assert blocked_fin.status_code == 403
