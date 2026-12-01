"""The loan-matching engine: a deterministic, rule-based greedy allocator.

Two layers:

* ``plan_allocations`` is a pure function. Given what a loan still needs and
  a list of candidates it returns who contributes how much. No database, no
  clock, no randomness: the same input always gives the same output, which
  makes the rule easy to unit-test and to explain.
* ``run_matching_for_loan`` wraps the plan in ONE database transaction. It
  locks the loan row and the investor rows first (SELECT ... FOR UPDATE), so
  two matching requests arriving at the same moment cannot both spend the
  same capital or overfund the same loan. CHECK constraints on the tables
  are the last line of defence.

The rule itself is written out in app/risk_policy.py (MATCHING_RULE).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import risk_policy
from app.errors import conflict, not_found
from app.models import (
    Allocation,
    AuditEventType,
    InvestorProfile,
    LoanApplication,
    LoanInterest,
    LoanStatus,
    utcnow,
)
from app.money import simple_interest_paise
from app.services import audit

MATCHABLE = (LoanStatus.AVAILABLE_FOR_MATCHING.value, LoanStatus.PARTIALLY_FUNDED.value)


@dataclass(frozen=True)
class Candidate:
    investor_profile_id: uuid.UUID
    available_paise: int
    cap_remaining_paise: int
    joined_loan_at: datetime | None     # when the investor asked to join this loan, if they did
    profile_created_at: datetime


@dataclass(frozen=True)
class PlannedAllocation:
    investor_profile_id: uuid.UUID
    amount_paise: int


def order_candidates(candidates: list[Candidate]) -> list[Candidate]:
    """Deterministic allocation order.

    1. Investors who asked to join this loan, earliest request first.
    2. Everyone else, largest available capital first.
    Ties: older profile first, then profile id.
    """
    joined = [c for c in candidates if c.joined_loan_at is not None]
    automatic = [c for c in candidates if c.joined_loan_at is None]
    joined.sort(key=lambda c: (c.joined_loan_at, c.profile_created_at, str(c.investor_profile_id)))
    automatic.sort(
        key=lambda c: (-c.available_paise, c.profile_created_at, str(c.investor_profile_id))
    )
    return joined + automatic


def plan_allocations(remaining_paise: int, candidates: list[Candidate]) -> list[PlannedAllocation]:
    """Greedy fractional allocation. Never exceeds ``remaining_paise`` in total,
    an investor's available capital, or an investor's per-loan cap."""
    if remaining_paise < 0:
        raise ValueError("remaining amount cannot be negative")
    plan: list[PlannedAllocation] = []
    for candidate in order_candidates(candidates):
        if remaining_paise == 0:
            break
        amount = min(remaining_paise, candidate.available_paise, candidate.cap_remaining_paise)
        if amount <= 0:
            continue
        plan.append(PlannedAllocation(candidate.investor_profile_id, amount))
        remaining_paise -= amount
    return plan


def funding_snapshot(loan: LoanApplication) -> dict:
    return {
        "loan_id": loan.id,
        "loan_reference": loan.reference,
        "status": loan.status,
        "requested_amount_paise": loan.requested_amount_paise,
        "funded_amount_paise": loan.funded_amount_paise,
        "remaining_amount_paise": loan.remaining_amount_paise,
        "funding_percentage": round(100 * loan.funded_amount_paise / loan.requested_amount_paise, 2),
    }


def run_matching_for_loan(db: Session, loan_id: uuid.UUID) -> dict:
    """Match one loan. Everything below happens in a single transaction."""
    # populate_existing: if this session already holds the loan (the router loaded it to
    # check permissions), overwrite that copy with the freshly locked row.
    loan = db.execute(
        select(LoanApplication)
        .where(LoanApplication.id == loan_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if loan is None:
        raise not_found("Loan")
    if loan.status not in MATCHABLE:
        db.rollback()
        raise conflict(
            "loan_not_matchable",
            "Only loans that are available for matching or partially funded can be matched.",
        )
    grade = loan.assessment.risk_grade

    # Lock every investor row that could contribute, always in id order so that
    # concurrent runs queue up behind each other instead of deadlocking.
    profiles = db.execute(
        select(InvestorProfile)
        .where(InvestorProfile.available_capital_paise > 0)
        .order_by(InvestorProfile.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalars().all()

    joined_at = dict(
        db.execute(
            select(LoanInterest.investor_profile_id, LoanInterest.created_at).where(
                LoanInterest.loan_id == loan.id
            )
        ).all()
    )
    already = dict(
        db.execute(
            select(Allocation.investor_profile_id, func.sum(Allocation.amount_paise))
            .where(Allocation.loan_id == loan.id)
            .group_by(Allocation.investor_profile_id)
        ).all()
    )

    candidates = []
    by_id = {}
    for profile in profiles:
        if not risk_policy.grade_within(grade, profile.max_risk_grade):
            continue
        if not profile.auto_allocate and profile.id not in joined_at:
            continue
        cap_remaining = profile.max_allocation_per_loan_paise - int(already.get(profile.id, 0))
        if cap_remaining <= 0:
            continue
        by_id[profile.id] = profile
        candidates.append(
            Candidate(
                investor_profile_id=profile.id,
                available_paise=profile.available_capital_paise,
                cap_remaining_paise=cap_remaining,
                joined_loan_at=joined_at.get(profile.id),
                profile_created_at=profile.created_at,
            )
        )

    run_id = uuid.uuid4()
    now = utcnow()
    created: list[Allocation] = []
    for planned in plan_allocations(loan.remaining_amount_paise, candidates):
        profile = by_id[planned.investor_profile_id]
        profile.available_capital_paise -= planned.amount_paise
        profile.allocated_capital_paise += planned.amount_paise
        loan.funded_amount_paise += planned.amount_paise
        allocation = Allocation(
            loan_id=loan.id,
            investor_profile_id=profile.id,
            matching_run_id=run_id,
            amount_paise=planned.amount_paise,
            created_at=now,
        )
        db.add(allocation)
        created.append(allocation)

    if loan.funded_amount_paise == loan.requested_amount_paise:
        # Only now, with the full amount committed in this transaction, is the loan "funded".
        loan.status = LoanStatus.FULLY_FUNDED.value
        loan.fully_funded_at = now
        loan.total_repayable_paise = loan.requested_amount_paise + simple_interest_paise(
            loan.requested_amount_paise, loan.assessment.indicative_rate_bps, loan.term_months
        )
        db.flush()
        db.refresh(loan, attribute_names=["allocations"])
        audit.enqueue(
            db,
            AuditEventType.FUNDING_COMPLETED,
            loan,
            subject_id=loan.id,
            payload=audit.funding_completed_payload(loan),
            occurred_at=now,
        )
    elif loan.funded_amount_paise > 0:
        loan.status = LoanStatus.PARTIALLY_FUNDED.value

    db.commit()

    result = funding_snapshot(loan)
    result.update(
        run_id=run_id,
        allocated_in_this_run_paise=sum(a.amount_paise for a in created),
        allocations=[
            {
                "allocation_id": a.id,
                "investor_reference": by_id[a.investor_profile_id].reference,
                "amount_paise": a.amount_paise,
                "allocated_at": a.created_at,
            }
            for a in created
        ],
        message=None
        if created
        else "No eligible investor capital was available for this loan, so nothing was allocated.",
    )
    return result


def run_matching_for_all(db: Session) -> list[dict]:
    """Match every matchable loan, oldest listing first. One transaction per loan."""
    loan_ids = db.execute(
        select(LoanApplication.id)
        .where(LoanApplication.status.in_(MATCHABLE))
        .order_by(LoanApplication.listed_at, LoanApplication.id)
    ).scalars().all()
    db.rollback()  # end the read transaction before the per-loan transactions start
    results = []
    for loan_id in loan_ids:
        try:
            results.append(run_matching_for_loan(db, loan_id))
        except Exception:
            db.rollback()
            raise
    return results
