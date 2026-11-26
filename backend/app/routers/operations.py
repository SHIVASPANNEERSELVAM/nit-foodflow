"""Phase 8: Batch Traceability, Expiry/FEFO, MRP Planning, Purchase Planning, Supplier Intelligence, Expenses, Supplier AP & Workflow Automation Router."""

from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies import require_roles, get_current_user
from app.models import (
    User,
    InventoryItem,
    InventoryBatch,
    ExpiryAction,
    ProductionPlan,
    ProductionPlanMaterial,
    PurchaseSuggestion,
    OperatingExpense,
    SupplierInvoice,
    SupplierPayment,
    WorkflowRule,
    WorkflowExecution,
)
from app.services import batches, planning, accounting_ops, automation

router = APIRouter(prefix="/api/ops", tags=["Phase 8: Advanced Manufacturing Operations & Automation"])


# ============================================================
# Schemas
# ============================================================

class BatchCreateRequest(BaseModel):
    batch_number: str
    inventory_item_id: int
    supplier_id: Optional[int] = None
    purchase_id: Optional[int] = None
    goods_receipt_ref: str = ""
    manufacturing_date: Optional[str] = None
    expiry_date: Optional[str] = None
    initial_quantity: float = Field(gt=0)
    unit: Optional[str] = None
    unit_cost: float = Field(default=0, ge=0)
    quality_status: str = "approved"
    notes: str = ""


class BatchConsumeRequest(BaseModel):
    quantity: float = Field(gt=0)
    source_type: str = "production_issue"
    source_id: str
    work_order_id: Optional[int] = None
    notes: str = ""


class FGBatchCreateRequest(BaseModel):
    work_order_id: int
    batch_number: str
    good_quantity: float = Field(gt=0)
    rejected_quantity: float = Field(default=0, ge=0)
    expiry_date: Optional[str] = None


class FEFOAllocateRequest(BaseModel):
    inventory_item_id: int
    quantity_needed: float = Field(gt=0)
    reference_type: str = "sales_order"
    reference_id: str
    override_batch_id: Optional[int] = None
    override_reason: str = ""


class ExpiryActionRequest(BaseModel):
    batch_id: int
    action_type: str  # quarantine, write_off
    quantity: float = Field(gt=0)
    reason: str = Field(min_length=3)


class ProductionPlanCreateRequest(BaseModel):
    product_id: int
    target_quantity: float = Field(gt=0)
    target_date: str
    capacity_notes: str = ""


class ConvertSuggestionsRequest(BaseModel):
    suggestion_ids: List[int]
    supplier_id: int


class ExpenseCreateRequest(BaseModel):
    expense_date: Optional[str] = None
    category: str
    description: str = ""
    amount: float = Field(gt=0)
    tax_amount: float = Field(default=0, ge=0)
    payment_method: str = "bank_transfer"
    supplier_id: Optional[int] = None
    payee_name: str = ""
    reference_document: str = ""
    submit_for_approval: bool = True


class SupplierInvoiceCreateRequest(BaseModel):
    invoice_number: str
    supplier_id: int
    purchase_id: Optional[int] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    taxable_amount: float = Field(gt=0)
    tax_amount: float = Field(default=0, ge=0)
    notes: str = ""


class SupplierPaymentAllocLine(BaseModel):
    supplier_invoice_id: int
    allocated_amount: float = Field(gt=0)


class SupplierPaymentCreateRequest(BaseModel):
    supplier_id: int
    payment_date: Optional[str] = None
    amount_paid: float = Field(gt=0)
    payment_method: str = "bank_transfer"
    transaction_reference: str = ""
    notes: str = ""
    allocations: List[SupplierPaymentAllocLine] = []


# ============================================================
# 1. Batch & Expiry Endpoints
# ============================================================

@router.get("/batches")
def list_batches(
    item_id: int | None = None,
    supplier_id: int | None = None,
    expiry_category: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant")),
):
    return batches.list_batches_with_expiry(db, item_id=item_id, supplier_id=supplier_id, expiry_category=expiry_category, search=search)


@router.post("/batches", status_code=201)
def create_batch(
    payload: BatchCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production")),
):
    b = batches.create_batch(db, payload.model_dump(), current_user)
    return {"id": b.id, "batch_number": b.batch_number, "available_quantity": float(b.available_quantity), "batch_status": b.batch_status}


