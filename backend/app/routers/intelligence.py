"""Phase 7: Owner Intelligence, Smart Alerts & Business Recommendations API Router."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_roles, get_current_user
from app.models import User, InventoryThreshold
from app.services import intelligence, alerts
from app.services.payments import get_receivables_ageing_report

router = APIRouter(prefix="/api/intelligence", tags=["Phase 7: Owner Intelligence & Smart Alerts"])


class ThresholdUpsertRequest(BaseModel):
    inventory_item_id: int
    minimum_stock: float = Field(default=0, ge=0)
    reorder_level: float = Field(default=0, ge=0)
    safety_stock: float = Field(default=0, ge=0)
    maximum_stock: float = Field(default=0, ge=0)
    preferred_supplier_id: Optional[int] = None


class AlertAckRequest(BaseModel):
    note: str = ""


class AlertResolveRequest(BaseModel):
    resolution_note: str = Field(min_length=3)


# ------------------------------------------------------------
# Executive Dashboard
# ------------------------------------------------------------

@router.get("/dashboard")
def executive_dashboard(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return intelligence.get_executive_dashboard(db, date_preset=date_preset, start_date=start_date, end_date=end_date)


# ------------------------------------------------------------
# Sales Intelligence (Salesman scoped to own orders/customers)
# ------------------------------------------------------------

@router.get("/sales/overview")
def sales_overview(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    inactive_days: int = Query(default=30, ge=1, le=365),
    state: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    return intelligence.get_sales_intelligence(
        db, current_user, date_preset=date_preset, start_date=start_date, end_date=end_date,
        inactive_days=inactive_days, state_filter=state,
    )


@router.get("/sales/trends")
def sales_trends(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    data = intelligence.get_sales_intelligence(db, current_user, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": data["period"], "overview": data["overview"], "trends": data["trends"]}


@router.get("/sales/products")
def sales_products(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    data = intelligence.get_sales_intelligence(db, current_user, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": data["period"], "products": data["products"]}


@router.get("/sales/customers")
def sales_customers(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    inactive_days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    data = intelligence.get_sales_intelligence(
        db, current_user, date_preset=date_preset, start_date=start_date, end_date=end_date, inactive_days=inactive_days
    )
    return {"period": data["period"], "customers": data["customers"]}


@router.get("/sales/geography")
def sales_geography(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "accountant", "salesman")),
):
    data = intelligence.get_sales_intelligence(db, current_user, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": data["period"], "geography": data["geography"]}


# ------------------------------------------------------------
# Inventory Intelligence & Configurable Thresholds
# ------------------------------------------------------------

@router.get("/inventory/overview")
def inventory_overview(
    lookback_days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    return intelligence.get_inventory_intelligence(db, lookback_days=lookback_days)


@router.get("/inventory/health")
def inventory_health(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    return intelligence.get_inventory_intelligence(db)["health"]


@router.get("/inventory/reorder")
def inventory_reorder(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    data = intelligence.get_inventory_intelligence(db)
    return {"reorder_candidates": data["reorder_candidates"], "insights": data["insights"]}


@router.get("/inventory/forecast")
def inventory_forecast(
    lookback_days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    return {"items": intelligence.get_inventory_intelligence(db, lookback_days=lookback_days)["items"]}


@router.get("/inventory/thresholds")
def list_thresholds(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    return intelligence.list_inventory_thresholds(db)


@router.post("/inventory/thresholds")
def create_or_update_threshold(
    payload: ThresholdUpsertRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production")),
):
    return intelligence.upsert_inventory_threshold(db, payload.model_dump(), current_user)


@router.put("/inventory/thresholds/{threshold_id}")
def update_threshold(
    threshold_id: int,
    payload: ThresholdUpsertRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production")),
):
    existing = db.query(InventoryThreshold).filter(InventoryThreshold.id == threshold_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Threshold configuration not found")
    data = payload.model_dump()
    data["inventory_item_id"] = existing.inventory_item_id
    return intelligence.upsert_inventory_threshold(db, data, current_user)


# ------------------------------------------------------------
# Production Intelligence
# ------------------------------------------------------------

@router.get("/production/overview")
def production_overview(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    return intelligence.get_production_intelligence(db, date_preset=date_preset, start_date=start_date, end_date=end_date)


@router.get("/production/yield")
def production_yield(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    data = intelligence.get_production_intelligence(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": data["period"], "yield_analysis": data["yield_analysis"]}


@router.get("/production/variance")
def production_variance(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    data = intelligence.get_production_intelligence(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": data["period"], "variances": data["variances"], "highlights": data["highlights"]}


@router.get("/production/costing")
def production_costing(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    data = intelligence.get_production_intelligence(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": data["period"], "kpis": data["kpis"], "costing_summary": data["costing_summary"]}


# ------------------------------------------------------------
# Financial Health (Restricted to Owner, Admin, Accountant)
# ------------------------------------------------------------

@router.get("/finance/overview")
def finance_overview(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return intelligence.get_financial_health(db, date_preset=date_preset, start_date=start_date, end_date=end_date)


@router.get("/finance/receivables")
def finance_receivables(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return get_receivables_ageing_report(db)


@router.get("/finance/collections")
def finance_collections(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    data = intelligence.get_financial_health(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {"period": data["period"], "collections": data["collections"]}


@router.get("/finance/trends")
def finance_trends(
    date_preset: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    data = intelligence.get_financial_health(db, date_preset=date_preset, start_date=start_date, end_date=end_date)
    return {
        "period": data["period"],
        "monthly_sales": data["revenue"]["monthly_sales"],
        "collection_trend": data["collections"]["collection_trend"],
        "business_health": data["business_health"],
    }


# ------------------------------------------------------------
# Smart Alert Engine & Business Recommendations
# ------------------------------------------------------------

@router.get("/alerts")
def get_alerts(
    status: str | None = None,
    category: str | None = None,
    priority: str | None = None,
    unread_only: bool = False,
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return alerts.list_alerts(
        db, current_user, status=status, category=category, priority=priority,
        unread_only=unread_only, search=search, page=page, page_size=page_size,
    )


@router.post("/alerts/evaluate")
def trigger_alert_evaluation(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "accountant", "production")),
):
    return alerts.evaluate_alerts(db, current_user=current_user)


@router.get("/alerts/{alert_id}")
def get_alert_by_id(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return alerts.get_alert_detail(db, alert_id, current_user)


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert_endpoint(
    alert_id: int,
    payload: AlertAckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return alerts.acknowledge_alert(db, alert_id, current_user, note=payload.note)


@router.post("/alerts/{alert_id}/resolve")
def resolve_alert_endpoint(
    alert_id: int,
    payload: AlertResolveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return alerts.resolve_alert(db, alert_id, current_user, resolution_note=payload.resolution_note)


@router.get("/recommendations")
def get_recommendations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return {"items": alerts.get_business_recommendations(db, current_user)}
