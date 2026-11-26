from decimal import Decimal
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import Role, User, Customer, Product, InventoryItem, BOM, BOMItem, StockLedger, StockBalance, Supplier
from app.security import hash_password

ROLES = {
    "owner": "Business owner with full visibility",
    "admin": "Factory admin and billing desk manager",
    "salesman": "Field sales order entry and catalog viewer",
    "production": "Floor supervisor for BOM and material planning",
    "accountant": "Read-only accounts, stock ledger and audit reviewer"
}

def seed(db: Session):
    roles = {}
    for name, desc in ROLES.items():
        role = db.query(Role).filter_by(name=name).first()
        if not role:
            role = Role(name=name, description=desc)
            db.add(role)
            db.flush()
        roles[name] = role

    demo_users = [
        ("Foodflow Owner", "owner@foodflow.local", "owner"),
        ("Factory Admin", "admin@foodflow.local", "admin"),
        ("Salesman A", "salesman.a@foodflow.local", "salesman"),
        ("Salesman B", "salesman.b@foodflow.local", "salesman"),
        ("Production Supervisor", "production@foodflow.local", "production"),
        ("Senior Accountant", "accountant@foodflow.local", "accountant"),
    ]
    for name, email, role_name in demo_users:
        user = db.query(User).filter_by(email=email).first()
        if not user:
            db.add(User(full_name=name, email=email, password_hash=hash_password("Foodflow@123"), role=roles[role_name]))

    customer_data = [
        ("RET-A", "Retailer A", "retailer", "Tamil Nadu", "33", "33AAAAA0000A1Z5", "12 Cross Cut Rd, Gandhipuram", "K. Ramasamy", "+91 98421 11001", "ramasamy@retaila.com", "Coimbatore"),
        ("DIST-B", "Distributor B", "distributor", "Karnataka", "29", "29BBBBB0000B1Z5", "45 BVK Iyengar Rd, Chickpet", "S. Venkatadri", "+91 94480 22002", "venkat@distributorb.com", "Bangalore"),
    ]
    for code, name, typ, state, state_code, gstin, addr, contact, phone, email, city in customer_data:
        cust = db.query(Customer).filter_by(code=code).first()
        if not cust:
            db.add(Customer(
                code=code, name=name, customer_type=typ, state=state, state_code=state_code,
                gstin=gstin, address=addr, billing_address=addr, shipping_address=addr,
                contact_person=contact, phone=phone, email=email, city=city
            ))
        else:
            cust.contact_person = contact
            cust.phone = phone
            cust.email = email
            cust.city = city
            cust.billing_address = addr
            cust.shipping_address = addr

    # Phase 2 Suppliers
    suppliers_data = [
        ("SUP-FLOUR", "Sri Annapoorna Agro Mills", "V. Natarajan", "+91 94432 55001", "sales@annapoornaagro.com", "14 Mill Road, Pollachi", "Pollachi", "Tamil Nadu", "33AABCS1234F1Z1", "Net 15"),
        ("SUP-PACK", "Kavitha Poly Packs", "M. Saravanan", "+91 98422 66002", "orders@kavithapacks.com", "28 Industrial Estate, Sivakasi", "Sivakasi", "Tamil Nadu", "33AABCK5678P1Z8", "Net 30"),
        ("SUP-OIL", "Coimbatore Oil Refineries", "R. Sundarraj", "+91 97890 77003", "info@cbeoil.com", "92 Trichy Road, Coimbatore", "Coimbatore", "Tamil Nadu", "33AABCC9012R1Z2", "Net 21"),
    ]
    for code, name, contact, phone, email, addr, city, state, gstin, terms in suppliers_data:
        supp = db.query(Supplier).filter_by(code=code).first()
        if not supp:
            db.add(Supplier(
                code=code, name=name, contact_person=contact, phone=phone,
                email=email, address=addr, city=city, state=state,
                gstin=gstin, payment_terms=terms, is_active=True
            ))
        else:
            supp.name = name
            supp.contact_person = contact
            supp.phone = phone
            supp.email = email
            supp.address = addr
            supp.city = city
            supp.state = state
            supp.gstin = gstin
            supp.payment_terms = terms

    product = db.query(Product).filter_by(sku="MUR-200").first()
    if not product:
        product = Product(
            sku="MUR-200", name="Murukku 200 g", pack_size_g=200,
            selling_price=Decimal("50.00"), gst_rate=Decimal("5.00"), hsn_code="190590",
            description="Traditional crunchy South Indian rice flour snack seasoned with cumin and sesame.",
            category="Traditional Snacks", unit="Packet"
        )
        db.add(product)
        db.flush()
    else:
        product.description = "Traditional crunchy South Indian rice flour snack seasoned with cumin and sesame."
        product.category = "Traditional Snacks"
        product.unit = "Packet"

    item_specs = [
        ("FLOUR", "Flour", "raw_material", "kg", Decimal("10"), Decimal("100"), Decimal("42.0000")),
        ("OIL", "Cooking oil", "raw_material", "litre", Decimal("5"), Decimal("30"), Decimal("140.0000")),
        ("SPICE", "Salt and spice mix", "raw_material", "kg", Decimal("1"), Decimal("5"), Decimal("200.0000")),
        ("POUCH-200", "200 g pouch", "packaging", "piece", Decimal("100"), Decimal("500"), Decimal("2.5000")),
        ("CARTON", "Carton (20 packets)", "packaging", "piece", Decimal("5"), Decimal("30"), Decimal("15.0000")),
        ("MUR-200-FG", "Murukku 200 g", "finished_goods", "packet", Decimal("20"), Decimal("50"), Decimal("0")),
    ]
    items = {}
    for code, name, category, unit, reorder, open_qty, open_cost in item_specs:
        item = db.query(InventoryItem).filter_by(code=code).first()
        if not item:
            item = InventoryItem(
                code=code, name=name, category=category, base_unit=unit,
                reorder_level=reorder, opening_quantity=open_qty, opening_unit_cost=open_cost
            )
            db.add(item)
            db.flush()
        else:
            item.opening_quantity = open_qty
            item.opening_unit_cost = open_cost
        items[code] = item

    bom = db.query(BOM).filter_by(product_id=product.id, version=1).first()
    if not bom:
        bom = BOM(product_id=product.id, version=1, batch_yield_packets=200, is_active=True)
        db.add(bom)
        db.flush()
        bom_lines = [
            ("FLOUR", "40", "kg"),
            ("OIL", "10", "litre"),
            ("SPICE", "1.2", "kg"),
            ("POUCH-200", "200", "piece"),
            ("CARTON", "10", "piece")
        ]
        for code, qty, unit in bom_lines:
            db.add(BOMItem(bom_id=bom.id, inventory_item_id=items[code].id, quantity=Decimal(qty), unit=unit))

    opening = [
        ("FLOUR", "100", "42.0000"),
        ("OIL", "30", "140.0000"),
        ("SPICE", "5", "200.0000"),
        ("POUCH-200", "500", "2.5000"),
        ("CARTON", "30", "15.0000"),
        ("MUR-200-FG", "50", "0")
    ]
    for code, qty, rate in opening:
        item = items[code]
        amount = Decimal(qty)
        rate_dec = Decimal(rate)
        exists = db.query(StockLedger).filter_by(source_type="opening_balance", source_id=f"BENCH-{code}").first()
        if not exists:
            db.add(StockLedger(
                inventory_item_id=item.id,
                movement_type="receipt",
                quantity_delta=amount,
                unit_cost=rate_dec,
                source_type="opening_balance",
                source_id=f"BENCH-{code}",
                notes="NIT Trichy benchmark opening stock"
            ))
            balance = db.query(StockBalance).filter_by(inventory_item_id=item.id).first()
            if not balance:
                balance = StockBalance(inventory_item_id=item.id, quantity=amount, avg_cost=rate_dec)
                db.add(balance)
            else:
                balance.quantity += amount
                balance.avg_cost = rate_dec
        else:
            balance = db.query(StockBalance).filter_by(inventory_item_id=item.id).first()
            if balance and balance.avg_cost == Decimal("0"):
                balance.avg_cost = rate_dec

    db.commit()

if __name__ == "__main__":
    with SessionLocal() as session:
        seed(session)
    print("FOODFLOW benchmark master data seeded successfully.")