@router.post("/batches/{batch_id}/consume")
def consume_batch(
    batch_id: int,
    payload: BatchConsumeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production")),
):
    b = batches.consume_batch(
        db,
        batch_id=batch_id,
        quantity=Decimal(str(payload.quantity)),
        source_type=payload.source_type,
        source_id=payload.source_id,
        current_user=current_user,
        work_order_id=payload.work_order_id,
        notes=payload.notes,
    )
    return {"id": b.id, "batch_number": b.batch_number, "available_quantity": float(b.available_quantity), "batch_status": b.batch_status}


@router.post("/batches/finished-goods", status_code=201)
def create_fg_batch(
    payload: FGBatchCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production")),
):
    return batches.create_finished_goods_batch_record(
        db,
        work_order_id=payload.work_order_id,
        batch_number=payload.batch_number,
        good_quantity=Decimal(str(payload.good_quantity)),
        rejected_quantity=Decimal(str(payload.rejected_quantity)),
        expiry_date=batches._parse_dt(payload.expiry_date),
        current_user=current_user,
    )


@router.get("/batches/{batch_id}/genealogy")
def batch_genealogy(
    batch_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant")),
):
    return batches.get_batch_genealogy(db, batch_id)


@router.post("/batches/allocate-fefo")
def allocate_fefo(
    payload: FEFOAllocateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production")),
):
    allocs = batches.allocate_batches_fefo(
        db,
        inventory_item_id=payload.inventory_item_id,
        quantity_needed=Decimal(str(payload.quantity_needed)),
        reference_type=payload.reference_type,
        reference_id=payload.reference_id,
        current_user=current_user,
        override_batch_id=payload.override_batch_id,
        override_reason=payload.override_reason,
    )
    return {"allocations": allocs}


@router.get("/expiry/actions")
def list_expiry_actions(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production", "accountant")),
):
    acts = db.query(ExpiryAction).options(joinedload(ExpiryAction.batch)).order_by(desc(ExpiryAction.id)).all()
    return [
        {
            "id": a.id,
            "batch_id": a.batch_id,
            "batch_number": a.batch.batch_number if a.batch else "",
            "action_type": a.action_type,
            "quantity": float(a.quantity),
            "reason": a.reason,
            "approval_status": a.approval_status,
            "stock_ledger_ref": a.stock_ledger_ref,
            "created_at": a.created_at.isoformat(),
        }
        for a in acts
    ]


@router.post("/expiry/actions", status_code=201)
def request_expiry_action(
    payload: ExpiryActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production")),
):
    act = batches.request_expiry_action(
        db,
        batch_id=payload.batch_id,
        action_type=payload.action_type,
        quantity=Decimal(str(payload.quantity)),
        reason=payload.reason,
        current_user=current_user,
    )
    return {"id": act.id, "approval_status": act.approval_status}


@router.post("/expiry/actions/{action_id}/approve")
def approve_expiry_action(
    action_id: int,
    approve: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin")),
):
    return batches.approve_expiry_action(db, action_id, approve, current_user)


# ============================================================
# 2. Production Planning, MRP & Purchase Planning
# ============================================================

@router.get("/production-plans")
def list_production_plans(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    plans = db.query(ProductionPlan).options(joinedload(ProductionPlan.product), joinedload(ProductionPlan.materials).joinedload(ProductionPlanMaterial.inventory_item)).order_by(desc(ProductionPlan.id)).all()
    return [
        {
            "id": p.id,
            "plan_number": p.plan_number,
            "product_name": p.product.name if p.product else "",
            "target_quantity": float(p.target_quantity),
            "target_date": p.target_date.isoformat(),
            "status": p.status,
            "estimated_material_cost": float(p.estimated_material_cost),
            "work_order_id": p.work_order_id,
            "has_shortage": any(m.shortage_quantity > 0 for m in p.materials),
            "materials": [
                {
                    "item_name": m.inventory_item.name if m.inventory_item else "",
                    "required_quantity": float(m.required_quantity),
                    "available_quantity": float(m.available_quantity),
                    "reserved_quantity": float(m.reserved_quantity),
                    "shortage_quantity": float(m.shortage_quantity),
                    "unit": m.unit,
                }
                for m in p.materials
            ],
        }
        for p in plans
    ]


@router.post("/production-plans", status_code=201)
def create_plan(
    payload: ProductionPlanCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production")),
):
    return planning.create_production_plan(db, payload.model_dump(), current_user)


@router.post("/production-plans/{plan_id}/approve")
def approve_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin")),
):
    return planning.approve_production_plan(db, plan_id, current_user)


