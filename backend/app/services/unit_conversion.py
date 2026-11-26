from decimal import Decimal

# Unit families mapping to standard base units:
# mass: base is kg
# volume: base is litre
# packaging/count: base is packet (1 carton = 20 packets, 1 packet = 1 packet, pieces are individual)

UNIT_SYNONYMS = {
    "kg": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "g": "g",
    "gram": "g",
    "grams": "g",
    "l": "litre",
    "litre": "litre",
    "litres": "litre",
    "liter": "litre",
    "liters": "litre",
    "ml": "ml",
    "millilitre": "ml",
    "millilitres": "ml",
    "milliliter": "ml",
    "milliliters": "ml",
    "piece": "piece",
    "pieces": "piece",
    "pcs": "piece",
    "pc": "piece",
    "packet": "packet",
    "packets": "packet",
    "pkt": "packet",
    "carton": "carton",
    "cartons": "carton",
    "ctn": "carton",
}

MASS_UNITS = {"kg", "g"}
VOLUME_UNITS = {"litre", "ml"}
PACKAGING_PACKET_UNITS = {"packet", "carton"}
COUNT_UNITS = {"piece"}

def normalize_unit(unit: str) -> str:
    cleaned = unit.strip().lower()
    return UNIT_SYNONYMS.get(cleaned, cleaned)

def get_unit_family(unit: str) -> str | None:
    norm = normalize_unit(unit)
    if norm in MASS_UNITS:
        return "mass"
    if norm in VOLUME_UNITS:
        return "volume"
    if norm in PACKAGING_PACKET_UNITS:
        return "packet_carton"
    if norm in COUNT_UNITS:
        return "count"
    return None

def are_units_compatible(from_unit: str, to_unit: str) -> bool:
    norm_from = normalize_unit(from_unit)
    norm_to = normalize_unit(to_unit)
    if norm_from == norm_to:
        return True
    fam_from = get_unit_family(norm_from)
    fam_to = get_unit_family(norm_to)
    if not fam_from or not fam_to:
        return False
    return fam_from == fam_to

def convert_unit(quantity: Decimal | str | float, from_unit: str, to_unit: str) -> Decimal:
    """
    Converts quantity between compatible units.
    Raises ValueError if units are incompatible.
    """
    qty = Decimal(str(quantity))
    norm_from = normalize_unit(from_unit)
    norm_to = normalize_unit(to_unit)

    if norm_from == norm_to:
        return qty

    if not are_units_compatible(norm_from, norm_to):
        raise ValueError(f"Incompatible unit conversion: Cannot convert '{from_unit}' to '{to_unit}'")

    # Mass conversions
    if norm_from == "kg" and norm_to == "g":
        return qty * Decimal("1000")
    if norm_from == "g" and norm_to == "kg":
        return qty / Decimal("1000")

    # Volume conversions
    if norm_from == "litre" and norm_to == "ml":
        return qty * Decimal("1000")
    if norm_from == "ml" and norm_to == "litre":
        return qty / Decimal("1000")

    # Packaging: 1 carton = 20 packets
    if norm_from == "carton" and norm_to == "packet":
        return qty * Decimal("20")
    if norm_from == "packet" and norm_to == "carton":
        return qty / Decimal("20")

    return qty
