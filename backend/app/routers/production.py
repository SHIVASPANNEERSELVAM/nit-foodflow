from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload
from app.database import get_db
from app.models import (
    ProductionWorkOrder,
    ProductionMaterialIssue,
    ProductionRun,
    ProductionMaterialConsumption,
    ProductionExpense,
    ProductionFinishedGoodsReceipt,
    ProductionVariance,
    ProductionCostSummary,
    Product,
    BOM,
    BOMItem,
    InventoryItem,
    StockBalance,
    User
)
from app.schemas import (
    WorkOrderCreate,
    WorkOrderUpdate,
    WorkOrderResponse,
    WorkOrderAvailabilityResponse,
    MaterialIssueRequest,
    MaterialIssueResponse,
    ProductionStartRequest,
    ProductionCompleteRequest,
    ProductionVarianceItemResponse,
    ProductionCostSummaryResponse,
    ProductionFinishedGoodsReceiptResponse,
    ProductionDashboardResponse
)
from app.dependencies import require_roles
from app.services.production import (
    get_next_work_order_number,
    check_material_availability,
    approve_work_order,
    cancel_work_order,
    issue_materials,
    start_production,
    complete_production
)
from app.services.audit import record_audit

router = APIRouter(prefix="/api/production", tags=["Production Management"])


def serialize_work_order(wo: ProductionWorkOrder, user_map: dict[int, str] | None = None) -> WorkOrderResponse:
    def user_name(uid: int | None) -> str | None:
        if not uid:
            return None
        if user_map and uid in user_map:
            return user_map[uid]
        return None

    # Issues
    issues_out: list[MaterialIssueResponse] = []
    if wo.material_issues:
        for iss in wo.material_issues:
            issues_out.append(MaterialIssueResponse(
                id=iss.id,
                work_order_id=iss.work_order_id,
                inventory_item_id=iss.inventory_item_id,
                inventory_item_code=iss.inventory_item.code if iss.inventory_item else "",
                inventory_item_name=iss.inventory_item.name if iss.inventory_item else "",
                planned_quantity=iss.planned_quantity,
                actual_issued_quantity=iss.actual_issued_quantity,
                unit=iss.unit,
                issue_date=iss.issue_date,
                issued_by_name=user_name(iss.issued_by) or "System",
                notes=iss.notes or ""
            ))

    # Variances
    variances_out: list[ProductionVarianceItemResponse] = []
    if wo.variances:
        for v in wo.variances:
            variances_out.append(ProductionVarianceItemResponse(
                id=v.id,
                inventory_item_id=v.inventory_item_id,
                inventory_item_code=v.inventory_item.code if v.inventory_item else None,
                inventory_item_name=v.inventory_item.name if v.inventory_item else None,
                variance_type=v.variance_type,
                planned_quantity=v.planned_quantity,
                actual_quantity=v.actual_quantity,
                quantity_variance=v.quantity_variance,
                percentage_variance=v.percentage_variance,
                status=v.status,
                notes=v.notes or ""
            ))

    # Cost summary
    cost_summary_out = None
    if wo.cost_summary:
        cs = wo.cost_summary
        cost_summary_out = ProductionCostSummaryResponse(
            material_cost=cs.material_cost,
            labour_cost=cs.labour_cost,
            utility_cost=cs.utility_cost,
            total_production_cost=cs.total_production_cost,
            planned_output=cs.planned_output,
            good_output=cs.good_output,
            cost_per_packet=cs.cost_per_packet,
            yield_variance_pct=cs.yield_variance_pct,
            created_at=cs.created_at
        )

    # Finished Goods Receipts
    receipts_out: list[ProductionFinishedGoodsReceiptResponse] = []
    if wo.fg_receipts:
        for rcpt in wo.fg_receipts:
            receipts_out.append(ProductionFinishedGoodsReceiptResponse(
                id=rcpt.id,
                receipt_number=rcpt.receipt_number,
                product_name=rcpt.product.name if rcpt.product else "",
                inventory_item_code=rcpt.inventory_item.code if rcpt.inventory_item else "",
                quantity=rcpt.quantity,
                unit_cost=rcpt.unit_cost,
                total_cost=rcpt.total_cost,
                received_date=rcpt.received_date,
                received_by_name=user_name(rcpt.received_by) or "System"
            ))

    return WorkOrderResponse(
        id=wo.id,
        work_order_number=wo.work_order_number,
        product_id=wo.product_id,
        product_name=wo.product.name if wo.product else "",
        product_sku=wo.product.sku if wo.product else "",
        bom_id=wo.bom_id,
        bom_version=wo.bom_version,
        planned_batch_quantity=wo.planned_batch_quantity,
        planned_output_quantity=wo.planned_output_quantity,
        planned_production_date=wo.planned_production_date,
        actual_production_date=wo.actual_production_date,
        supervisor_id=wo.supervisor_id,
        supervisor_name=user_name(wo.supervisor_id),
        status=wo.status,
        notes=wo.notes or "",
        created_by_name=user_name(wo.created_by),
        approved_by_name=user_name(wo.approved_by),
        approved_at=wo.approved_at,
        created_at=wo.created_at,
        updated_at=wo.updated_at,
        material_issues=issues_out,
        variances=variances_out,
        cost_summary=cost_summary_out,
        fg_receipts=receipts_out
    )


