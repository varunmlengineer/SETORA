"""Matching through the API: funding status, balances, permissions, concurrency."""
from __future__ import annotations

import threading
import uuid

from sqlalchemy import func, select

from app.database import get_session_factory
from app.models import Allocation, AuditEvent, InvestorProfile, LoanApplication
from app.money import simple_interest_paise
from app.services.matching import run_matching_for_loan
from tests.conftest import apply, error_code, listed_loan, register

RS = 100


def run(client, loan_id):
    return client.post(f"/api/matching/loans/{loan_id}/run")


def profile(client) -> dict:
    return client.get("/api/investor/profile").json()


# --------------------------------------------------------------------------- funding
def test_loan_is_funded_fractionally_across_investors(borrower, make_investor, db):
    a, b, c = make_investor(40_000), make_investor(35_000), make_investor(50_000)
    loan = listed_loan(borrower)

    response = run(borrower, loan["id"])
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "FULLY_FUNDED"
    assert result["funded_amount_paise"] == 1_00_000 * RS
    assert result["remaining_amount_paise"] == 0 and result["funding_percentage"] == 100.0
    # Automatic investors: largest available capital first -> 50,000 / 40,000 / 10,000.
    assert [x["amount_paise"] // RS for x in result["allocations"]] == [50_000, 40_000, 10_000]
    assert all(x["investor_reference"].startswith("INV-") and x["allocated_at"] for x in result["allocations"])

    assert profile(c)["available_capital_paise"] == 0 and profile(c)["allocated_capital_paise"] == 50_000 * RS
    assert profile(a)["available_capital_paise"] == 0
    assert profile(b)["available_capital_paise"] == 25_000 * RS and profile(b)["allocated_capital_paise"] == 10_000 * RS

    detail = borrower.get(f"/api/borrower/applications/{loan['id']}").json()
    rate = detail["assessment"]["indicative_rate_bps"]
    assert detail["total_repayable_paise"] == 1_00_000 * RS + simple_interest_paise(1_00_000 * RS, rate, 36)
    assert detail["outstanding_paise"] == detail["total_repayable_paise"]
    assert sum(x["amount_paise"] for x in detail["allocations"]) == 1_00_000 * RS

    types = db.execute(select(AuditEvent.event_type).order_by(AuditEvent.created_at)).scalars().all()
    assert types == ["LoanCreated", "FundingCompleted"]


def test_partial_funding_then_completion_when_more_capital_arrives(borrower, make_investor):
    investor = make_investor(30_000)
    loan = listed_loan(borrower)

    first = run(borrower, loan["id"]).json()
    assert first["status"] == "PARTIALLY_FUNDED"
    assert first["funded_amount_paise"] == 30_000 * RS and first["remaining_amount_paise"] == 70_000 * RS
    assert borrower.get(f"/api/borrower/applications/{loan['id']}").json()["total_repayable_paise"] is None

    nothing = run(borrower, loan["id"]).json()
    assert nothing["allocations"] == [] and nothing["message"]
    assert nothing["status"] == "PARTIALLY_FUNDED"

    investor.patch("/api/investor/capital", json={"available_capital_paise": 90_000 * RS})
    second = run(investor, loan["id"]).json()
    assert second["status"] == "FULLY_FUNDED" and second["allocated_in_this_run_paise"] == 70_000 * RS
    assert profile(investor)["available_capital_paise"] == 20_000 * RS
    assert profile(investor)["allocated_capital_paise"] == 1_00_000 * RS

    again = run(borrower, loan["id"])
    assert again.status_code == 409 and error_code(again) == "loan_not_matchable"


def test_no_capital_leaves_the_loan_available(borrower):
    loan = listed_loan(borrower)
    result = run(borrower, loan["id"]).json()
    assert result["status"] == "AVAILABLE_FOR_MATCHING" and result["funded_amount_paise"] == 0


# --------------------------------------------------------------------------- eligibility
def test_grade_limit_excludes_an_investor(borrower, make_investor):
    loan = listed_loan(borrower)
    grade = loan["assessment"]["risk_grade"]
    assert grade != "A", "test data should not be grade A"
    picky = make_investor(2_00_000, max_grade="A")
    result = run(borrower, loan["id"]).json()
    assert result["funded_amount_paise"] == 0
    position = picky.get(f"/api/investor/marketplace/{loan['id']}").json()["my"]
    assert position["within_grade_limit"] is False and position["eligible"] is False


def test_manual_investor_takes_part_only_after_joining_and_then_goes_first(borrower, make_investor):
    manual = make_investor(20_000, auto=False)
    automatic = make_investor(2_00_000)
    loan = listed_loan(borrower, requested_amount_paise=50_000 * RS)

    assert manual.post(f"/api/investor/marketplace/{loan['id']}/interest").status_code == 201
    assert manual.post(f"/api/investor/marketplace/{loan['id']}/interest").status_code == 201  # idempotent
    result = run(manual, loan["id"]).json()
    assert [x["amount_paise"] // RS for x in result["allocations"]] == [20_000, 30_000]
    assert result["allocations"][0]["investor_reference"] == manual.profile["reference"]
    assert profile(automatic)["available_capital_paise"] == 1_70_000 * RS


def test_manual_investor_who_did_not_join_is_skipped(borrower, make_investor):
    manual = make_investor(80_000, auto=False)
    loan = listed_loan(borrower)
    assert run(borrower, loan["id"]).json()["funded_amount_paise"] == 0
    manual.post(f"/api/investor/marketplace/{loan['id']}/interest")
    manual.delete(f"/api/investor/marketplace/{loan['id']}/interest")
    assert run(borrower, loan["id"]).json()["funded_amount_paise"] == 0


def test_per_loan_cap_holds_across_runs(borrower, make_investor):
    capped = make_investor(2_00_000, cap_rupees=25_000)
    loan = listed_loan(borrower)
    assert run(borrower, loan["id"]).json()["funded_amount_paise"] == 25_000 * RS
    assert run(borrower, loan["id"]).json()["funded_amount_paise"] == 25_000 * RS   # cap already used
    assert profile(capped)["allocated_capital_paise"] == 25_000 * RS


def test_run_for_all_open_loans_oldest_first(make_borrower, make_investor):
    first, second = make_borrower(), make_borrower()
    loan_1 = listed_loan(first, requested_amount_paise=60_000 * RS)
    loan_2 = listed_loan(second, requested_amount_paise=60_000 * RS)
    investor = make_investor(1_00_000)
    response = investor.post("/api/matching/run")
    assert response.status_code == 200
    by_id = {r["loan_id"]: r for r in response.json()["items"]}
    assert by_id[loan_1["id"]]["status"] == "FULLY_FUNDED"
    assert by_id[loan_2["id"]]["status"] == "PARTIALLY_FUNDED"
    assert by_id[loan_2["id"]]["funded_amount_paise"] == 40_000 * RS


# --------------------------------------------------------------------------- permissions
def test_matching_cannot_be_triggered_by_unauthorised_users(client, borrower, make_borrower, new_client):
    loan = listed_loan(borrower)
    assert run(client, loan["id"]).status_code == 401                      # not logged in
    assert run(make_borrower(), loan["id"]).status_code == 404             # somebody else's loan
    no_profile = new_client()
    register(no_profile, "INVESTOR")
    response = run(no_profile, loan["id"])
    assert response.status_code == 409 and error_code(response) == "profile_incomplete"
    assert make_borrower().post("/api/matching/run").status_code == 403    # batch run is investors only
    assert borrower.get(f"/api/borrower/applications/{loan['id']}").json()["funded_amount_paise"] == 0


def test_only_listed_loans_can_be_matched(borrower, make_investor):
    investor = make_investor(1_00_000)
    loan = apply(borrower)                                   # assessed but not listed
    response = run(borrower, loan["id"])
    assert response.status_code == 409 and error_code(response) == "loan_not_matchable"
    assert run(investor, loan["id"]).status_code == 404      # investors cannot even see it
    assert investor.get(f"/api/investor/marketplace/{loan['id']}").status_code == 404
    assert run(borrower, str(uuid.uuid4())).status_code == 404


# --------------------------------------------------------------------------- investor privacy
def test_investors_see_their_own_records_only(borrower, make_investor):
    one, two = make_investor(60_000), make_investor(60_000)
    loan = listed_loan(borrower)
    run(borrower, loan["id"])

    holdings_one = one.get("/api/investor/allocations").json()
    assert holdings_one["total"] == 1 and holdings_one["total_allocated_paise"] == 60_000 * RS
    assert two.get("/api/investor/allocations").json()["total_allocated_paise"] == 40_000 * RS
    assert [h["amount_paise"] for h in one.get("/api/investor/history").json()["items"]] == [60_000 * RS]

    # Each sees the anonymous breakdown, with only their own slice flagged.
    breakdown = one.get(f"/api/matching/loans/{loan['id']}").json()["allocations"]
    assert sum(x["is_you"] for x in breakdown) == 1
    assert all(set(x) == {"id", "investor_reference", "amount_paise", "share_pct", "allocated_at", "is_you"}
               for x in breakdown)
    # The marketplace view never contains the borrower's identity or income.
    detail = one.get(f"/api/investor/marketplace/{loan['id']}").json()
    assert "annual_income_paise" not in str(detail) and "email" not in str(detail)

    outsider = make_investor(10_000)
    assert outsider.get(f"/api/investor/marketplace/{loan['id']}").status_code == 404   # funded, no share
    assert outsider.get("/api/investor/allocations").json()["total"] == 0


# --------------------------------------------------------------------------- concurrency
def test_concurrent_runs_never_overfund_or_double_spend(make_borrower, make_investor, db):
    """Eight matching runs race for the same three investors across two loans."""
    investors = [make_investor(70_000), make_investor(50_000), make_investor(30_000)]   # Rs 1,50,000
    loans = [listed_loan(make_borrower()), listed_loan(make_borrower())]                # 2 x Rs 1,00,000
    start = threading.Barrier(8)
    errors: list[Exception] = []

    def worker(loan_id: str) -> None:
        try:
            start.wait(timeout=10)
            with get_session_factory()() as session:
                run_matching_for_loan(session, uuid.UUID(loan_id))
        except Exception as exc:                      # a "not matchable" conflict is fine
            if getattr(exc, "code", "") != "loan_not_matchable":
                errors.append(exc)

    threads = [threading.Thread(target=worker, args=(loans[i % 2]["id"],)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert not errors, errors

    db.expire_all()
    funded = db.execute(select(func.sum(LoanApplication.funded_amount_paise))).scalar_one()
    allocated = db.execute(select(func.sum(Allocation.amount_paise))).scalar_one()
    assert funded == allocated == 1_50_000 * RS       # every rupee used exactly once
    for loan in db.execute(select(LoanApplication)).scalars():
        assert 0 <= loan.funded_amount_paise <= loan.requested_amount_paise
        per_loan = db.execute(
            select(func.sum(Allocation.amount_paise)).where(Allocation.loan_id == loan.id)
        ).scalar_one() or 0
        assert per_loan == loan.funded_amount_paise
    for investor in db.execute(select(InvestorProfile)).scalars():
        assert investor.available_capital_paise == 0
        spent = db.execute(
            select(func.sum(Allocation.amount_paise)).where(Allocation.investor_profile_id == investor.id)
        ).scalar_one()
        assert spent == investor.allocated_capital_paise
    assert [client.get("/api/investor/profile").json()["available_capital_paise"] for client in investors] == [0, 0, 0]
