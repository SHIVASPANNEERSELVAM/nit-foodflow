from decimal import Decimal, ROUND_HALF_UP

SELLER_STATE = "Tamil Nadu"
SELLER_STATE_CODE = "33"
SELLER_GSTIN = "33AAAAF1234F1Z5"
SELLER_NAME = "FOODFLOW Packaged Foods Pvt Ltd"
SELLER_ADDRESS = "Plot 12, Food Processing SEZ, Tiruchirappalli, Tamil Nadu 620015"


def is_interstate_supply(customer_state_code: str) -> bool:
    """
    Returns True if customer state code is different from Tamil Nadu (33).
    """
    clean_code = str(customer_state_code or "").strip()
    return clean_code != SELLER_STATE_CODE


def calculate_line_gst(
    quantity: Decimal,
    unit_price: Decimal,
    discount: Decimal = Decimal("0"),
    gst_rate: Decimal = Decimal("5.00"),
    customer_state_code: str = "33"
) -> dict:
    """
    Calculates line-level taxable amount, CGST, SGST, IGST, and line total.
    """
    gross = (quantity * unit_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    taxable = max(Decimal("0.00"), gross - discount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    interstate = is_interstate_supply(customer_state_code)

    if interstate:
        cgst_rate = Decimal("0.00")
        sgst_rate = Decimal("0.00")
        igst_rate = gst_rate

        cgst_amount = Decimal("0.00")
        sgst_amount = Decimal("0.00")
        igst_amount = ((taxable * igst_rate) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        tax_amount = igst_amount
    else:
        half_rate = (gst_rate / Decimal("2")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        cgst_rate = half_rate
        sgst_rate = half_rate
        igst_rate = Decimal("0.00")

        cgst_amount = ((taxable * cgst_rate) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        sgst_amount = ((taxable * sgst_rate) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        igst_amount = Decimal("0.00")
        tax_amount = cgst_amount + sgst_amount

    line_total = (taxable + tax_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return {
        "gross_amount": gross,
        "discount": discount,
        "taxable_amount": taxable,
        "is_interstate": interstate,
        "gst_rate": gst_rate,
        "cgst_rate": cgst_rate,
        "cgst_amount": cgst_amount,
        "sgst_rate": sgst_rate,
        "sgst_amount": sgst_amount,
        "igst_rate": igst_rate,
        "igst_amount": igst_amount,
        "tax_amount": tax_amount,
        "line_total": line_total
    }


def number_to_words_inr(amount: Decimal) -> str:
    """
    Converts Indian Rupee amount to words in Lakhs/Crores format.
    """
    units = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
             "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen",
             "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    def convert_two_digit(n: int) -> str:
        if n == 0:
            return ""
        if n < 20:
            return units[n]
        return (tens[n // 10] + " " + units[n % 10]).strip()

    def convert_three_digit(n: int) -> str:
        h = n // 100
        r = n % 100
        res = ""
        if h > 0:
            res += units[h] + " Hundred"
            if r > 0:
                res += " and "
        if r > 0:
            res += convert_two_digit(r)
        return res

    amt_int = int(amount)
    paisa = int((amount - amt_int) * 100)

    if amt_int == 0:
        words = "Zero Rupees"
    else:
        crores = amt_int // 10000000
        amt_int %= 10000000
        lakhs = amt_int // 100000
        amt_int %= 100000
        thousands = amt_int // 1000
        amt_int %= 1000
        hundreds = amt_int

        parts = []
        if crores > 0:
            parts.append(convert_two_digit(crores) + " Crore")
        if lakhs > 0:
            parts.append(convert_two_digit(lakhs) + " Lakh")
        if thousands > 0:
            parts.append(convert_two_digit(thousands) + " Thousand")
        if hundreds > 0:
            parts.append(convert_three_digit(hundreds))

        words = " ".join(parts).strip() + " Rupees"

    if paisa > 0:
        words += " and " + convert_two_digit(paisa) + " Paise"

    return words + " Only"
