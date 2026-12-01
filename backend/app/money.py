"""Money helpers. Everything is whole paise (1 rupee = 100 paise); no floats."""
from __future__ import annotations

import secrets

_ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"  # no 0/O/1/I/L/U, easy to read aloud


def new_reference(prefix: str) -> str:
    """Short, random, non-sequential public reference such as ``LN-7F3K9Q2M``."""
    return f"{prefix}-" + "".join(secrets.choice(_ALPHABET) for _ in range(8))


def simple_interest_paise(principal_paise: int, rate_bps: int, term_months: int) -> int:
    """Simple interest for the whole term, rounded half up to the nearest paisa.

    interest = principal x (rate_bps / 10,000) x (term_months / 12)
    Computed with integers only so the result is exact and repeatable.
    """
    if principal_paise < 0 or rate_bps < 0 or term_months < 0:
        raise ValueError("interest inputs must be non-negative")
    numerator = principal_paise * rate_bps * term_months
    denominator = 10_000 * 12
    return (2 * numerator + denominator) // (2 * denominator)


def percentage(part: int, whole: int) -> float:
    """Percentage for display only (never fed back into money calculations)."""
    return round(100 * part / whole, 2) if whole else 0.0


def format_inr(paise: int) -> str:
    """Rs 1,23,456.78 with Indian digit grouping (used in messages and the seed script)."""
    rupees, rest = divmod(abs(paise), 100)
    digits = str(rupees)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups + [tail])
    sign = "-" if paise < 0 else ""
    return f"{sign}Rs {digits}" + (f".{rest:02d}" if rest else "")
