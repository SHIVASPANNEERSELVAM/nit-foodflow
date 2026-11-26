from decimal import Decimal, ROUND_HALF_UP

def calculate_weighted_average_cost(
    old_qty: Decimal,
    old_avg_cost: Decimal,
    purchased_qty: Decimal,
    purchase_rate: Decimal
) -> Decimal:
    """
    Weighted Average Cost Formula:
    New average cost = ((Old quantity * Old average cost) + (Purchased quantity * Purchase rate))
                       / (Old quantity + Purchased quantity)

    All calculations strictly use Decimal precision.
    """
    old_qty = Decimal(str(old_qty))
    old_avg_cost = Decimal(str(old_avg_cost))
    purchased_qty = Decimal(str(purchased_qty))
    purchase_rate = Decimal(str(purchase_rate))

    if purchased_qty <= Decimal("0"):
        return old_avg_cost

    new_total_qty = old_qty + purchased_qty
    if new_total_qty <= Decimal("0"):
        return Decimal("0.0000")

    # If opening/old quantity was 0 or negative, the new average cost is simply the purchase rate
    if old_qty <= Decimal("0"):
        return purchase_rate.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    total_value = (old_qty * old_avg_cost) + (purchased_qty * purchase_rate)
    new_avg = total_value / new_total_qty
    return new_avg.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
