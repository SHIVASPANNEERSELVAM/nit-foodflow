"""Phase 6: Centralized Reporting & Export API Router."""

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_roles, get_current_user
from app.models import User
from app.services import reporting, exports
from app.services.payments import get_receivables_summary_metrics, get_receivables_ageing_report

router = APIRouter(prefix="/api/reports", tags=["Phase 6: Reports & Analytics"])


# ------------------------------------------------------------
# Consolidated Dashboard
# ------------------------------------------------------------

@router.get("/dashboard")
def reports_dashboard(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return reporting.get_consolidated_dashboard(db, date_preset=date_preset, start_date=start_date, end_date=end_date)


# ------------------------------------------------------------
# GST Reports
# ------------------------------------------------------------

@router.get("/gst/outward")
def gst_outward(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    customer_id: int | None = None,
    gst_type: str | None = None,
    invoice_status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return reporting.get_gst_outward_report(
        db, date_preset=date_preset, start_date=start_date, end_date=end_date,
        customer_id=customer_id, gst_type=gst_type, invoice_status=invoice_status,
        page=page, page_size=page_size,
    )


@router.get("/gst/inward")
def gst_inward(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    supplier_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return reporting.get_gst_inward_report(
        db, date_preset=date_preset, start_date=start_date, end_date=end_date,
        supplier_id=supplier_id, page=page, page_size=page_size,
    )


@router.get("/gst/liability")
def gst_liability(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return reporting.get_gst_liability_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date)


@router.get("/gst/hsn-summary")
def gst_hsn_summary(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return reporting.get_gst_hsn_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)


@router.get("/gst/reconciliation")
def gst_reconciliation(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return reporting.get_gst_reconciliation(db, date_preset=date_preset, start_date=start_date, end_date=end_date)


# ------------------------------------------------------------
# Sales Reports
# ------------------------------------------------------------

@router.get("/sales/register")
def sales_register(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    customer_id: int | None = None,
    product_id: int | None = None,
    invoice_status: str | None = None,
    payment_status: str | None = None,
    gst_type: str | None = None,
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    return reporting.get_sales_register(
        db, date_preset=date_preset, start_date=start_date, end_date=end_date,
        customer_id=customer_id, product_id=product_id, invoice_status=invoice_status,
        payment_status=payment_status, gst_type=gst_type, search=search,
        page=page, page_size=page_size,
    )


@router.get("/sales/summary")
def sales_summary(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    customer_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    return reporting.get_sales_summary(
        db, date_preset=date_preset, start_date=start_date, end_date=end_date, customer_id=customer_id
    )


@router.get("/sales/customer-wise")
def sales_customer_wise(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    summary = reporting.get_sales_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": summary["period"], "items": summary["top_customers"]}


@router.get("/sales/product-wise")
def sales_product_wise(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    summary = reporting.get_sales_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": summary["period"], "items": summary["top_products"]}


# ------------------------------------------------------------
# Purchase Reports
# ------------------------------------------------------------

@router.get("/purchases/register")
def purchase_register(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    supplier_id: int | None = None,
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return reporting.get_purchase_register(
        db, date_preset=date_preset, start_date=start_date, end_date=end_date,
        supplier_id=supplier_id, search=search, page=page, page_size=page_size,
    )


@router.get("/purchases/summary")
def purchase_summary(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return reporting.get_purchase_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)


@router.get("/purchases/supplier-wise")
def purchase_supplier_wise(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    summary = reporting.get_purchase_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": summary["period"], "items": summary["supplier_wise"]}


# ------------------------------------------------------------
# Inventory Reports
# ------------------------------------------------------------

@router.get("/inventory/summary")
def inventory_summary(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "production")),
):
    return reporting.get_inventory_summary(
        db, date_preset=date_preset, start_date=start_date, end_date=end_date, category=category
    )


@router.get("/inventory/ledger")
def inventory_ledger(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    inventory_item_id: int | None = None,
    transaction_type: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "production")),
):
    return reporting.get_inventory_ledger(
        db, date_preset=date_preset, start_date=start_date, end_date=end_date,
        inventory_item_id=inventory_item_id, transaction_type=transaction_type,
        page=page, page_size=page_size,
    )


@router.get("/inventory/valuation")
def inventory_valuation(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "production")),
):
    return reporting.get_inventory_valuation_report(db)


@router.get("/inventory/reconciliation")
def inventory_reconciliation(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "production")),
):
    return reporting.get_inventory_reconciliation(db)


@router.get("/inventory/movement")
def inventory_movement(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "production")),
):
    return reporting.get_inventory_movement(db, date_preset=date_preset, start_date=start_date, end_date=end_date)


# ------------------------------------------------------------
# Production Reports
# ------------------------------------------------------------

