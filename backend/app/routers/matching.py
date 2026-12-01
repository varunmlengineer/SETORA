"""Matching endpoints: run the engine, read funding progress.

Who may run the engine
* The borrower who owns the loan.
* Any investor with a completed profile (they are a party to the allocation).
Nobody else: unauthenticated requests get 401, other borrowers get 404.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import not_found
from app.models import InvestorProfile, LoanApplication, Role, User
from app.routers.investor import investor_profile, marketplace_loan
from app.schemas import FundingDetail, MatchingBatchResult, MatchingResult
from app.security import get_current_user, require_investor
from app.serializers import allocations_out, investors_count
from app.services.matching import funding_snapshot, run_matching_for_all, run_matching_for_loan

router = APIRouter(prefix="/api/matching", tags=["Matching"])


def authorised_loan(db: Session, loan_id: uuid.UUID, user: User) -> tuple[LoanApplication, InvestorProfile | None]:
    if user.role == Role.BORROWER.value:
        loan = db.execute(
            select(LoanApplication).where(
                LoanApplication.id == loan_id, LoanApplication.borrower_id == user.id
            )
        ).scalar_one_or_none()
        if loan is None:
            raise not_found("Loan")
        return loan, None
    profile = investor_profile(db, user)
    return marketplace_loan(db, loan_id, profile), profile


@router.post(
    "/loans/{loan_id}/run", response_model=MatchingResult, summary="Run the matching engine for one loan"
)
def run_for_loan(
    loan_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Allocate eligible investor capital to this loan using the documented greedy rule.

    Returns the allocations made by this run plus the loan's new funding position.
    """
    authorised_loan(db, loan_id, user)
    db.rollback()  # end the read-only permission check before the locking transaction starts
    return run_matching_for_loan(db, loan_id)


@router.post("/run", response_model=MatchingBatchResult, summary="Run the matching engine for every open loan")
def run_for_all(user: User = Depends(require_investor), db: Session = Depends(get_db)):
    """Matches all open loans, oldest listing first. Investors only."""
    investor_profile(db, user)
    results = run_matching_for_all(db)
    return {"items": results, "total": len(results)}


@router.get(
    "/loans/{loan_id}", response_model=FundingDetail, summary="Funding progress and allocation breakdown"
)
def funding(loan_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    loan, profile = authorised_loan(db, loan_id, user)
    return {
        **funding_snapshot(loan),
        "allocations": allocations_out(loan, profile.id if profile else None),
        "investors_count": investors_count(loan),
    }
