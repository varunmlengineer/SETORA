"""Background worker that moves audit events from the outbox to the chain.

    PENDING --submit tx--> SUBMITTED --receipt + expected event--> CONFIRMED
        \\                      \\
         \\-- repeated failure --+--> FAILED

Rules
* An event becomes CONFIRMED only after a successful receipt containing the
  expected event with the expected hashes has been read back from the node.
* If the node is unreachable the event just waits; that is not a failure.
* Duplicate protection: before sending, the worker asks the contract whether
  the event id is already recorded (for example after a crash between
  "sent" and "saved"). If so it adopts the existing on-chain record instead
  of sending again. The contract also rejects duplicates itself.

The worker runs as an asyncio task inside the API process (see app/main.py).
It can also be run on its own:  python -m app.services.audit_worker
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.models import AuditEvent, AuditStatus, utcnow
from app.services.chain import ChainError, ChainRecord, ChainUnavailable

logger = logging.getLogger("setora.audit")


def _matches(event: AuditEvent, record: ChainRecord) -> bool:
    return (
        record.event_name == event.event_type
        and record.event_id_hex == event.event_id_hex
        and record.loan_ref_hex == event.loan_ref_hex
        and record.record_hash_hex == event.record_hash_hex
    )


def _confirm(event: AuditEvent, record: ChainRecord) -> None:
    if not _matches(event, record):
        raise ChainError("the on-chain event does not match the audit record")
    event.status = AuditStatus.CONFIRMED.value
    event.tx_hash = record.tx_hash
    event.block_number = record.block_number
    event.contract_address = record.contract_address
    event.confirmed_at = utcnow()
    event.last_error = None


def _process_event(db: Session, event: AuditEvent, chain, settings: Settings) -> str:
    """Advance one event as far as possible. Returns the resulting status."""
    try:
        if event.status == AuditStatus.PENDING.value:
            if chain.is_recorded(event.event_id_hex):
                record = chain.find_record(event.event_type, event.event_id_hex)
                if record is None:
                    raise ChainError("event id is recorded on-chain but its event could not be found")
                _confirm(event, record)
                db.commit()
                return event.status
            event.tx_hash = chain.submit(
                event.event_type, event.event_id_hex, event.loan_ref_hex, event.record_hash_hex
            )
            event.status = AuditStatus.SUBMITTED.value
            event.submitted_at = utcnow()
            event.contract_address = chain.contract_address
            # Keep other workers away from this row while we wait for its receipt.
            event.next_attempt_at = utcnow() + timedelta(
                seconds=settings.chain_receipt_timeout_seconds + settings.audit_retry_seconds
            )
            db.commit()  # remember the transaction hash before waiting for the receipt

        record = chain.wait_for_record(
            event.event_type, event.tx_hash, settings.chain_receipt_timeout_seconds
        )
        if record is None:  # not mined yet: look again on the next round
            event.next_attempt_at = utcnow() + timedelta(seconds=settings.audit_retry_seconds)
            db.commit()
            return event.status
        _confirm(event, record)
        db.commit()
    except ChainUnavailable as exc:
        db.rollback()
        event.last_error = str(exc)[:500]
        event.next_attempt_at = utcnow() + timedelta(seconds=settings.audit_retry_seconds)
        db.commit()
    except (ChainError, ValueError) as exc:
        db.rollback()
        event.attempts += 1
        event.last_error = str(exc)[:500]
        if event.attempts >= settings.audit_max_attempts:
            event.status = AuditStatus.FAILED.value
        else:
            event.status = AuditStatus.PENDING.value
            event.tx_hash = None
            event.submitted_at = None
            event.next_attempt_at = utcnow() + timedelta(
                seconds=settings.audit_retry_seconds * event.attempts
            )
        db.commit()
        logger.warning("Audit event %s attempt %s failed: %s", event.id, event.attempts, exc)
    return event.status


def process_once(
    session_factory: sessionmaker[Session], chain, settings: Settings, limit: int = 20
) -> dict:
    """Process due outbox rows once. Safe to run from several workers at the same time."""
    stats = {"processed": 0, "confirmed": 0, "failed": 0, "waiting": 0}
    if chain is None:
        return stats
    for _ in range(limit):
        with session_factory() as db:
            # SKIP LOCKED: a row another worker is handling is simply passed over.
            event = db.execute(
                select(AuditEvent)
                .where(
                    AuditEvent.status.in_(
                        [AuditStatus.PENDING.value, AuditStatus.SUBMITTED.value]
                    ),
                    AuditEvent.next_attempt_at <= utcnow(),
                )
                .order_by(AuditEvent.created_at)
                .limit(1)
                .with_for_update(skip_locked=True)
            ).scalar_one_or_none()
            if event is None:
                break
            status = _process_event(db, event, chain, settings)
            stats["processed"] += 1
            if status == AuditStatus.CONFIRMED.value:
                stats["confirmed"] += 1
            elif status == AuditStatus.FAILED.value:
                stats["failed"] += 1
            else:
                stats["waiting"] += 1
                if not chain.is_available():
                    break  # node is down: stop this round instead of touching every row
    return stats


async def run_forever(session_factory, chain, settings: Settings) -> None:
    logger.info("Audit worker started (every %ss)", settings.audit_worker_interval_seconds)
    while True:
        try:
            await asyncio.to_thread(process_once, session_factory, chain, settings)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Audit worker round failed")
        await asyncio.sleep(settings.audit_worker_interval_seconds)


if __name__ == "__main__":
    from app.database import get_session_factory
    from app.services.chain import build_chain_client

    logging.basicConfig(level=logging.INFO)
    _settings = get_settings()
    asyncio.run(run_forever(get_session_factory(), build_chain_client(_settings), _settings))