@router.post("/production-plans/{plan_id}/reserve")
def reserve_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production")),
):
    return planning.reserve_plan_materials(db, plan_id, current_user)


@router.post("/production-plans/{plan_id}/convert-to-work-order")
def convert_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production")),
):
    return planning.convert_plan_to_work_order(db, plan_id, current_user)


@router.get("/production-calendar")
def production_calendar(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    return planning.get_production_calendar(db)


@router.get("/purchase-suggestions")
def list_purchase_suggestions(
    status: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "production")),
):
    q = db.query(PurchaseSuggestion).options(joinedload(PurchaseSuggestion.inventory_item), joinedload(PurchaseSuggestion.preferred_supplier))
    if status and status != "all":
        q = q.filter(PurchaseSuggestion.status == status)
    sugs = q.order_by(desc(PurchaseSuggestion.id)).all()
    return [
        {
            "id": s.id,
            "suggestion_number": s.suggestion_number,
            "inventory_item_id": s.inventory_item_id,
            "item_code": s.inventory_item.code if s.inventory_item else "",
            "item_name": s.inventory_item.name if s.inventory_item else "",
            "unit": s.inventory_item.base_unit if s.inventory_item else "",
            "source_type": s.source_type,
            "required_quantity": float(s.required_quantity),
            "safety_stock": float(s.safety_stock),
            "available_eligible_stock": float(s.available_eligible_stock),
            "incoming_po_quantity": float(s.incoming_po_quantity),
            "recommended_quantity": float(s.recommended_quantity),
            "preferred_supplier_id": s.preferred_supplier_id,
            "preferred_supplier_name": s.preferred_supplier.name if s.preferred_supplier else None,
            "last_purchase_price": float(s.last_purchase_price),
            "avg_purchase_price": float(s.avg_purchase_price),
            "lead_time_days": s.lead_time_days,
            "priority": s.priority,
            "status": s.status,
            "converted_po_id": s.converted_po_id,
        }
        for s in sugs
    ]


@router.post("/purchase-suggestions/generate")
def generate_suggestions(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "production")),
):
    return planning.generate_purchase_suggestions(db, current_user)


@router.post("/purchase-suggestions/convert-to-po")
def convert_suggestions(
    payload: ConvertSuggestionsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin")),
):
    return planning.convert_suggestions_to_draft_po(db, payload.suggestion_ids, payload.supplier_id, current_user)


@router.get("/suppliers/performance")
def supplier_performance(
    supplier_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    return planning.get_supplier_performance(db, supplier_id=supplier_id)


# ============================================================
# 3. Operating Expenses & Supplier Accounts Payable
# ============================================================

@router.get("/expenses")
def list_expenses(
    category: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    q = db.query(OperatingExpense).options(joinedload(OperatingExpense.supplier))
    if category and category != "all":
        q = q.filter(OperatingExpense.category == category)
    if status and status != "all":
        q = q.filter(OperatingExpense.approval_status == status)
    exps = q.order_by(desc(OperatingExpense.expense_date), desc(OperatingExpense.id)).all()
    return [
        {
            "id": e.id,
            "expense_number": e.expense_number,
            "expense_date": e.expense_date.isoformat(),
            "category": e.category,
            "description": e.description,
            "amount": float(e.amount),
            "tax_amount": float(e.tax_amount),
            "total_amount": float(e.total_amount),
            "payment_method": e.payment_method,
            "payee_name": e.payee_name or (e.supplier.name if e.supplier else ""),
            "reference_document": e.reference_document,
            "approval_status": e.approval_status,
        }
        for e in exps
    ]


@router.post("/expenses", status_code=201)
def create_expense(
    payload: ExpenseCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "accountant")),
):
    e = accounting_ops.create_operating_expense(db, payload.model_dump(), current_user)
    return {"id": e.id, "expense_number": e.expense_number, "total_amount": float(e.total_amount), "approval_status": e.approval_status}


@router.post("/expenses/{expense_id}/approve")
def approve_expense(
    expense_id: int,
    approve: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "accountant")),
):
    e = accounting_ops.approve_or_reject_expense(db, expense_id, approve, current_user)
    return {"id": e.id, "approval_status": e.approval_status}


@router.post("/expenses/{expense_id}/mark-paid")
def pay_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "accountant")),
):
    e = accounting_ops.mark_expense_paid(db, expense_id, current_user)
    return {"id": e.id, "approval_status": e.approval_status}


