"""Investor endpoints: profile, simulated capital, marketplace, holdings, history."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import conflict, not_found
from app.models import Allocation, InvestorProfile, LoanApplication, LoanInterest, User
from app.money import new_reference
from app.schemas import (
    AllocationHistory,
    CapitalUpdate,
    HoldingList,
    InvestorProfileIn,
    InvestorProfileOut,
    MarketplaceList,
    MarketplaceLoanDetail,
    Message,
)
from app.security import require_investor
from app.serializers import (
    allocations_out,
    assessment_out,
    borrower_snapshot,
    investor_position,
    investor_profile_out,
    investors_count,
    loan_summary,
)
from app.services.matching import MATCHABLE

router = APIRouter(prefix="/api/investor", tags=["Investor"])


def investor_profile(db: Session, user: User, *, lock: bool = False) -> InvestorProfile:
    query = select(InvestorProfile).where(InvestorProfile.user_id == user.id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    profile = db.execute(query).scalar_one_or_none()
    if profile is None:
        raise conflict("profile_incomplete", "Please complete your investor profile first.")
    return profile


def marketplace_loan(db: Session, loan_id: uuid.UUID, profile: InvestorProfile) -> LoanApplication:
    """A loan this investor may look at: open for matching, or one they hold a share of."""
    loan = db.get(LoanApplication, loan_id)
    if loan is None:
        raise not_found("Loan")
    holds_share = any(a.investor_profile_id == profile.id for a in loan.allocations)
    if loan.status not in MATCHABLE and not holds_share:
        raise not_found("Loan")
    return loan


def interested_loan_ids(db: Session, profile: InvestorProfile) -> set[uuid.UUID]:
    return set(
        db.execute(
            select(LoanInterest.loan_id).where(LoanInterest.investor_profile_id == profile.id)
        ).scalars()
    )


# --------------------------------------------------------------------------- profile and capital
@router.get("/profile", response_model=InvestorProfileOut, summary="View own investor profile")
def get_profile(user: User = Depends(require_investor), db: Session = Depends(get_db)):
    profile = db.execute(
        select(InvestorProfile).where(InvestorProfile.user_id == user.id)
    ).scalar_one_or_none()
    if profile is None:
        raise not_found("Investor profile")
    return investor_profile_out(profile)


@router.put("/profile", response_model=InvestorProfileOut, summary="Create or update own investor profile")
def put_profile(
    body: InvestorProfileIn, user: User = Depends(require_investor), db: Session = Depends(get_db)
):
    """Set simulated capital and allocation preferences. The capital is a pretend figure."""
    profile = db.execute(
        select(InvestorProfile)
        .where(InvestorProfile.user_id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if profile is None:
        profile = InvestorProfile(user_id=user.id, reference=new_reference("INV"))
        db.add(profile)
    profile.available_capital_paise = body.available_capital_paise
    profile.max_risk_grade = body.max_risk_grade
    profile.max_allocation_per_loan_paise = body.max_allocation_per_loan_paise
    profile.auto_allocate = body.auto_allocate
    db.commit()
    return investor_profile_out(profile)


@router.patch("/capital", response_model=InvestorProfileOut, summary="Update available simulated capital")
def update_capital(
    body: CapitalUpdate, user: User = Depends(require_investor), db: Session = Depends(get_db)
):
    """Change the free (unallocated) simulated capital. Capital already allocated to loans is untouched."""
    profile = investor_profile(db, user, lock=True)
    profile.available_capital_paise = body.available_capital_paise
    db.commit()
    return investor_profile_out(profile)


# --------------------------------------------------------------------------- marketplace
@router.get("/marketplace", response_model=MarketplaceList, summary="Browse loans open for matching")
def marketplace(user: User = Depends(require_investor), db: Session = Depends(get_db)):
    profile = investor_profile(db, user)
    loans = db.execute(
        select(LoanApplication)
        .where(LoanApplication.status.in_(MATCHABLE))
        .order_by(LoanApplication.listed_at, LoanApplication.id)
    ).scalars().all()
    interested = interested_loan_ids(db, profile)
    items = [
        {
            **loan_summary(loan),
            "investors_count": investors_count(loan),
            "my": investor_position(loan, profile, loan.id in interested),
        }
        for loan in loans
    ]
    return {"items": items, "total": len(items)}


@router.get(
    "/marketplace/{loan_id}",
    response_model=MarketplaceLoanDetail,
    summary="Loan details and risk information",
)
def marketplace_detail(
    loan_id: uuid.UUID, user: User = Depends(require_investor), db: Session = Depends(get_db)
):
    """Risk information, pricing and funding for one loan. The borrower is never identified."""
    profile = investor_profile(db, user)
    loan = marketplace_loan(db, loan_id, profile)
    interested = loan.id in interested_loan_ids(db, profile)
    return {
        **loan_summary(loan),
        "investors_count": investors_count(loan),
        "my": investor_position(loan, profile, interested),
        "borrower": borrower_snapshot(loan),
        "assessment": assessment_out(loan),
        "allocations": allocations_out(loan, profile.id),
    }


@router.post(
    "/marketplace/{loan_id}/interest",
    response_model=Message,
    status_code=201,
    summary="Ask to join this loan's allocation",
)
def join_loan(
    loan_id: uuid.UUID, user: User = Depends(require_investor), db: Session = Depends(get_db)
):
    """Puts this investor ahead of automatic investors the next time the loan is matched."""
    profile = investor_profile(db, user)
    loan = marketplace_loan(db, loan_id, profile)
    if loan.status not in MATCHABLE:
        raise conflict("loan_not_matchable", "This loan is no longer open for matching.")
    db.add(LoanInterest(loan_id=loan.id, investor_profile_id=profile.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()  # already joined: joining twice is harmless
    return {"message": "You will be considered first when this loan is matched."}


@router.delete(
    "/marketplace/{loan_id}/interest", response_model=Message, summary="Withdraw the request to join"
)
def leave_loan(
    loan_id: uuid.UUID, user: User = Depends(require_investor), db: Session = Depends(get_db)
):
    profile = investor_profile(db, user)
    interest = db.execute(
        select(LoanInterest).where(
            LoanInterest.loan_id == loan_id, LoanInterest.investor_profile_id == profile.id
        )
    ).scalar_one_or_none()
    if interest is not None:
        db.delete(interest)
        db.commit()
    return {"message": "Your request to join this loan has been withdrawn."}


# --------------------------------------------------------------------------- holdings and history
@router.get("/allocations", response_model=HoldingList, summary="Own allocated amount per loan")
def holdings(user: User = Depends(require_investor), db: Session = Depends(get_db)):
    profile = investor_profile(db, user)
    allocations = db.execute(
        select(Allocation)
        .where(Allocation.investor_profile_id == profile.id)
        .order_by(Allocation.created_at)
    ).scalars().all()
    by_loan: dict[uuid.UUID, list[Allocation]] = {}
    for allocation in allocations:
        by_loan.setdefault(allocation.loan_id, []).append(allocation)
    items = []
    for group in by_loan.values():
        loan = group[0].loan
        amount = sum(a.amount_paise for a in group)
        items.append(
            {
                "loan": loan_summary(loan),
                "allocated_paise": amount,
                "share_of_loan_pct": round(100 * amount / loan.requested_amount_paise, 2),
                "first_allocated_at": group[0].created_at,
                "last_allocated_at": group[-1].created_at,
            }
        )
    items.sort(key=lambda item: item["last_allocated_at"], reverse=True)
    return {
        "items": items,
        "total": len(items),
        "total_allocated_paise": sum(item["allocated_paise"] for item in items),
    }


@router.get("/history", response_model=AllocationHistory, summary="Own allocation events, newest first")
def history(user: User = Depends(require_investor), db: Session = Depends(get_db)):
    profile = investor_profile(db, user)
    allocations = db.execute(
        select(Allocation)
        .where(Allocation.investor_profile_id == profile.id)
        .order_by(Allocation.created_at.desc(), Allocation.id)
    ).scalars().all()
    items = []
    for a in allocations:
        assessment = a.loan.assessment
        items.append(
            {
                "allocation_id": a.id,
                "matching_run_id": a.matching_run_id,
                "loan_id": a.loan_id,
                "loan_reference": a.loan.reference,
                "loan_status": a.loan.status,
                "risk_grade": assessment.risk_grade if assessment else None,
                "indicative_rate_bps": assessment.indicative_rate_bps if assessment else None,
                "amount_paise": a.amount_paise,
                "allocated_at": a.created_at,
            }
        )
    return {"items": items, "total": len(items)}
