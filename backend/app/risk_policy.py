"""Central business policy: risk grades, pricing, eligibility and matching limits.

This is the ONE place these numbers live. The frontend never defines its own
copy; it reads them from GET /api/meta/policy. Change a value here and every
screen, every assessment and every test picks it up.

All of these are policy choices made for the prototype. They are not
statistical facts and a grade is never a promise that a loan will be repaid.
"""
from __future__ import annotations

from dataclasses import dataclass

# --------------------------------------------------------------------------- risk grades
# Each grade covers estimated default probabilities below its upper bound.
# The bands were set after looking at the model's predictions on held-out data
# (ml/artifacts/model_card.json -> predicted_pd_distribution_test), so that
# every grade is actually used.
RISK_GRADES: list[tuple[str, float]] = [
    ("A", 0.08),
    ("B", 0.12),
    ("C", 0.17),
    ("D", 0.24),
    ("E", 0.33),
    ("F", 1.00),
]
GRADE_ORDER = [grade for grade, _ in RISK_GRADES]

# --------------------------------------------------------------------------- pricing
# Indicative rate = base rate + risk premium, in basis points (100 bps = 1%).
# Risk premium = estimated default probability x assumed loss severity.
BASE_RATE_BPS = 900                 # 9.00% a year
LOSS_SEVERITY_BPS = 5000            # assume 50% of a defaulted balance is lost
MAX_RATE_BPS = 3000                 # indicative rate is capped at 30.00%

# --------------------------------------------------------------------------- loan limits
MIN_LOAN_PAISE = 10_000 * 100       # Rs 10,000
MAX_LOAN_PAISE = 10_00_000 * 100    # Rs 10,00,000
ALLOWED_TERMS_MONTHS = (36, 60)     # the only durations present in the training data

# --------------------------------------------------------------------------- eligibility
# Rule-based checks. The first three run BEFORE the model, because the model
# was never trained on applicants outside these ranges and would be guessing.
MAX_DEBT_TO_INCOME_PCT = 40.0       # training data stops just below 40%
MAX_LOAN_TO_INCOME = 0.50           # 99% of training loans are below 0.48
MIN_CREDIT_ACCOUNTS = 1             # training data contains no borrowers without credit history
MAX_LISTABLE_PD = 0.40              # after the model: above this the loan is not listed

# --------------------------------------------------------------------------- investor limits
MAX_SIMULATED_CAPITAL_PAISE = 5_00_00_000 * 100   # Rs 5 crore of pretend capital
MIN_ALLOCATION_CAP_PAISE = 1_000 * 100            # per-loan cap must be at least Rs 1,000

MATCHING_RULE = [
    "A loan can be matched while it is available for matching or partially funded.",
    "An investor is eligible if they have available capital, the loan's risk grade is within "
    "their maximum accepted grade, they are below their per-loan cap for this loan, and they "
    "either switched on automatic allocation or asked to join this loan.",
    "Order: investors who asked to join this loan go first (earliest request first). "
    "Automatic investors follow, largest available capital first. Ties are broken by the "
    "older investor profile, then by profile id.",
    "Each investor in that order contributes the smallest of: the amount the loan still needs, "
    "their available capital, and what is left of their per-loan cap.",
    "The engine stops when the loan is fully funded or the list ends. It never allocates more "
    "than the requested amount and never uses the same rupee twice.",
    "This is a greedy rule. It does not optimise returns and makes no claim to be the best "
    "possible allocation.",
]


@dataclass(frozen=True)
class RateBreakdown:
    base_rate_bps: int
    risk_premium_bps: int
    indicative_rate_bps: int
    capped: bool


def grade_for(probability: float) -> str:
    """Map an estimated probability of default to a letter grade."""
    if not 0.0 <= probability <= 1.0:
        raise ValueError(f"probability out of range: {probability}")
    for grade, upper in RISK_GRADES:
        if probability < upper:
            return grade
    return RISK_GRADES[-1][0]


def price_for(probability: float) -> RateBreakdown:
    """Indicative interest rate for an estimated probability of default."""
    if not 0.0 <= probability <= 1.0:
        raise ValueError(f"probability out of range: {probability}")
    premium = round(probability * LOSS_SEVERITY_BPS)
    uncapped = BASE_RATE_BPS + premium
    rate = min(uncapped, MAX_RATE_BPS)
    return RateBreakdown(BASE_RATE_BPS, rate - BASE_RATE_BPS, rate, capped=uncapped > MAX_RATE_BPS)


def grade_within(loan_grade: str, max_grade: str) -> bool:
    """True if ``loan_grade`` is no riskier than the investor's ``max_grade``."""
    return GRADE_ORDER.index(loan_grade) <= GRADE_ORDER.index(max_grade)


def policy_document() -> dict:
    """Everything the frontend needs to explain grades, prices and rules."""
    lower = 0.0
    grades = []
    for grade, upper in RISK_GRADES:
        grades.append({"grade": grade, "pd_from": lower, "pd_to": upper})
        lower = upper
    return {
        "grades": grades,
        "pricing": {
            "formula": "Indicative interest rate = base rate + risk premium",
            "base_rate_bps": BASE_RATE_BPS,
            "loss_severity_bps": LOSS_SEVERITY_BPS,
            "max_rate_bps": MAX_RATE_BPS,
            "risk_premium_rule": "Risk premium = estimated probability of default x assumed loss severity",
        },
        "loan_limits": {
            "min_amount_paise": MIN_LOAN_PAISE,
            "max_amount_paise": MAX_LOAN_PAISE,
            "terms_months": list(ALLOWED_TERMS_MONTHS),
        },
        "eligibility": {
            "max_debt_to_income_pct": MAX_DEBT_TO_INCOME_PCT,
            "max_loan_to_income": MAX_LOAN_TO_INCOME,
            "min_credit_accounts": MIN_CREDIT_ACCOUNTS,
            "max_listable_pd": MAX_LISTABLE_PD,
        },
        "investor_limits": {
            "max_simulated_capital_paise": MAX_SIMULATED_CAPITAL_PAISE,
            "min_allocation_cap_paise": MIN_ALLOCATION_CAP_PAISE,
        },
        "matching_rule": MATCHING_RULE,
    }
