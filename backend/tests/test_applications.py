"""Borrower profile, loan applications and risk assessment."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app import risk_policy
from app.main import app
from app.models import AuditEvent, LoanApplication, RiskAssessment
from tests.conftest import FINANCIALS, LOAN, apply, error_code, listed_loan, register


# --------------------------------------------------------------------------- profile
def test_profile_is_required_before_applying(client):
    register(client, "BORROWER")
    assert client.get("/api/borrower/profile").status_code == 404
    response = client.post("/api/borrower/applications", json=LOAN)
    assert response.status_code == 409 and error_code(response) == "profile_incomplete"


def test_profile_create_then_update(client):
    register(client, "BORROWER")
    assert client.put("/api/borrower/profile", json=FINANCIALS).status_code == 200
    assert client.get("/api/auth/me").json()["profile_completed"] is True
    updated = client.put("/api/borrower/profile", json={**FINANCIALS, "credit_utilisation_pct": 55})
    assert updated.json()["credit_utilisation_pct"] == 55


def test_tenure_is_required_when_employed_and_dropped_otherwise(client):
    register(client, "BORROWER")
    missing = client.put("/api/borrower/profile", json={**FINANCIALS, "employment_tenure_years": None})
    assert missing.status_code == 422
    student = client.put(
        "/api/borrower/profile",
        json={**FINANCIALS, "employment_status": "STUDENT", "employment_tenure_years": 3},
    )
    assert student.status_code == 200 and student.json()["employment_tenure_years"] is None


# --------------------------------------------------------------------------- assessment
def test_application_is_assessed_and_everything_is_persisted(borrower, db):
    loan = apply(borrower)
    assert loan["status"] == "ASSESSED"
    assert loan["reference"].startswith("LN-") and len(loan["reference"]) == 11
    assessment = loan["assessment"]
    pd_ = assessment["probability_of_default"]
    assert 0 < pd_ < 1
    assert assessment["risk_grade"] == risk_policy.grade_for(pd_)
    expected = risk_policy.price_for(pd_)
    assert assessment["base_rate_bps"] == expected.base_rate_bps
    assert assessment["risk_premium_bps"] == expected.risk_premium_bps
    assert assessment["indicative_rate_bps"] == assessment["base_rate_bps"] + assessment["risk_premium_bps"]
    assert assessment["model_version"] == app.state.risk_model.version
    assert len(assessment["explanation"]) == 10

    row = db.execute(select(RiskAssessment)).scalar_one()
    assert str(row.loan_id) == loan["id"]
    assert row.model_version == assessment["model_version"] and row.assessed_at is not None
    assert row.model_inputs["term_months"] == 36

    # Dedicated endpoint returns the same assessment.
    again = borrower.get(f"/api/borrower/applications/{loan['id']}/risk-assessment")
    assert again.status_code == 200 and again.json()["risk_grade"] == assessment["risk_grade"]


def test_loan_created_audit_record_is_queued_in_the_same_transaction(borrower, db):
    loan = apply(borrower)
    event = db.execute(select(AuditEvent)).scalar_one()
    assert event.event_type == "LoanCreated" and event.status == "PENDING"
    assert str(event.loan_id) == loan["id"]
    assert event.payload["requested_amount_paise"] == LOAN["requested_amount_paise"]
    # No personal data in what gets hashed.
    assert not ({"email", "full_name", "annual_income_paise"} & set(event.payload))


def test_riskier_application_gets_a_higher_rate(borrower):
    safer = apply(borrower)
    riskier = apply(
        borrower, term_months=60, requested_amount_paise=4_00_000_00, monthly_debt_paise=25_000_00,
        credit_utilisation_pct=95, delinquencies_2y=3, purpose="small_business",
    )
    assert riskier["assessment"]["probability_of_default"] > safer["assessment"]["probability_of_default"]
    assert riskier["assessment"]["indicative_rate_bps"] > safer["assessment"]["indicative_rate_bps"]


# --------------------------------------------------------------------------- eligibility rules
def test_debt_to_income_rule(borrower):
    loan = apply(borrower, monthly_debt_paise=35_000_00)   # 46.7% of monthly income
    assert loan["status"] == "INELIGIBLE" and loan["assessment"] is None
    assert loan["ineligibility_reasons"][0]["code"] == "debt_to_income_too_high"


def test_loan_to_income_rule(borrower):
    loan = apply(borrower, requested_amount_paise=5_00_000_00)   # 55.6% of annual income
    assert loan["status"] == "INELIGIBLE"
    assert loan["ineligibility_reasons"][0]["code"] == "loan_to_income_too_high"


def test_no_credit_history_rule(borrower):
    loan = apply(borrower, total_credit_accounts=0, credit_history_years=0)
    assert loan["status"] == "INELIGIBLE"
    assert loan["ineligibility_reasons"][0]["code"] == "no_credit_history"


def test_ineligible_loan_cannot_be_listed(borrower):
    loan = apply(borrower, monthly_debt_paise=35_000_00)
    response = borrower.post(f"/api/borrower/applications/{loan['id']}/list")
    assert response.status_code == 409 and error_code(response) == "not_listable"


@pytest.mark.parametrize(
    "overrides,field",
    [({"requested_amount_paise": 5_000_00}, "requested_amount_paise"),
     ({"requested_amount_paise": 20_00_000_00}, "requested_amount_paise"),
     ({"term_months": 48}, "term_months"),
     ({"purpose": "yacht"}, "purpose"),
     ({"annual_income_paise": 0}, "annual_income_paise"),
     ({"credit_utilisation_pct": 140}, "credit_utilisation_pct"),
     ({"employment_status": "ASTRONAUT"}, "employment_status")],
)
def test_invalid_application_input(borrower, overrides, field):
    response = borrower.post("/api/borrower/applications", json={**LOAN, **overrides})
    assert response.status_code == 422
    assert any(d["field"] == field for d in response.json()["error"]["details"])


# --------------------------------------------------------------------------- model failures
def test_model_unavailable_never_invents_a_probability(borrower, db):
    model, app.state.risk_model = app.state.risk_model, None
    try:
        loan = apply(borrower)
        assert loan["status"] == "SUBMITTED" and loan["assessment"] is None
        assert loan["assessment_error"]["code"] == "risk_model_unavailable"
        assert db.execute(select(RiskAssessment)).first() is None

        retry = borrower.post(f"/api/borrower/applications/{loan['id']}/assess")
        assert retry.status_code == 503 and error_code(retry) == "risk_model_unavailable"
        assert db.execute(select(RiskAssessment)).first() is None
    finally:
        app.state.risk_model = model

    retry = borrower.post(f"/api/borrower/applications/{loan['id']}/assess")
    assert retry.status_code == 200 and retry.json()["status"] == "ASSESSED"


def test_invalid_prediction_is_a_controlled_error(borrower, db):
    class BrokenModel:
        def predict(self, _):
            from app.services.risk_model import PredictionError
            raise PredictionError("model returned an invalid probability: nan")

    model, app.state.risk_model = app.state.risk_model, BrokenModel()
    try:
        loan = apply(borrower)
    finally:
        app.state.risk_model = model
    assert loan["status"] == "SUBMITTED"
    assert loan["assessment_error"]["code"] == "risk_prediction_invalid"
    assert db.execute(select(RiskAssessment)).first() is None


def test_an_assessed_application_cannot_be_assessed_again(borrower):
    loan = apply(borrower)
    response = borrower.post(f"/api/borrower/applications/{loan['id']}/assess")
    assert response.status_code == 409 and error_code(response) == "already_assessed"


# --------------------------------------------------------------------------- lifecycle and privacy
def test_list_then_cancel(borrower):
    loan = listed_loan(borrower)
    assert loan["status"] == "AVAILABLE_FOR_MATCHING" and loan["listed_at"]
    again = borrower.post(f"/api/borrower/applications/{loan['id']}/list")
    assert again.status_code == 409
    cancelled = borrower.post(f"/api/borrower/applications/{loan['id']}/cancel")
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "CANCELLED"
    assert borrower.post(f"/api/borrower/applications/{loan['id']}/cancel").status_code == 409


def test_a_borrower_cannot_see_another_borrowers_records(borrower, make_borrower):
    loan = apply(borrower)
    stranger = make_borrower()
    for path in (
        f"/api/borrower/applications/{loan['id']}",
        f"/api/borrower/applications/{loan['id']}/risk-assessment",
        f"/api/borrower/applications/{loan['id']}/repayments",
        f"/api/matching/loans/{loan['id']}",
        f"/api/audit/loans/{loan['id']}",
    ):
        assert stranger.get(path).status_code == 404, path
    for path in ("list", "cancel", "assess"):
        assert stranger.post(f"/api/borrower/applications/{loan['id']}/{path}").status_code == 404
    assert stranger.get("/api/borrower/applications").json()["total"] == 0
    assert borrower.get("/api/borrower/applications").json()["total"] == 1


def test_database_refuses_an_overfunded_loan(borrower, db):
    """The CHECK constraint is the last line of defence, independent of the code."""
    from sqlalchemy.exc import IntegrityError

    loan = db.get(LoanApplication, uuid.UUID(apply(borrower)["id"]))
    loan.funded_amount_paise = loan.requested_amount_paise + 1
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
