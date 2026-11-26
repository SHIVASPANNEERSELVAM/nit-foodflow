from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import AuditLog, User
from app.schemas import AuditLogResponse
from app.dependencies import require_roles

router = APIRouter(prefix="/api/audit-logs", tags=["Audit Trail"])

@router.get("", response_model=list[AuditLogResponse])
def list_audit_logs(
    entity_type: str | None = None,
    action: str | None = None,
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "accountant"))
):
    query = db.query(AuditLog)
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action.strip()}%"))

    logs = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    users = {u.id: u.full_name for u in db.query(User).all()}

    return [
        AuditLogResponse(
            id=log.id,
            user_id=log.user_id,
            user_name=users.get(log.user_id, "System"),
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            details=log.details or "",
            created_at=log.created_at
        )
        for log in logs
    ]
