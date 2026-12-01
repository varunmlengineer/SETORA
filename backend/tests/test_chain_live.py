"""End-to-end audit flow against a REAL local Hardhat node.

These tests are skipped unless the node is running and the contract is deployed:

    cd blockchain && npm run node          (terminal 1)
    cd blockchain && npm run deploy        (terminal 2)
    cd backend && pytest -m chain          (terminal 2)
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.config import REPO_ROOT, get_settings
from app.database import get_session_factory
from app.main import app
from app.models import AuditEvent
from app.services import audit
from app.services.audit_worker import process_once
from app.services.chain import ChainError, ChainUnavailable, Web3ChainClient
from tests.conftest import listed_loan

pytestmark = pytest.mark.chain

RPC_URL = "http://127.0.0.1:8545"
DEPLOYMENT = REPO_ROOT / "blockchain" / "deployments" / "localhost.json"
# Hardhat's published development key for account #1. It is printed by every
# `hardhat node`, controls no real funds and must never be used on a real network.
HARDHAT_WRITER_KEY = "0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d"
RS = 100


@pytest.fixture
def chain():
    if not DEPLOYMENT.exists():
        pytest.skip("contract not deployed (run: npm run deploy in blockchain/)")
    client = Web3ChainClient(RPC_URL, DEPLOYMENT, HARDHAT_WRITER_KEY)
    if not client.is_available():
        pytest.skip("Hardhat node is not running on 127.0.0.1:8545")
    try:
        client.is_recorded("0x" + "11" * 32)
    except (ChainError, ChainUnavailable) as exc:  # e.g. node restarted, contract not redeployed
        pytest.skip(f"audit contract not reachable: {exc}")
    app.state.chain = client
    yield client
    app.state.chain = None


def random_b32() -> str:
    return "0x" + uuid.uuid4().hex + uuid.uuid4().hex


def test_adapter_submit_receipt_lookup_and_duplicate_rejection(chain):
    event_id, loan_ref, record = random_b32(), random_b32(), random_b32()
    assert chain.is_recorded(event_id) is False

    tx_hash = chain.submit("FundingCompleted", event_id, loan_ref, record)
    mined = chain.wait_for_record("FundingCompleted", tx_hash, timeout=20)
    assert mined is not None
    assert (mined.event_id_hex, mined.loan_ref_hex, mined.record_hash_hex) == (event_id, loan_ref, record)
    assert mined.block_number > 0 and mined.tx_hash == tx_hash and mined.recorded_at > 0

    assert chain.is_recorded(event_id) is True
    assert chain.find_record("FundingCompleted", event_id) == mined
    assert chain.find_record("LoanCreated", event_id) is None           # recorded under another type

    for event_type in ("LoanCreated", "FundingCompleted", "RepaymentRecorded"):
        with pytest.raises(ChainError):                                   # contract reverts duplicates
            chain.submit(event_type, event_id, loan_ref, record)
    with pytest.raises(ChainError):                                       # contract reverts zero values
        chain.submit("LoanCreated", random_b32(), "0x" + "00" * 32, record)


def test_business_events_are_anchored_confirmed_and_verifiable(chain, borrower, make_investor, db):
    make_investor(2_00_000)
    loan = listed_loan(borrower)
    borrower.post(f"/api/matching/loans/{loan['id']}/run")
    borrower.post(f"/api/borrower/applications/{loan['id']}/repayments", json={"amount_paise": 7_500 * RS})

    stats = process_once(get_session_factory(), chain, get_settings())
    assert stats["confirmed"] == 3 and stats["failed"] == 0

    events = db.execute(select(AuditEvent).order_by(AuditEvent.created_at)).scalars().all()
    assert [e.event_type for e in events] == ["LoanCreated", "FundingCompleted", "RepaymentRecorded"]
    for event in events:
        assert event.status == "CONFIRMED" and event.block_number > 0
        assert event.contract_address == chain.contract_address
        onchain = chain.find_record(event.event_type, event.event_id_hex)
        assert onchain.record_hash_hex == event.record_hash_hex == audit.record_hash(event.payload)
        assert onchain.tx_hash == event.tx_hash and onchain.loan_ref_hex == audit.loan_ref_hex(event.loan_id)

    listed = borrower.get("/api/audit/events").json()["items"]
    for item in listed:
        result = borrower.post(f"/api/audit/events/{item['id']}/verify").json()
        assert result["result"] == "VERIFIED" and result["chain_checked"] is True

    # Running the worker again sends nothing new.
    assert process_once(get_session_factory(), chain, get_settings())["processed"] == 0
