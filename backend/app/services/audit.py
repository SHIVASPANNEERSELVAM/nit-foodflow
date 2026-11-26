import json
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models import AuditLog

def record_audit(
    db: Session,
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str | int,
    details: str | dict = ""
):
    """
    Append-only audit logging helper.
    """
    if isinstance(details, dict):
        details_str = json.dumps(details, default=str)
    else:
        details_str = str(details)

    log_entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=details_str,
        created_at=datetime.now(timezone.utc)
    )
    db.add(log_entry)
    db.flush()
    return log_entry