# -------------------------------------------------------------
# WORK ORDERS CRUD & ACTIONS
# -------------------------------------------------------------

@router.get("/work-orders", response_model=list[WorkOrderResponse])
def list_work_orders(
    status: str | None = None,
    product_id: int | None = None,
    search: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    query = db.query(ProductionWorkOrder).options(
        joinedload(ProductionWorkOrder.product),
        joinedload(ProductionWorkOrder.bom),
        joinedload(ProductionWorkOrder.material_issues).joinedload(ProductionMaterialIssue.inventory_item),
        joinedload(ProductionWorkOrder.variances).joinedload(ProductionVariance.inventory_item),
        joinedload(ProductionWorkOrder.cost_summary),
        joinedload(ProductionWorkOrder.fg_receipts).joinedload(ProductionFinishedGoodsReceipt.inventory_item)
    )

    if status and status != "all":
        query = query.filter(ProductionWorkOrder.status == status)

    if product_id:
        query = query.filter(ProductionWorkOrder.product_id == product_id)

    if search:
        search_pattern = f"%{search.strip()}%"
        query = query.join(Product).filter(
            (ProductionWorkOrder.work_order_number.ilike(search_pattern)) |
            (Product.name.ilike(search_pattern)) |
            (Product.sku.ilike(search_pattern))
        )

    users = db.query(User).all()
    user_map = {u.id: u.full_name for u in users}

    rows = query.order_by(ProductionWorkOrder.id.desc()).offset(offset).limit(limit).all()
    return [serialize_work_order(w, user_map) for w in rows]


@router.post("/work-orders", response_model=WorkOrderResponse, status_code=status.HTTP_201_CREATED)
def create_work_order(
    payload: WorkOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production"))
):
    product = db.query(Product).filter(Product.id == payload.product_id).first()
    if not product or not product.is_active:
        raise HTTPException(status_code=404, detail="Target product not found or inactive")

    # Resolve BOM
    if payload.bom_id:
        bom = db.query(BOM).filter(BOM.id == payload.bom_id, BOM.product_id == product.id).first()
        if not bom:
            raise HTTPException(status_code=404, detail=f"BOM ID {payload.bom_id} not found for product {product.name}")
    else:
        bom = db.query(BOM).filter(BOM.product_id == product.id, BOM.is_active == True).order_by(BOM.version.desc()).first()
        if not bom:
            raise HTTPException(status_code=400, detail=f"No active BOM recipe found for product {product.name}")

    if not bom.items or len(bom.items) == 0:
        raise HTTPException(status_code=400, detail=f"BOM version {bom.version} for {product.name} has no material items")

    planned_output = payload.planned_output_quantity
    if not planned_output or planned_output <= Decimal("0"):
        planned_output = Decimal(bom.batch_yield_packets) * payload.planned_batch_quantity

    wo_number = get_next_work_order_number(db)
    now_utc = datetime.now(timezone.utc)

    wo = ProductionWorkOrder(
        work_order_number=wo_number,
        product_id=product.id,
        bom_id=bom.id,
        bom_version=bom.version,
        planned_batch_quantity=payload.planned_batch_quantity,
        planned_output_quantity=planned_output,
        planned_production_date=payload.planned_production_date,
        supervisor_id=payload.supervisor_id or current_user.id,
        status="draft",
        notes=payload.notes,
        created_by=current_user.id,
        created_at=now_utc,
        updated_at=now_utc
    )
    db.add(wo)
    db.flush()

    record_audit(
        db=db,
        user_id=current_user.id,
        action="CREATE_WORK_ORDER",
        entity_type="work_order",
        entity_id=wo.id,
        details={
            "work_order_number": wo.work_order_number,
            "product": product.name,
            "bom_version": bom.version,
            "batches": str(wo.planned_batch_quantity),
            "planned_output": str(wo.planned_output_quantity)
        }
    )

    db.commit()
    db.refresh(wo)

    users = db.query(User).all()
    user_map = {u.id: u.full_name for u in users}
    return serialize_work_order(wo, user_map)


@router.get("/work-orders/{work_order_id}", response_model=WorkOrderResponse)
def get_work_order(
    work_order_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    wo = db.query(ProductionWorkOrder).options(
        joinedload(ProductionWorkOrder.product),
        joinedload(ProductionWorkOrder.bom),
        joinedload(ProductionWorkOrder.material_issues).joinedload(ProductionMaterialIssue.inventory_item),
        joinedload(ProductionWorkOrder.variances).joinedload(ProductionVariance.inventory_item),
        joinedload(ProductionWorkOrder.cost_summary),
        joinedload(ProductionWorkOrder.fg_receipts).joinedload(ProductionFinishedGoodsReceipt.inventory_item)
    ).filter(ProductionWorkOrder.id == work_order_id).first()

    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    users = db.query(User).all()
    user_map = {u.id: u.full_name for u in users}
    return serialize_work_order(wo, user_map)


@router.put("/work-orders/{work_order_id}", response_model=WorkOrderResponse)
def update_work_order(
    work_order_id: int,
    payload: WorkOrderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production"))
):
    wo = db.query(ProductionWorkOrder).filter(ProductionWorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    if wo.status != "draft":
        raise HTTPException(status_code=400, detail=f"Cannot edit work order in '{wo.status}' status (only draft work orders can be edited)")

    if payload.planned_batch_quantity is not None:
        if payload.planned_batch_quantity <= Decimal("0"):
            raise HTTPException(status_code=400, detail="Planned batch quantity must be > 0")
        wo.planned_batch_quantity = payload.planned_batch_quantity

    if payload.planned_output_quantity is not None:
        if payload.planned_output_quantity <= Decimal("0"):
            raise HTTPException(status_code=400, detail="Planned output quantity must be > 0")
        wo.planned_output_quantity = payload.planned_output_quantity

    if payload.planned_production_date is not None:
        wo.planned_production_date = payload.planned_production_date

    if payload.supervisor_id is not None:
        wo.supervisor_id = payload.supervisor_id

    if payload.notes is not None:
        wo.notes = payload.notes

    wo.updated_at = datetime.now(timezone.utc)

    record_audit(
        db=db,
        user_id=current_user.id,
        action="UPDATE_WORK_ORDER",
        entity_type="work_order",
        entity_id=wo.id,
        details={"work_order_number": wo.work_order_number}
    )

    db.commit()
    db.refresh(wo)

    users = db.query(User).all()
    user_map = {u.id: u.full_name for u in users}
    return serialize_work_order(wo, user_map)


@router.post("/work-orders/{work_order_id}/approve", response_model=WorkOrderResponse)
def approve_work_order_endpoint(
    work_order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    wo = approve_work_order(db, work_order_id, current_user)
    users = db.query(User).all()
    user_map = {u.id: u.full_name for u in users}
    return serialize_work_order(wo, user_map)


@router.post("/work-orders/{work_order_id}/cancel", response_model=WorkOrderResponse)
def cancel_work_order_endpoint(
    work_order_id: int,
    reason: str = Query("", description="Reason for cancellation"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    wo = cancel_work_order(db, work_order_id, current_user, reason)
    users = db.query(User).all()
    user_map = {u.id: u.full_name for u in users}
    return serialize_work_order(wo, user_map)


# -------------------------------------------------------------
# MATERIAL AVAILABILITY & ISSUE
# -------------------------------------------------------------

@router.get("/work-orders/{work_order_id}/availability", response_model=WorkOrderAvailabilityResponse)
def get_work_order_availability(
    work_order_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    wo = db.query(ProductionWorkOrder).options(
        joinedload(ProductionWorkOrder.product),
        joinedload(ProductionWorkOrder.bom).joinedload(BOM.items).joinedload(BOMItem.inventory_item)
    ).filter(ProductionWorkOrder.id == work_order_id).first()

    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    return check_material_availability(db, wo)


@router.post("/work-orders/{work_order_id}/issue", response_model=WorkOrderResponse)
def issue_materials_endpoint(
    work_order_id: int,
    payload: MaterialIssueRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production"))
):
    wo = issue_materials(db, work_order_id, payload.items, current_user)
    users = db.query(User).all()
    user_map = {u.id: u.full_name for u in users}
    return serialize_work_order(wo, user_map)


# -------------------------------------------------------------
# PRODUCTION EXECUTION & COMPLETION
# -------------------------------------------------------------

@router.post("/work-orders/{work_order_id}/start", response_model=WorkOrderResponse)
def start_production_endpoint(
    work_order_id: int,
    payload: ProductionStartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production"))
):
    wo = start_production(
        db=db,
        work_order_id=work_order_id,
        start_time=payload.start_time,
        supervisor_id=payload.supervisor_id,
        notes=payload.notes,
        current_user=current_user
    )
    users = db.query(User).all()
    user_map = {u.id: u.full_name for u in users}
    return serialize_work_order(wo, user_map)


@router.post("/work-orders/{work_order_id}/complete", response_model=WorkOrderResponse)
def complete_production_endpoint(
    work_order_id: int,
    payload: ProductionCompleteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production"))
):
    wo = complete_production(
        db=db,
        work_order_id=work_order_id,
        payload=payload,
        current_user=current_user
    )
    users = db.query(User).all()
    user_map = {u.id: u.full_name for u in users}
    return serialize_work_order(wo, user_map)


# -------------------------------------------------------------
# ANALYTICS, DASHBOARD & REPORTS
# -------------------------------------------------------------

@router.get("/dashboard", response_model=ProductionDashboardResponse)
def get_production_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    all_wos = db.query(ProductionWorkOrder).options(
        joinedload(ProductionWorkOrder.product),
        joinedload(ProductionWorkOrder.cost_summary),
        joinedload(ProductionWorkOrder.fg_receipts).joinedload(ProductionFinishedGoodsReceipt.inventory_item)
    ).all()

    total_wos = len(all_wos)
    planned_wos = sum(1 for w in all_wos if w.status in ["draft", "planned"])
    approved_wos = sum(1 for w in all_wos if w.status == "approved")
    in_prog_wos = sum(1 for w in all_wos if w.status == "in_progress")
    completed_wos = sum(1 for w in all_wos if w.status == "completed")
    cancelled_wos = sum(1 for w in all_wos if w.status == "cancelled")

    total_planned_out = sum(w.planned_output_quantity for w in all_wos)
    total_actual_out = Decimal("0")
    yield_sum = Decimal("0")
    yield_count = 0

    cost_breakdown: dict[str, Decimal] = {"material": Decimal("0"), "labour": Decimal("0"), "utility": Decimal("0")}

    for w in all_wos:
        if w.cost_summary:
            total_actual_out += w.cost_summary.good_output
            cost_breakdown["material"] += w.cost_summary.material_cost
            cost_breakdown["labour"] += w.cost_summary.labour_cost
            cost_breakdown["utility"] += w.cost_summary.utility_cost
            yield_sum += w.cost_summary.yield_variance_pct
            yield_count += 1

    avg_yield = (yield_sum / yield_count) if yield_count > 0 else Decimal("0")

    # Shortages
    shortages_count = 0
    raw_and_pack = db.query(InventoryItem).filter(InventoryItem.category.in_(["raw_material", "packaging"])).all()
    for item in raw_and_pack:
        bal = db.query(StockBalance).filter(StockBalance.inventory_item_id == item.id).first()
        qty = bal.quantity if bal else Decimal("0")
        if item.reorder_level and qty < item.reorder_level:
            shortages_count += 1

    users = db.query(User).all()
    user_map = {u.id: u.full_name for u in users}

    recent_wos = sorted(all_wos, key=lambda x: x.id, reverse=True)[:5]
    serialized_recent = [serialize_work_order(w, user_map) for w in recent_wos]

    # Recent receipts
    rcpts = db.query(ProductionFinishedGoodsReceipt).options(
        joinedload(ProductionFinishedGoodsReceipt.product),
        joinedload(ProductionFinishedGoodsReceipt.inventory_item)
    ).order_by(ProductionFinishedGoodsReceipt.id.desc()).limit(10).all()

    serialized_rcpts = [
        ProductionFinishedGoodsReceiptResponse(
            id=r.id,
            receipt_number=r.receipt_number,
            product_name=r.product.name if r.product else "",
            inventory_item_code=r.inventory_item.code if r.inventory_item else "",
            quantity=r.quantity,
            unit_cost=r.unit_cost,
            total_cost=r.total_cost,
            received_date=r.received_date,
            received_by_name=user_map.get(r.received_by, "System")
        ) for r in rcpts
    ]

    # Recent variances
    vars_list = db.query(ProductionVariance).options(
        joinedload(ProductionVariance.inventory_item)
    ).order_by(ProductionVariance.id.desc()).limit(10).all()

    serialized_vars = [
        ProductionVarianceItemResponse(
            id=v.id,
            inventory_item_id=v.inventory_item_id,
            inventory_item_code=v.inventory_item.code if v.inventory_item else None,
            inventory_item_name=v.inventory_item.name if v.inventory_item else None,
            variance_type=v.variance_type,
            planned_quantity=v.planned_quantity,
            actual_quantity=v.actual_quantity,
            quantity_variance=v.quantity_variance,
            percentage_variance=v.percentage_variance,
            status=v.status,
            notes=v.notes or ""
        ) for v in vars_list
    ]

    return ProductionDashboardResponse(
        total_work_orders=total_wos,
        planned_work_orders=planned_wos,
        approved_work_orders=approved_wos,
        in_progress_work_orders=in_prog_wos,
        completed_work_orders=completed_wos,
        cancelled_work_orders=cancelled_wos,
        total_planned_output=total_planned_out,
        total_actual_output=total_actual_out,
        average_yield_pct=avg_yield,
        material_shortages_count=shortages_count,
        recent_work_orders=serialized_recent,
        recent_receipts=serialized_rcpts,
        recent_variances=serialized_vars,
        cost_breakdown=cost_breakdown
    )


@router.get("/variance", response_model=list[ProductionVarianceItemResponse])
def get_variance_analysis(
    work_order_id: int | None = None,
    variance_type: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant"))
):
    query = db.query(ProductionVariance).options(
        joinedload(ProductionVariance.inventory_item)
    )

    if work_order_id:
        query = query.filter(ProductionVariance.work_order_id == work_order_id)

    if variance_type:
        query = query.filter(ProductionVariance.variance_type == variance_type)

    rows = query.order_by(ProductionVariance.id.desc()).all()
    return [
        ProductionVarianceItemResponse(
            id=v.id,
            inventory_item_id=v.inventory_item_id,
            inventory_item_code=v.inventory_item.code if v.inventory_item else None,
            inventory_item_name=v.inventory_item.name if v.inventory_item else None,
            variance_type=v.variance_type,
            planned_quantity=v.planned_quantity,
            actual_quantity=v.actual_quantity,
            quantity_variance=v.quantity_variance,
            percentage_variance=v.percentage_variance,
            status=v.status,
            notes=v.notes or ""
        ) for v in rows
    ]


@router.get("/costs", response_model=list[ProductionCostSummaryResponse])
def get_production_costs(
    work_order_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant"))
):
    query = db.query(ProductionCostSummary)
    if work_order_id:
        query = query.filter(ProductionCostSummary.work_order_id == work_order_id)

    rows = query.order_by(ProductionCostSummary.id.desc()).all()
    return [
        ProductionCostSummaryResponse(
            material_cost=r.material_cost,
            labour_cost=r.labour_cost,
            utility_cost=r.utility_cost,
            total_production_cost=r.total_production_cost,
            planned_output=r.planned_output,
            good_output=r.good_output,
            cost_per_packet=r.cost_per_packet,
            yield_variance_pct=r.yield_variance_pct,
            created_at=r.created_at
        ) for r in rows
    ]


@router.get("/reports")
def get_production_reports(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "production"))
):
    completed_wos = db.query(ProductionWorkOrder).options(
        joinedload(ProductionWorkOrder.product),
        joinedload(ProductionWorkOrder.cost_summary),
        joinedload(ProductionWorkOrder.runs),
        joinedload(ProductionWorkOrder.fg_receipts)
    ).filter(ProductionWorkOrder.status == "completed").order_by(ProductionWorkOrder.id.desc()).all()

    reports = []
    for w in completed_wos:
        cs = w.cost_summary
        run = w.runs[0] if w.runs else None
        reports.append({
            "work_order_id": w.id,
            "work_order_number": w.work_order_number,
            "product_name": w.product.name if w.product else "",
            "planned_output": float(w.planned_output_quantity),
            "actual_good_output": float(cs.good_output) if cs else (float(run.good_quantity) if run else 0),
            "yield_variance_pct": float(cs.yield_variance_pct) if cs else 0,
            "material_cost": float(cs.material_cost) if cs else 0,
            "labour_cost": float(cs.labour_cost) if cs else 0,
            "utility_cost": float(cs.utility_cost) if cs else 0,
            "total_production_cost": float(cs.total_production_cost) if cs else 0,
            "cost_per_packet": float(cs.cost_per_packet) if cs else 0,
            "completed_at": w.actual_production_date.isoformat() if w.actual_production_date else w.updated_at.isoformat()
        })

    return reports