@router.get("/supplier-invoices")
def list_supplier_invoices(
    supplier_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant")),
):
    q = db.query(SupplierInvoice).options(joinedload(SupplierInvoice.supplier))
    if supplier_id:
        q = q.filter(SupplierInvoice.supplier_id == supplier_id)
    invs = q.order_by(desc(SupplierInvoice.invoice_date)).all()
    return [
        {
            "id": i.id,
            "invoice_number": i.invoice_number,
            "supplier_id": i.supplier_id,
            "supplier_name": i.supplier.name if i.supplier else "",
            "invoice_date": i.invoice_date.isoformat(),
            "due_date": i.due_date.isoformat(),
            "taxable_amount": float(i.taxable_amount),
            "tax_amount": float(i.tax_amount),
            "total_amount": float(i.total_amount),
            "paid_amount": float(i.paid_amount),
            "outstanding_amount": float(i.outstanding_amount),
            "status": i.status,
        }
        for i in invs
    ]


@router.post("/supplier-invoices", status_code=201)
def create_supplier_invoice(
    payload: SupplierInvoiceCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "accountant")),
):
    i = accounting_ops.create_supplier_invoice(db, payload.model_dump(), current_user)
    return {"id": i.id, "invoice_number": i.invoice_number, "outstanding_amount": float(i.outstanding_amount), "status": i.status}


@router.get("/supplier-payments")
def list_supplier_payments(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "accountant")),
):
    pays = db.query(SupplierPayment).options(joinedload(SupplierPayment.supplier)).order_by(desc(SupplierPayment.payment_date)).all()
    return [
        {
            "id": p.id,
            "payment_number": p.payment_number,
            "supplier_name": p.supplier.name if p.supplier else "",
            "payment_date": p.payment_date.isoformat(),
            "amount_paid": float(p.amount_paid),
            "allocated_amount": float(p.allocated_amount),
            "unallocated_amount": float(p.unallocated_amount),
            "payment_method": p.payment_method,
            "transaction_reference": p.transaction_reference,
        }
        for p in pays
    ]


@router.post("/supplier-payments", status_code=201)
def record_supplier_payment(
    payload: SupplierPaymentCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "accountant")),
):
    p = accounting_ops.record_supplier_payment(db, payload.model_dump(), current_user)
    return {
        "id": p.id,
        "payment_number": p.payment_number,
        "amount_paid": float(p.amount_paid),
        "allocated_amount": float(p.allocated_amount),
        "unallocated_amount": float(p.unallocated_amount),
    }


@router.get("/supplier-payables/ageing")
def supplier_ap_ageing(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "accountant")),
):
    return accounting_ops.get_supplier_ap_ageing(db)


# ============================================================
# 4. Operational Workflow Automation
# ============================================================

@router.get("/workflows/rules")
def list_workflow_rules(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "production")),
):
    rules = automation.seed_default_workflow_rules(db)
    return [
        {
            "id": r.id,
            "rule_code": r.rule_code,
            "name": r.name,
            "category": r.category,
            "trigger_condition": r.trigger_condition,
            "action_type": r.action_type,
            "is_enabled": r.is_enabled,
            "last_run_at": r.last_run_at.isoformat() if r.last_run_at else None,
        }
        for r in rules
    ]


@router.post("/workflows/evaluate")
def evaluate_workflows(
    rule_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin", "accountant", "production")),
):
    return automation.evaluate_workflow_rules(db, current_user, rule_id=rule_id)


@router.post("/workflows/rules/{rule_id}/toggle")
def toggle_rule(
    rule_id: int,
    is_enabled: bool,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner")),
):
    return automation.toggle_workflow_rule(db, rule_id, is_enabled, current_user)


@router.get("/workflows/executions")
def list_workflow_executions(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant", "production")),
):
    execs = db.query(WorkflowExecution).options(joinedload(WorkflowExecution.rule)).order_by(desc(WorkflowExecution.id)).limit(50).all()
    return [
        {
            "id": ex.id,
            "rule_id": ex.rule_id,
            "rule_code": ex.rule.rule_code if ex.rule else "",
            "rule_name": ex.rule.name if ex.rule else "",
            "status": ex.status,
            "items_affected": ex.items_affected,
            "summary": ex.summary,
            "error_message": ex.error_message,
            "executed_at": ex.executed_at.isoformat(),
        }
        for ex in execs
    ]


@router.post("/workflows/executions/{execution_id}/retry")
def retry_execution(
    execution_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin")),
):
    return automation.retry_workflow_execution(db, execution_id, current_user)
