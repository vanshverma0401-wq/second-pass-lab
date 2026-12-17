from decimal import Decimal, ROUND_HALF_UP

KG_PER_LB = Decimal("0.45359237")
CENT = Decimal("0.01")


def kilograms(item):
    load = Decimal(item["weight"]) * item["reps"]
    return load if item["unit"] == "kg" else load * KG_PER_LB


def display(kg, unit):
    amount = kg if unit == "kg" else kg / KG_PER_LB
    return str(amount.quantize(CENT, rounding=ROUND_HALF_UP))
