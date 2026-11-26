from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Customer, User
from app.schemas import CustomerCreate, CustomerUpdate, CustomerResponse
from app.dependencies import require_roles
from app.services.audit import record_audit

router = APIRouter(prefix="/api/customers", tags=["Customers Master"])

@router.get("", response_model=list[CustomerResponse])
def list_customers(
    search: str | None = None,
    customer_type: str | None = None,
    is_active: bool | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "salesman", "accountant"))
):
    query = db.query(Customer)
    if search:
        s = f"%{search.strip()}%"
        query = query.filter((Customer.name.ilike(s)) | (Customer.code.ilike(s)) | (Customer.city.ilike(s)))
    if customer_type:
        query = query.filter(Customer.customer_type == customer_type)
    if is_active is not None:
        query = query.filter(Customer.is_active == is_active)
    return query.order_by(Customer.name).all()

@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "admin", "salesman", "accountant"))
):
    cust = db.query(Customer).filter(Customer.id == customer_id).first()
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found")
    return cust

@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    existing = db.query(Customer).filter(Customer.code == payload.code.strip().upper()).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Customer with code '{payload.code}' already exists.")

    cust = Customer(
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        customer_type=payload.customer_type.strip(),
        state=payload.state.strip(),
        state_code=payload.state_code.strip(),
        gstin=payload.gstin.strip() if payload.gstin else None,
        address=payload.address.strip(),
        contact_person=payload.contact_person.strip(),
        phone=payload.phone.strip(),
        email=payload.email.strip(),
        billing_address=payload.billing_address.strip() or payload.address.strip(),
        shipping_address=payload.shipping_address.strip() or payload.address.strip(),
        city=payload.city.strip(),
        is_active=payload.is_active
    )
    db.add(cust)
    db.flush()

    record_audit(
        db=db,
        user_id=current_user.id,
        action="CREATE_CUSTOMER",
        entity_type="customer",
        entity_id=cust.id,
        details={"code": cust.code, "name": cust.name, "state": cust.state, "type": cust.customer_type}
    )
    db.commit()
    db.refresh(cust)
    return cust

@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    cust = db.query(Customer).filter(Customer.id == customer_id).first()
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found")

    changed = {}
    if payload.name is not None:
        changed["name"] = {"old": cust.name, "new": payload.name.strip()}
        cust.name = payload.name.strip()
    if payload.customer_type is not None:
        cust.customer_type = payload.customer_type.strip()
    if payload.state is not None:
        cust.state = payload.state.strip()
    if payload.state_code is not None:
        cust.state_code = payload.state_code.strip()
    if payload.gstin is not None:
        cust.gstin = payload.gstin.strip() if payload.gstin else None
    if payload.address is not None:
        cust.address = payload.address.strip()
    if payload.contact_person is not None:
        cust.contact_person = payload.contact_person.strip()
    if payload.phone is not None:
        cust.phone = payload.phone.strip()
    if payload.email is not None:
        cust.email = payload.email.strip()
    if payload.billing_address is not None:
        cust.billing_address = payload.billing_address.strip()
    if payload.shipping_address is not None:
        cust.shipping_address = payload.shipping_address.strip()
    if payload.city is not None:
        cust.city = payload.city.strip()
    if payload.is_active is not None:
        changed["is_active"] = {"old": cust.is_active, "new": payload.is_active}
        cust.is_active = payload.is_active

    record_audit(
        db=db,
        user_id=current_user.id,
        action="UPDATE_CUSTOMER",
        entity_type="customer",
        entity_id=cust.id,
        details=changed
    )
    db.commit()
    db.refresh(cust)
    return cust

@router.patch("/{customer_id}/status", response_model=CustomerResponse)
def toggle_customer_status(
    customer_id: int,
    is_active: bool,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "admin"))
):
    cust = db.query(Customer).filter(Customer.id == customer_id).first()
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found")
    cust.is_active = is_active
    record_audit(
        db=db,
        user_id=current_user.id,
        action="TOGGLE_CUSTOMER_STATUS",
        entity_type="customer",
        entity_id=cust.id,
        details={"is_active": is_active}
    )
    db.commit()
    db.refresh(cust)
    return cust