@router.get("/production/summary")
def production_summary(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    product_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    return reporting.get_production_reports(
        db, date_preset=date_preset, start_date=start_date, end_date=end_date, product_id=product_id
    )


@router.get("/production/variance")
def production_variance(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    rep = reporting.get_production_reports(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": rep["period"], "variances": rep["variances"], "warnings": rep["warnings"]}


@router.get("/production/yield")
def production_yield(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    rep = reporting.get_production_reports(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": rep["period"], "yield_analysis": rep["yield_analysis"]}


@router.get("/production/costing")
def production_costing(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    rep = reporting.get_production_reports(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": rep["period"], "kpis": rep["kpis"], "costing_summary": rep["costing_summary"]}


# ------------------------------------------------------------
# Receivables & Financial Reports
# ------------------------------------------------------------

@router.get("/receivables/summary")
def receivables_summary(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    return get_receivables_summary_metrics(db)


@router.get("/receivables/ageing")
def receivables_ageing(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    return get_receivables_ageing_report(db)


@router.get("/receivables/collections")
def receivables_collections(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    customer_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    return reporting.get_receivables_collections_report(
        db, date_preset=date_preset, start_date=start_date, end_date=end_date, customer_id=customer_id
    )


@router.get("/financial/summary")
def financial_summary(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return reporting.get_financial_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)


# ------------------------------------------------------------
# Audit Reports (Restricted to Owner & Accountant/Auditor)
# ------------------------------------------------------------

@router.get("/audit")
def audit_report(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    user_id: int | None = None,
    role_name: str | None = None,
    module: str | None = None,
    action: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "accountant")),
):
    return reporting.get_audit_report(
        db, date_preset=date_preset, start_date=start_date, end_date=end_date,
        user_id=user_id, role_name=role_name, module=module, action=action,
        page=page, page_size=page_size,
    )


# ------------------------------------------------------------
# Export Engine (CSV, XLSX, PDF) with Strict RBAC
# ------------------------------------------------------------

EXPORT_RBAC = {
    "gst_outward": {"owner", "admin", "accountant"},
    "gst_inward": {"owner", "admin", "accountant"},
    "gst_hsn": {"owner", "admin", "accountant"},
    "gst_reconciliation": {"owner", "admin", "accountant"},
    "sales_register": {"owner", "admin", "accountant", "salesman"},
    "purchase_register": {"owner", "admin", "accountant"},
    "inventory_summary": {"owner", "admin", "accountant", "production"},
    "inventory_ledger": {"owner", "admin", "accountant", "production"},
    "inventory_valuation": {"owner", "admin", "accountant", "production"},
    "inventory_reconciliation": {"owner", "admin", "accountant", "production"},
    "production_summary": {"owner", "admin", "production"},
    "production_variance": {"owner", "admin", "production"},
    "receivables_ageing": {"owner", "admin", "accountant", "salesman"},
    "receivables_collections": {"owner", "admin", "accountant", "salesman"},
    "financial_summary": {"owner", "admin", "accountant"},
    "audit_logs": {"owner", "accountant"},
}


@router.get("/export/{report_name}")
def export_report(
    report_name: str,
    format: str = Query(default="csv", pattern="^(csv|xlsx|pdf)$"),
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    allowed_roles = EXPORT_RBAC.get(report_name)
    if not allowed_roles:
        raise HTTPException(status_code=404, detail=f"Unknown export report '{report_name}'")
    if current_user.role.name not in allowed_roles:
        raise HTTPException(status_code=403, detail="You do not have permission to export this report")

    if report_name == "gst_outward":
        data = reporting.get_gst_outward_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date, page=1, page_size=500)
    elif report_name == "gst_inward":
        data = reporting.get_gst_inward_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date, page=1, page_size=500)
    elif report_name == "gst_hsn":
        data = reporting.get_gst_hsn_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    elif report_name == "gst_reconciliation":
        data = reporting.get_gst_reconciliation(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    elif report_name == "sales_register":
        data = reporting.get_sales_register(db, date_preset=date_preset, start_date=start_date, end_date=end_date, page=1, page_size=500)
    elif report_name == "purchase_register":
        data = reporting.get_purchase_register(db, date_preset=date_preset, start_date=start_date, end_date=end_date, page=1, page_size=500)
    elif report_name == "inventory_summary":
        data = reporting.get_inventory_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    elif report_name == "inventory_ledger":
        data = reporting.get_inventory_ledger(db, date_preset=date_preset, start_date=start_date, end_date=end_date, page=1, page_size=500)
    elif report_name == "inventory_valuation":
        data = reporting.get_inventory_valuation_report(db)
    elif report_name == "inventory_reconciliation":
        data = reporting.get_inventory_reconciliation(db)
    elif report_name == "production_summary":
        data = reporting.get_production_reports(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    elif report_name == "production_variance":
        data = reporting.get_production_reports(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    elif report_name == "receivables_ageing":
        data = get_receivables_ageing_report(db)
    elif report_name == "receivables_collections":
        data = reporting.get_receivables_collections_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    elif report_name == "financial_summary":
        data = reporting.get_financial_summary(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    elif report_name == "audit_logs":
        data = reporting.get_audit_report(db, date_preset=date_preset, start_date=start_date, end_date=end_date, page=1, page_size=500)
    else:
        raise HTTPException(status_code=404, detail="Report not found")

    filters_desc = f"Preset={date_preset or 'None'}, Start={start_date or '-'}, End={end_date or '-'}"

    if format == "csv":
        content = exports.export_report_csv(report_name, data)
        media_type = "text/csv; charset=utf-8"
        ext = "csv"
    elif format == "xlsx":
        content = exports.export_report_xlsx(report_name, data, filters_desc=filters_desc)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ext = "xlsx"
    else:
        content = exports.export_report_pdf(report_name, data, filters_desc=filters_desc)
        media_type = "application/pdf"
        ext = "pdf"

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="foodflow_{report_name}.{ext}"'},
    )
