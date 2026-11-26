"""Phase 8: Operational Workflow Automation & Advanced Audit/Compliance Service."""

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.models import (
    User,
    AuditLog,
    InventoryBatch,
    OperatingExpense,
    SupplierInvoice,
    WorkflowRule,
    WorkflowExecution,
)
from app.services.alerts import evaluate_alerts, _upsert_alert
from app.services.planning import generate_purchase_suggestions
from app.services.audit import record_audit


DEFAULT_WORKFLOW_RULES = [
    {
        "rule_code": "INV_LOW_STOCK_SUGGESTION",
        "name": "Auto-Generate Purchase Suggestions on Low Stock / Shortages",
        "category": "inventory",
        "trigger_condition": "stock <= reorder_level OR plan_shortage > 0",
        "action_type": "generate_purchase_suggestions",
    },
    {
        "rule_code": "INV_EXPIRY_ALERT",
        "name": "Flag Batches Approaching Expiry & Quarantine Expired Batches",
        "category": "inventory",
        "trigger_condition": "batch.expiry_date <= today + warning_days",
        "action_type": "evaluate_batch_expiry",
    },
    {
        "rule_code": "FIN_SUPPLIER_DUE_REMINDER",
        "name": "Alert on Approaching or Overdue Supplier Invoices",
        "category": "finance",
        "trigger_condition": "supplier_invoice.due_date <= today + 7d",
        "action_type": "evaluate_supplier_dues",
    },
    {
        "rule_code": "FIN_EXPENSE_APPROVAL_NOTIFY",
        "name": "Notify Approvers for Pending Operating Expenses",
        "category": "finance",
        "trigger_condition": "operating_expense.approval_status == pending_approval",
        "action_type": "notify_pending_expenses",
    },
    {
        "rule_code": "OPS_SMART_ALERTS_SYNC",
        "name": "Evaluate Production Yield, Sales Dispatch & Receivable Alerts",
        "category": "production",
        "trigger_condition": "yield < 95% OR dispatch_shortage OR overdue_receivable",
        "action_type": "evaluate_smart_alerts",
    },
]


def seed_default_workflow_rules(db: Session) -> List[WorkflowRule]:
    for r in DEFAULT_WORKFLOW_RULES:
        existing = db.query(WorkflowRule).filter(WorkflowRule.rule_code == r["rule_code"]).first()
        if not existing:
            db.add(WorkflowRule(**r, is_enabled=True))
    db.commit()
    return db.query(WorkflowRule).order_by(WorkflowRule.id).all()


