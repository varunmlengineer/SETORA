"""Audit trail endpoints. Users only see events for loans they are a party to."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import not_found
from app.models import Allocation, AuditEvent, InvestorProfile, LoanApplication, Role, User
from app.schemas import AuditEventDetail, AuditEventList, VerificationOut
from app.security import get_current_user
from app.serializers import audit_event_out
from app.services import audit

router = APIRouter(prefix="/api/audit", tags=["Audit trail"])


def visible_loans(user: User):
    """Sub-query of loan ids whose audit trail this user may read."""
    if user.role == Role.BORROWER.value:
        return select(LoanApplication.id).where(LoanApplication.borrower_id == user.id)
    return (
        select(Allocation.loan_id)
        .join(InvestorProfile, Allocation.investor_profile_id == InvestorProfile.id)
        .where(InvestorProfile.user_id == user.id)
    )


def visible_event(db: Session, event_id: uuid.UUID, user: User) -> AuditEvent:
    event = db.execute(
        select(AuditEvent).where(
            AuditEvent.id == event_id, AuditEvent.loan_id.in_(visible_loans(user))
        )
    ).scalar_one_or_none()
    if event is None:
        raise not_found("Audit event")
    return event


@router.get("/events", response_model=AuditEventList, summary="Audit records for the user's loans")
def list_events(
    loan_id: uuid.UUID | None = Query(default=None, description="Only this loan"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(AuditEvent).where(AuditEvent.loan_id.in_(visible_loans(user)))
    if loan_id is not None:
        query = query.where(AuditEvent.loan_id == loan_id)
    events = db.execute(query.order_by(AuditEvent.occurred_at.desc(), AuditEvent.id)).scalars().all()
    return {"items": [audit_event_out(e) for e in events], "total": len(events)}


@router.get("/loans/{loan_id}", response_model=AuditEventList, summary="Audit history of one loan")
def loan_history(
    loan_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    allowed = db.execute(
        select(LoanApplication.id).where(
            LoanApplication.id == loan_id, LoanApplication.id.in_(visible_loans(user))
        )
    ).first()
    if allowed is None:
        raise not_found("Loan")
    events = db.execute(
        select(AuditEvent).where(AuditEvent.loan_id == loan_id).order_by(AuditEvent.occurred_at)
    ).scalars().all()
    return {"items": [audit_event_out(e) for e in events], "total": len(events)}


@router.get("/events/{event_id}", response_model=AuditEventDetail, summary="One audit record")
def get_event(
    event_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return audit_event_out(visible_event(db, event_id, user), detail=True)


@router.post(
    "/events/{event_id}/verify", response_model=VerificationOut, summary="Verify an audit record"
)
def verify_event(
    event_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Rebuild the record from the database, hash it and compare with the on-chain hash.

    A match establishes integrity against the stored reference. It does not
    prove the original business claim or payment was truthful.
    """
    event = visible_event(db, event_id, user)
    return audit.verify(db, event, request.app.state.chain)
