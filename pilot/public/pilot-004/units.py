from decimal import Decimal

KG_PER_LB = Decimal("0.45359237")
CENT = Decimal("0.01")


def kilograms(item):
    load = Decimal(item["weight"]) * item["reps"]
    kg = load if item["unit"] == "kg" else load * KG_PER_LB
    return kg.quantize(CENT)


def display(kg, unit):
    amount = kg if unit == "kg" else kg / KG_PER_LB
    return str(amount.quantize(CENT))