def _run_single_rule(db: Session, rule: WorkflowRule, current_user: User) -> WorkflowExecution:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if not rule.is_enabled:
        ex = WorkflowExecution(rule_id=rule.id, status="skipped", items_affected=0, summary="Rule is disabled", executed_by=current_user.id)
        db.add(ex)
        return ex

    try:
        affected = 0
        summary = ""
        if rule.rule_code == "INV_LOW_STOCK_SUGGESTION":
            res = generate_purchase_suggestions(db, current_user)
            affected = res["created_count"]
            summary = f"Generated {affected} new purchase suggestion(s)"
        elif rule.rule_code == "INV_EXPIRY_ALERT":
            batches = db.query(InventoryBatch).filter(InventoryBatch.available_quantity > 0, InventoryBatch.expiry_date.isnot(None)).all()
            for b in batches:
                days = (b.expiry_date.date() - now.date()).days
                if days < 0 and b.batch_status != "expired":
                    b.batch_status = "expired"
                    _upsert_alert(
                        db, alert_type="batch_expired", category="inventory", priority="critical",
                        title=f"Expired Batch Flagged: {b.batch_number}",
                        description=f"Batch {b.batch_number} expired on {b.expiry_date.date().isoformat()} ({b.available_quantity} {b.unit} remaining). Quarantine/write-off required.",
                        suggested_action="Initiate Expiry Quarantine or Write-Off.",
                        source_type="inventory_batch", source_id=str(b.id), assigned_role="admin",
                    )
                    affected += 1
                elif 0 <= days <= 30:
                    res = _upsert_alert(
                        db, alert_type="batch_near_expiry", category="inventory", priority="high" if days <= 7 else "medium",
                        title=f"Batch Expiring Soon: {b.batch_number} ({days}d)",
                        description=f"Batch {b.batch_number} expires in {days} day(s) ({b.available_quantity} {b.unit} remaining).",
                        suggested_action="Prioritize via FEFO dispatch/production.",
                        source_type="inventory_batch", source_id=str(b.id), assigned_role="admin",
                    )
                    if res:
                        affected += 1
            summary = f"Flagged {affected} batch expiry item(s)"
        elif rule.rule_code == "FIN_SUPPLIER_DUE_REMINDER":
            due_cutoff = now + timedelta(days=7)
            invs = db.query(SupplierInvoice).options(joinedload(SupplierInvoice.supplier)).filter(SupplierInvoice.outstanding_amount > 0, SupplierInvoice.due_date <= due_cutoff).all()
            for inv in invs:
                res = _upsert_alert(
                    db, alert_type="supplier_invoice_due", category="finance", priority="high" if inv.due_date < now else "medium",
                    title=f"Supplier Invoice Due: {inv.invoice_number}",
                    description=f"Supplier {inv.supplier.name if inv.supplier else ''} invoice {inv.invoice_number} due {inv.due_date.date().isoformat()} (Outstanding INR {inv.outstanding_amount}).",
                    suggested_action="Schedule supplier payment.",
                    source_type="supplier_invoice", source_id=str(inv.id), assigned_role="accountant",
                )
                if res:
                    affected += 1
            summary = f"Created {affected} supplier due reminder(s)"
        elif rule.rule_code == "FIN_EXPENSE_APPROVAL_NOTIFY":
            pending = db.query(OperatingExpense).filter(OperatingExpense.approval_status == "pending_approval").all()
            for exp in pending:
                res = _upsert_alert(
                    db, alert_type="expense_pending_approval", category="finance", priority="medium",
                    title=f"Expense Pending Approval: {exp.expense_number}",
                    description=f"{exp.category.title()} expense {exp.expense_number} for INR {exp.total_amount} awaits approval.",
                    suggested_action="Review and approve/reject in Operating Expenses.",
                    source_type="operating_expense", source_id=str(exp.id), assigned_role="owner",
                )
                if res:
                    affected += 1
            summary = f"Notified {affected} pending expense(s)"
        elif rule.rule_code == "OPS_SMART_ALERTS_SYNC":
            res = evaluate_alerts(db, current_user)
            affected = res["new_alerts_created"]
            summary = f"Evaluated operational alerts ({affected} new)"
        else:
            summary = "Rule executed"

        rule.last_run_at = now
        ex = WorkflowExecution(rule_id=rule.id, status="success", items_affected=affected, summary=summary, executed_by=current_user.id)
        db.add(ex)
        return ex
    except Exception as exc:
        ex = WorkflowExecution(rule_id=rule.id, status="failed", items_affected=0, summary="Execution failed", error_message=str(exc), executed_by=current_user.id)
        db.add(ex)
        return ex


def evaluate_workflow_rules(db: Session, current_user: User, rule_id: Optional[int] = None) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin", "accountant", "production"}:
        raise HTTPException(status_code=403, detail="Not authorized to evaluate workflow rules")

    rules = seed_default_workflow_rules(db)
    if rule_id:
        rules = [r for r in rules if r.id == rule_id]
        if not rules:
            raise HTTPException(status_code=404, detail="Workflow rule not found")

    executions = []
    for r in rules:
        ex = _run_single_rule(db, r, current_user)
        db.flush()
        executions.append({
            "execution_id": ex.id,
            "rule_code": r.rule_code,
            "status": ex.status,
            "items_affected": ex.items_affected,
            "summary": ex.summary,
            "error_message": ex.error_message,
        })

    record_audit(
        db=db, user_id=current_user.id, action="WORKFLOW_RULE_EXECUTION", entity_type="workflow_rule",
        entity_id=rule_id or "ALL", details={"executions_count": len(executions)},
    )
    db.commit()
    return {"executed": len(executions), "results": executions}


def toggle_workflow_rule(db: Session, rule_id: int, is_enabled: bool, current_user: User) -> Dict[str, Any]:
    if current_user.role.name not in {"owner"}:
        raise HTTPException(status_code=403, detail="Only Owner can enable or disable workflow rules")
    rule = db.query(WorkflowRule).filter(WorkflowRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Workflow rule not found")
    rule.is_enabled = is_enabled
    db.commit()
    return {"id": rule.id, "rule_code": rule.rule_code, "is_enabled": rule.is_enabled}


def retry_workflow_execution(db: Session, execution_id: int, current_user: User) -> Dict[str, Any]:
    if current_user.role.name not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only Owner or Admin can retry workflow executions")
    ex = db.query(WorkflowExecution).filter(WorkflowExecution.id == execution_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Workflow execution not found")
    return evaluate_workflow_rules(db, current_user, rule_id=ex.rule_id)
