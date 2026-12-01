"""Simulated repayments."""
from __future__ import annotations

from sqlalchemy import select

from app.models import AuditEvent
from tests.conftest import error_code, listed_loan

RS = 100


def funded_loan(borrower, make_investor) -> dict:
    make_investor(2_00_000)
    loan = listed_loan(borrower)
    assert borrower.post(f"/api/matching/loans/{loan['id']}/run").json()["status"] == "FULLY_FUNDED"
    return borrower.get(f"/api/borrower/applications/{loan['id']}").json()


def repay(client, loan_id, rupees):
    return client.post(f"/api/borrower/applications/{loan_id}/repayments", json={"amount_paise": rupees * RS})


def test_repayment_is_refused_before_the_loan_is_fully_funded(borrower, make_investor):
    make_investor(30_000)
    loan = listed_loan(borrower)
    response = repay(borrower, loan["id"], 1_000)
    assert response.status_code == 409 and error_code(response) == "loan_not_repayable"
    borrower.post(f"/api/matching/loans/{loan['id']}/run")          # now partially funded
    assert repay(borrower, loan["id"], 1_000).status_code == 409


def test_repayments_reduce_the_outstanding_balance_and_are_listed(borrower, make_investor, db):
    loan = funded_loan(borrower, make_investor)
    total = loan["total_repayable_paise"]

    first = repay(borrower, loan["id"], 10_000)
    assert first.status_code == 201
    assert first.json()["outstanding_after_paise"] == total - 10_000 * RS
    second = repay(borrower, loan["id"], 2_500)
    assert second.json()["outstanding_after_paise"] == total - 12_500 * RS

    detail = borrower.get(f"/api/borrower/applications/{loan['id']}").json()
    assert detail["repaid_amount_paise"] == 12_500 * RS and detail["outstanding_paise"] == total - 12_500 * RS

    history = borrower.get(f"/api/borrower/applications/{loan['id']}/repayments").json()
    assert [r["amount_paise"] // RS for r in history["items"]] == [2_500, 10_000]     # newest first
    assert borrower.get("/api/borrower/repayments").json()["total"] == 2

    events = db.execute(select(AuditEvent).where(AuditEvent.event_type == "RepaymentRecorded")).scalars().all()
    assert len(events) == 2 and all(e.status == "PENDING" for e in events)
    assert {e.payload["amount_paise"] for e in events} == {10_000 * RS, 2_500 * RS}


def test_repayment_cannot_exceed_the_outstanding_balance(borrower, make_investor):
    loan = funded_loan(borrower, make_investor)
    total = loan["total_repayable_paise"]
    too_much = borrower.post(
        f"/api/borrower/applications/{loan['id']}/repayments", json={"amount_paise": total + 1}
    )
    assert too_much.status_code == 400 and error_code(too_much) == "amount_exceeds_outstanding"
    assert too_much.json()["error"]["details"]["outstanding_paise"] == total

    exact = borrower.post(
        f"/api/borrower/applications/{loan['id']}/repayments", json={"amount_paise": total}
    )
    assert exact.status_code == 201 and exact.json()["outstanding_after_paise"] == 0
    done = repay(borrower, loan["id"], 1)
    assert done.status_code == 409 and error_code(done) == "loan_already_repaid"


def test_repayment_amount_must_be_positive(borrower, make_investor):
    loan = funded_loan(borrower, make_investor)
    for amount in (0, -500):
        response = borrower.post(
            f"/api/borrower/applications/{loan['id']}/repayments", json={"amount_paise": amount}
        )
        assert response.status_code == 422


def test_only_the_owner_can_record_a_repayment(borrower, make_borrower, make_investor):
    loan = funded_loan(borrower, make_investor)
    assert repay(make_borrower(), loan["id"], 1_000).status_code == 404
    assert repay(make_investor(), loan["id"], 1_000).status_code == 403
    assert borrower.get(f"/api/borrower/applications/{loan['id']}").json()["repaid_amount_paise"] == 0
