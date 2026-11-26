import time
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session, joinedload
from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, TokenResponse
from app.security import verify_password, create_access_token
from app.dependencies import get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# Sliding-window failed-login tracker per client IP (60-second window)
_FAILED_LOGINS: dict[str, list[float]] = defaultdict(list)


def _check_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    window = 60.0
    recent = [t for t in _FAILED_LOGINS[client_ip] if now - t < window]
    _FAILED_LOGINS[client_ip] = recent
    if len(recent) >= settings.auth_rate_limit_max:
        raise HTTPException(
            status_code=429,
            detail="Too many failed login attempts. Please wait 60 seconds and try again.",
        )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)

    user = db.query(User).options(joinedload(User.role)).filter(User.email == payload.email).first()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        _FAILED_LOGINS[client_ip].append(time.monotonic())
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    _FAILED_LOGINS[client_ip].clear()
    return TokenResponse(access_token=create_access_token(user.email))


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role.name}
