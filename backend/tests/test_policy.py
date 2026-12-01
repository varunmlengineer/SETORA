"""Grading, pricing and money arithmetic (pure functions, no database)."""
from __future__ import annotations

import pytest

from app import risk_policy
from app.money import format_inr, simple_interest_paise


@pytest.mark.parametrize(
    "probability,grade",
    [(0.0, "A"), (0.0799, "A"), (0.08, "B"), (0.1199, "B"), (0.12, "C"), (0.1699, "C"),
     (0.17, "D"), (0.2399, "D"), (0.24, "E"), (0.3299, "E"), (0.33, "F"), (0.99, "F"), (1.0, "F")],
)
def test_grade_boundaries(probability, grade):
    assert risk_policy.grade_for(probability) == grade


def test_grades_cover_the_whole_range_without_gaps():
    document = risk_policy.policy_document()["grades"]
    assert document[0]["pd_from"] == 0.0 and document[-1]["pd_to"] == 1.0
    for lower, upper in zip(document, document[1:]):
        assert lower["pd_to"] == upper["pd_from"]
    assert [g["grade"] for g in document] == ["A", "B", "C", "D", "E", "F"]


@pytest.mark.parametrize("bad", [-0.01, 1.01, float("nan")])
def test_invalid_probability_is_refused(bad):
    with pytest.raises(ValueError):
        risk_policy.grade_for(bad)
    with pytest.raises(ValueError):
        risk_policy.price_for(bad)


def test_rate_is_base_plus_premium():
    rate = risk_policy.price_for(0.10)
    assert rate.base_rate_bps == 900
    assert rate.risk_premium_bps == 500            # 10% x 50% loss severity = 5.00 points
    assert rate.indicative_rate_bps == 1400
    assert rate.indicative_rate_bps == rate.base_rate_bps + rate.risk_premium_bps
    assert rate.capped is False


def test_rate_rises_with_risk_and_is_capped():
    rates = [risk_policy.price_for(p / 100).indicative_rate_bps for p in range(0, 101)]
    assert rates == sorted(rates)
    capped = risk_policy.price_for(0.9)
    assert capped.indicative_rate_bps == risk_policy.MAX_RATE_BPS and capped.capped
    assert capped.base_rate_bps + capped.risk_premium_bps == capped.indicative_rate_bps


def test_grade_within():
    assert risk_policy.grade_within("A", "C") and risk_policy.grade_within("C", "C")
    assert not risk_policy.grade_within("D", "C")


def test_simple_interest_is_exact_integer_arithmetic():
    # Rs 1,00,000 at 15.00% for 36 months = Rs 45,000
    assert simple_interest_paise(1_00_000_00, 1500, 36) == 45_000_00
    # rounding half up to the paisa: 1 paisa principal at 50% for 12 months = 0.5 paise -> 1
    assert simple_interest_paise(1, 5000, 12) == 1
    assert simple_interest_paise(0, 1500, 36) == 0
    with pytest.raises(ValueError):
        simple_interest_paise(-1, 1500, 36)


def test_indian_number_formatting():
    assert format_inr(1_00_000_00) == "Rs 1,00,000"
    assert format_inr(12_34_567_89) == "Rs 12,34,567.89"
    assert format_inr(999_00) == "Rs 999"
