"""Audit outbox, the worker's state machine, verification and access control."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.database import get_session_factory
from app.main import app
from app.models import AuditEvent, AuditEventType, LoanApplication
from app.services import audit
from app.services.audit_worker import process_once
from tests.conftest import apply, listed_loan
from tests.fakes import FakeChain

RS = 100


@pytest.fixture
def chain():
    fake = FakeChain()
    app.state.chain = fake
    yield fake
    app.state.chain = None


def work(chain) -> dict:
    return process_once(get_session_factory(), chain, get_settings())


def events(client, **params) -> list[dict]:
    return client.get("/api/audit/events", params=params).json()["items"]


def full_story(borrower, make_investor) -> dict:
    """Apply, list, fund, repay once -> three audit events."""
    make_investor(2_00_000)
    loan = listed_loan(borrower)
    borrower.post(f"/api/matching/loans/{loan['id']}/run")
    borrower.post(f"/api/borrower/applications/{loan['id']}/repayments", json={"amount_paise": 5_000 * RS})
    return loan


# --------------------------------------------------------------------------- hashing
def test_hashing_is_canonical_and_deterministic():
    one = {"b": 2, "a": {"y": 1, "x": [3, 2, 1]}}
    two = {"a": {"x": [3, 2, 1], "y": 1}, "b": 2}
    assert audit.canonical_json(one) == b'{"a":{"x":[3,2,1],"y":1},"b":2}'
    assert audit.record_hash(one) == audit.record_hash(two)
    assert audit.record_hash(one) != audit.record_hash({**one, "b": 3})
    digest = audit.record_hash(one)
    assert digest.startswith("0x") and len(digest) == 66


def test_event_ids_are_unique_per_fact_and_type():
    subject = uuid.uuid4()
    ids = {audit.event_id_hex(t, subject) for t in AuditEventType}
    assert len(ids) == 3
    assert audit.event_id_hex(AuditEventType.LOAN_CREATED, subject) == audit.event_id_hex(
        AuditEventType.LOAN_CREATED, subject)


# --------------------------------------------------------------------------- worker
def test_pending_events_are_never_shown_as_confirmed(borrower):
    apply(borrower)
    (event,) = events(borrower)
    assert event["status"] == "PENDING"
    assert event["tx_hash"] is None and event["block_number"] is None and event["confirmed_at"] is None


def test_without_a_chain_events_simply_wait(borrower):
    apply(borrower)
    assert work(None) == {"processed": 0, "confirmed": 0, "failed": 0, "waiting": 0}
    assert events(borrower)[0]["status"] == "PENDING"


def test_worker_confirms_events_only_after_a_matching_receipt(borrower, make_investor, chain):
    full_story(borrower, make_investor)
    stats = work(chain)
    assert stats["confirmed"] == 3 and chain.submissions == 3
    listed = events(borrower)
    assert {e["event_type"] for e in listed} == {"LoanCreated", "FundingCompleted", "RepaymentRecorded"}
    for event in listed:
        assert event["status"] == "CONFIRMED"
        assert event["tx_hash"].startswith("0x") and event["block_number"] >= 1
        assert event["contract_address"] == chain.contract_address and event["confirmed_at"]
        assert chain.records[event["event_id"]].record_hash_hex == event["record_hash"]
    assert work(chain)["processed"] == 0          # nothing left to do, nothing sent twice
    assert chain.submissions == 3


def test_unreachable_chain_is_not_counted_as_a_failure(borrower, chain, db):
    apply(borrower)
    chain.down = True
    assert work(chain)["confirmed"] == 0
    event = db.execute(select(AuditEvent)).scalar_one()
    assert event.status == "PENDING" and event.attempts == 0 and "not reachable" in event.last_error

    chain.down = False
    event.next_attempt_at = event.created_at      # skip the retry delay
    db.commit()
    assert work(chain)["confirmed"] == 1


def test_submitted_event_waits_for_mining_before_it_is_confirmed(borrower, chain, db):
    apply(borrower)
    chain.hold_mining = True
    work(chain)
    event = db.execute(select(AuditEvent)).scalar_one()
    assert event.status == "SUBMITTED" and event.tx_hash and event.block_number is None
    assert events(borrower)[0]["status"] == "SUBMITTED"

    chain.mine_held()
    event.next_attempt_at = event.created_at
    db.commit()
    work(chain)
    db.refresh(event)
    assert event.status == "CONFIRMED" and event.block_number == 1
    assert chain.submissions == 1                 # the same transaction, not a second one


def test_rejected_transactions_are_retried_then_marked_failed(borrower, chain, db):
    apply(borrower)
    chain.reject = True
    settings = get_settings()
    for attempt in range(1, settings.audit_max_attempts + 1):
        work(chain)
        event = db.execute(select(AuditEvent)).scalar_one()
        db.refresh(event)
        assert event.attempts == attempt
        if attempt < settings.audit_max_attempts:
            assert event.status == "PENDING"
            event.next_attempt_at = event.created_at
            db.commit()
    assert event.status == "FAILED" and "reverted" in event.last_error
    assert work(chain)["processed"] == 0          # failed events are left alone
    assert events(borrower)[0]["status"] == "FAILED"


def test_duplicate_protection_adopts_an_event_that_is_already_on_chain(borrower, chain, db):
    """Simulates a crash after the transaction was sent but before the row was updated."""
    apply(borrower)
    event = db.execute(select(AuditEvent)).scalar_one()
    chain.submit(event.event_type, event.event_id_hex, event.loan_ref_hex, event.record_hash_hex)
    assert chain.submissions == 1

    work(chain)
    db.refresh(event)
    assert event.status == "CONFIRMED" and event.tx_hash == chain.records[event.event_id_hex].tx_hash
    assert chain.submissions == 1                 # not sent a second time


def test_on_chain_event_with_a_different_hash_is_not_accepted(borrower, chain, db):
    apply(borrower)
    event = db.execute(select(AuditEvent)).scalar_one()
    chain.submit(event.event_type, event.event_id_hex, event.loan_ref_hex, "0x" + "ab" * 32)
    work(chain)
    db.refresh(event)
    assert event.status == "PENDING" and event.attempts == 1 and "does not match" in event.last_error


def test_one_event_per_business_fact(borrower, db):
    from sqlalchemy.exc import IntegrityError

    loan_id = uuid.UUID(apply(borrower)["id"])
    loan = db.get(LoanApplication, loan_id)
    audit.enqueue(db, AuditEventType.LOAN_CREATED, loan, subject_id=loan.id,
                  payload=audit.loan_created_payload(loan), occurred_at=loan.created_at)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


# --------------------------------------------------------------------------- verification
def test_verification_passes_for_an_untouched_record(borrower, make_investor, chain):
    full_story(borrower, make_investor)
    work(chain)
    for event in events(borrower):
        result = borrower.post(f"/api/audit/events/{event['id']}/verify").json()
        assert result["result"] == "VERIFIED", result
        assert result["recomputed_record_hash"] == result["stored_record_hash"] == result["onchain_record_hash"]
        assert "does not prove" in result["note"]


def test_verification_detects_a_changed_record(borrower, make_investor, chain, db):
    loan = full_story(borrower, make_investor)
    work(chain)
    row = db.get(LoanApplication, uuid.UUID(loan["id"]))
    row.purpose = "vacation"                      # tamper with the business record
    db.commit()

    by_type = {e["event_type"]: e for e in events(borrower)}
    changed = borrower.post(f"/api/audit/events/{by_type['LoanCreated']['id']}/verify").json()
    assert changed["result"] == "MISMATCH" and changed["record_matches_stored"] is False
    assert changed["recomputed_record_hash"] != changed["onchain_record_hash"]
    untouched = borrower.post(f"/api/audit/events/{by_type['RepaymentRecorded']['id']}/verify").json()
    assert untouched["result"] == "VERIFIED"      # purpose is not part of a repayment record


def test_verification_of_unconfirmed_or_unreachable_events(borrower, chain):
    apply(borrower)
    (event,) = events(borrower)
    pending = borrower.post(f"/api/audit/events/{event['id']}/verify").json()
    assert pending["result"] == "NOT_CONFIRMED" and pending["onchain_record_hash"] is None

    work(chain)
    chain.down = True
    offline = borrower.post(f"/api/audit/events/{event['id']}/verify").json()
    assert offline["result"] == "CHAIN_UNAVAILABLE" and offline["chain_checked"] is False


# --------------------------------------------------------------------------- access control
def test_audit_records_are_only_visible_to_parties_of_the_loan(borrower, make_borrower, make_investor, chain):
    holder = make_investor(2_00_000)
    loan = listed_loan(borrower)
    borrower.post(f"/api/matching/loans/{loan['id']}/run")
    work(chain)
    event_id = events(borrower)[0]["id"]

    assert len(events(borrower)) == 2 and len(events(holder)) == 2         # borrower and investor in the loan
    assert len(events(holder, loan_id=loan["id"])) == 2
    detail = holder.get(f"/api/audit/events/{event_id}")
    assert detail.status_code == 200 and "payload" in detail.json()
    assert holder.get(f"/api/audit/loans/{loan['id']}").json()["total"] == 2

    for stranger in (make_borrower(), make_investor(10_000)):
        assert events(stranger) == []
        assert stranger.get(f"/api/audit/events/{event_id}").status_code == 404
        assert stranger.post(f"/api/audit/events/{event_id}/verify").status_code == 404
        assert stranger.get(f"/api/audit/loans/{loan['id']}").status_code == 404
