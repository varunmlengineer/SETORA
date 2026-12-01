"""Audit trail: what gets hashed, how the outbox row is created, how it is verified.

PostgreSQL is the source of truth. For three kinds of business event we
build a small canonical record (no names, no emails, no documents), hash it
with SHA-256 and queue that hash for the LoanAuditRegistry contract.

Verification later rebuilds the record from the live business tables and
compares its hash with the one stored on-chain. A match shows the record has
not changed since it was anchored. It says nothing about whether the
original claim (for example, that a repayment really happened) was true.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import (
    AuditEvent,
    AuditEventType,
    AuditStatus,
    LoanApplication,
    Repayment,
    utcnow,
)


# --------------------------------------------------------------------------- hashing
def canonical_json(payload: dict) -> bytes:
    """Stable serialisation: sorted keys, no spaces, UTF-8."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha256_hex(data: bytes) -> str:
    return "0x" + hashlib.sha256(data).hexdigest()


def record_hash(payload: dict) -> str:
    return sha256_hex(canonical_json(payload))


def loan_ref_hex(loan_id: uuid.UUID) -> str:
    """Opaque on-chain reference for a loan (reveals nothing about it)."""
    return sha256_hex(f"setora:loan:{loan_id}".encode())


def event_id_hex(event_type: AuditEventType, subject_id: uuid.UUID) -> str:
    """One id per business fact, so the same fact can never be recorded twice."""
    return sha256_hex(f"setora:{event_type.value}:{subject_id}".encode())


def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="microseconds")


# --------------------------------------------------------------------------- payloads
def loan_created_payload(loan: LoanApplication) -> dict:
    return {
        "schema": "setora.loan_created.v1",
        "loan_id": str(loan.id),
        "reference": loan.reference,
        "requested_amount_paise": loan.requested_amount_paise,
        "term_months": loan.term_months,
        "purpose": loan.purpose,
        "submitted_at": iso(loan.created_at),
    }


def funding_completed_payload(loan: LoanApplication) -> dict:
    allocations = sorted(loan.allocations, key=lambda a: (a.created_at, str(a.id)))
    return {
        "schema": "setora.funding_completed.v1",
        "loan_id": str(loan.id),
        "reference": loan.reference,
        "requested_amount_paise": loan.requested_amount_paise,
        "funded_amount_paise": loan.funded_amount_paise,
        "fully_funded_at": iso(loan.fully_funded_at),
        "allocations": [
            {
                "allocation_id": str(a.id),
                "investor_reference": a.investor.reference,
                "amount_paise": a.amount_paise,
                "allocated_at": iso(a.created_at),
            }
            for a in allocations
        ],
    }


def repayment_recorded_payload(loan: LoanApplication, repayment: Repayment) -> dict:
    return {
        "schema": "setora.repayment_recorded.v1",
        "loan_id": str(loan.id),
        "reference": loan.reference,
        "repayment_id": str(repayment.id),
        "amount_paise": repayment.amount_paise,
        "outstanding_after_paise": repayment.outstanding_after_paise,
        "recorded_at": iso(repayment.created_at),
    }


# --------------------------------------------------------------------------- outbox
def enqueue(
    db: Session,
    event_type: AuditEventType,
    loan: LoanApplication,
    *,
    subject_id: uuid.UUID,
    payload: dict,
    occurred_at: datetime,
) -> AuditEvent:
    """Add an outbox row to the CURRENT transaction (the caller commits).

    Because it shares the transaction with the business change, either both
    are saved or neither is.
    """
    event = AuditEvent(
        event_type=event_type.value,
        loan_id=loan.id,
        subject_id=subject_id,
        event_id_hex=event_id_hex(event_type, subject_id),
        loan_ref_hex=loan_ref_hex(loan.id),
        record_hash_hex=record_hash(payload),
        payload=payload,
        occurred_at=occurred_at,
        status=AuditStatus.PENDING.value,
        next_attempt_at=utcnow(),
    )
    db.add(event)
    return event


# --------------------------------------------------------------------------- verification
def current_payload(db: Session, event: AuditEvent) -> dict | None:
    """Rebuild the record from the business tables as they are right now."""
    loan = db.get(LoanApplication, event.loan_id)
    if loan is None:
        return None
    if event.event_type == AuditEventType.LOAN_CREATED.value:
        return loan_created_payload(loan)
    if event.event_type == AuditEventType.FUNDING_COMPLETED.value:
        if loan.fully_funded_at is None:
            return None
        return funding_completed_payload(loan)
    repayment = db.get(Repayment, event.subject_id)
    if repayment is None:
        return None
    return repayment_recorded_payload(loan, repayment)


INTEGRITY_NOTE = (
    "A matching hash shows that this record is the same as when it was anchored. "
    "It does not prove that the underlying claim or payment was truthful."
)


def verify(db: Session, event: AuditEvent, chain) -> dict:
    """Compare the live record, the stored hash and the on-chain hash."""
    from app.services.chain import ChainUnavailable  # local import keeps web3 optional here

    payload = current_payload(db, event)
    recomputed = record_hash(payload) if payload is not None else None
    record_matches = recomputed == event.record_hash_hex

    onchain_hash = None
    chain_checked = False
    chain_error = None
    if event.status == AuditStatus.CONFIRMED.value and chain is not None:
        try:
            record = chain.find_record(event.event_type, event.event_id_hex)
            chain_checked = True
            onchain_hash = record.record_hash_hex if record else None
        except ChainUnavailable as exc:
            chain_error = str(exc)

    if event.status != AuditStatus.CONFIRMED.value:
        result, message = (
            "NOT_CONFIRMED",
            f"This event is {event.status.lower()} and has not been confirmed on-chain yet, "
            "so there is nothing to verify against.",
        )
    elif not chain_checked:
        result, message = (
            "CHAIN_UNAVAILABLE",
            "The audit chain could not be reached, so the on-chain hash was not checked."
            + (f" ({chain_error})" if chain_error else ""),
        )
    elif onchain_hash is None:
        result, message = (
            "MISMATCH",
            "No matching event was found in the audit contract for this record.",
        )
    elif record_matches and onchain_hash == event.record_hash_hex:
        result, message = ("VERIFIED", "The current record matches the hash stored on-chain.")
    else:
        result, message = (
            "MISMATCH",
            "The current record does not match the hash stored on-chain. "
            "The record has changed since it was anchored.",
        )

    return {
        "audit_event_id": event.id,
        "status": event.status,
        "result": result,
        "message": message,
        "recomputed_record_hash": recomputed,
        "stored_record_hash": event.record_hash_hex,
        "onchain_record_hash": onchain_hash,
        "record_matches_stored": record_matches,
        "chain_checked": chain_checked,
        "checked_at": utcnow(),
        "note": INTEGRITY_NOTE,
    }
