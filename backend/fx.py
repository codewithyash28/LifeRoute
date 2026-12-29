"""Offline, reproducible exchange rates with exact-rational monetary rounding."""
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
import json

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
with (DATA_DIR / "exchange_rates.json").open(encoding="utf-8") as f:
    SNAPSHOT = json.load(f)
quoted = {k: Fraction(Decimal(v)) for k, v in SNAPSHOT["units_per_eur"].items()}
exact_rates = {k: v / quoted["USD"] for k, v in quoted.items()}
exact_rates["AED"] = Fraction(Decimal(SNAPSHOT["aed_per_usd"]))

# Metadata uses high-precision decimal strings; actual calculations use exact ratios.
with localcontext() as ctx:
    ctx.prec = 40
    RATES = {k: Decimal(v.numerator) / Decimal(v.denominator) for k, v in exact_rates.items()}
CENT = Decimal("0.01")

def rounded_cents(value: Fraction) -> Decimal:
    """Round the exact fraction to cents, ties away from zero (ROUND_HALF_UP)."""
    whole, remainder = divmod(abs(value.numerator) * 100, value.denominator)
    if remainder * 2 >= value.denominator:
        whole += 1
    if value < 0:
        whole = -whole
    return (Decimal(whole) / Decimal(100)).quantize(CENT)

def usd(amount: Decimal | Fraction, currency: str) -> Decimal:
    return rounded_cents(Fraction(amount) / exact_rates[currency])

def display(amount: Decimal, currency: str) -> str:
    return format(rounded_cents(Fraction(amount) * exact_rates[currency]), "f")

def rate_metadata() -> dict:
    return {**SNAPSHOT, "units_per_usd": {k: str(v) for k, v in RATES.items()},
            "calculation_currency": "USD", "display_precision": 2}
