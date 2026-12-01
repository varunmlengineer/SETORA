"""Borrower endpoints: profile, loan applications, risk assessment, repayments."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import AppError, conflict, not_found
from app.models import (
    AuditEventType,
    BorrowerProfile,
    LoanApplication,
    LoanStatus,
    Repayment,
    User,
    utcnow,
)
from app.money import new_reference
from app.schemas import (
    BorrowerProfileOut,
    FinancialDetails,
    LoanCreate,
    LoanDetail,
    LoanList,
    RepaymentCreate,
    RepaymentList,
    RepaymentOut,
    RiskAssessmentOut,
)
from app.security import require_borrower
from app.serializers import (
    FINANCIAL_FIELDS,
    assessment_out,
    borrower_profile_out,
    loan_detail,
    loan_summary,
    repayment_out,
)
from app.services import audit
from app.services.assessment import assess_loan
from app.services.repayments import record_repayment

router = APIRouter(prefix="/api/borrower", tags=["Borrower"])


def owned_loan(db: Session, loan_id: uuid.UUID, user: User) -> LoanApplication:
    """A borrower's own loan. Someone else's loan looks exactly like a missing one."""
    loan = db.execute(
        select(LoanApplication).where(
            LoanApplication.id == loan_id, LoanApplication.borrower_id == user.id
        )
    ).scalar_one_or_none()
    if loan is None:
        raise not_found("Loan application")
    return loan


def enum_values(data: dict) -> dict:
    return {k: (v.value if hasattr(v, "value") else v) for k, v in data.items()}


# --------------------------------------------------------------------------- profile
@router.get("/profile", response_model=BorrowerProfileOut, summary="View own borrower profile")
def get_profile(user: User = Depends(require_borrower), db: Session = Depends(get_db)):
    profile = db.execute(
        select(BorrowerProfile).where(BorrowerProfile.user_id == user.id)
    ).scalar_one_or_none()
    if profile is None:
        raise not_found("Borrower profile")
    return borrower_profile_out(profile)


@router.put("/profile", response_model=BorrowerProfileOut, summary="Create or update own borrower profile")
def put_profile(
    body: FinancialDetails, user: User = Depends(require_borrower), db: Session = Depends(get_db)
):
    profile = db.execute(
        select(BorrowerProfile).where(BorrowerProfile.user_id == user.id)
    ).scalar_one_or_none()
    values = enum_values(body.model_dump())
    if profile is None:
        profile = BorrowerProfile(user_id=user.id, **values)
        db.add(profile)
    else:
        for field, value in values.items():
            setattr(profile, field, value)
    db.commit()
    return borrower_profile_out(profile)


# --------------------------------------------------------------------------- applications
@router.post(
    "/applications", response_model=LoanDetail, status_code=201, summary="Submit a loan application"
)
def create_application(
    body: LoanCreate,
    request: Request,
    user: User = Depends(require_borrower),
    db: Session = Depends(get_db),
):
    """Save the application, then assess it.

    Step 1 saves the application as SUBMITTED together with its LoanCreated
    audit record (one transaction). Step 2 runs the eligibility rules and the
    risk model. If the model is unavailable the application stays SUBMITTED,
    the response says so in ``assessment_error``, and the assessment can be
    retried. A probability is never made up.
    """
    has_profile = db.execute(
        select(BorrowerProfile.id).where(BorrowerProfile.user_id == user.id)
    ).first()
    if not has_profile:
        raise conflict("profile_incomplete", "Please complete your borrower profile before applying.")
    values = enum_values(body.model_dump())
    loan = LoanApplication(
        reference=new_reference("LN"),
        borrower_id=user.id,
        status=LoanStatus.SUBMITTED.value,
        requested_amount_paise=values["requested_amount_paise"],
        term_months=values["term_months"],
        purpose=values["purpose"],
        **{field: values[field] for field in FINANCIAL_FIELDS},
    )
    db.add(loan)
    db.flush()
    audit.enqueue(
        db,
        AuditEventType.LOAN_CREATED,
        loan,
        subject_id=loan.id,
        payload=audit.loan_created_payload(loan),
        occurred_at=loan.created_at,
    )
    db.commit()

    assessment_error = None
    try:
        assess_loan(db, loan, request.app.state.risk_model)
    except AppError as exc:
        db.rollback()
        assessment_error = {"code": exc.code, "message": exc.message}
    db.refresh(loan)
    return loan_detail(loan, assessment_error)


@router.get("/applications", response_model=LoanList, summary="List own applications")
def list_applications(user: User = Depends(require_borrower), db: Session = Depends(get_db)):
    loans = db.execute(
        select(LoanApplication)
        .where(LoanApplication.borrower_id == user.id)
        .order_by(LoanApplication.created_at.desc())
    ).scalars().all()
    return {"items": [loan_summary(loan) for loan in loans], "total": len(loans)}


@router.get("/applications/{loan_id}", response_model=LoanDetail, summary="View one own application")
def get_application(
    loan_id: uuid.UUID, user: User = Depends(require_borrower), db: Session = Depends(get_db)
):
    return loan_detail(owned_loan(db, loan_id, user))


@router.get(
    "/applications/{loan_id}/risk-assessment",
    response_model=RiskAssessmentOut,
    summary="View the risk assessment of an own application",
)
def get_risk_assessment(
    loan_id: uuid.UUID, user: User = Depends(require_borrower), db: Session = Depends(get_db)
):
    loan = owned_loan(db, loan_id, user)
    if loan.assessment is None:
        raise not_found("Risk assessment")
    return assessment_out(loan)


@router.post(
    "/applications/{loan_id}/assess",
    response_model=LoanDetail,
    summary="Retry the assessment of a submitted application",
)
def retry_assessment(
    loan_id: uuid.UUID,
    request: Request,
    user: User = Depends(require_borrower),
    db: Session = Depends(get_db),
):
    loan = owned_loan(db, loan_id, user)
    assess_loan(db, loan, request.app.state.risk_model)
    return loan_detail(loan)


@router.post(
    "/applications/{loan_id}/list",
    response_model=LoanDetail,
    summary="Accept the indicative terms and list the loan for matching",
)
def list_for_matching(
    loan_id: uuid.UUID, user: User = Depends(require_borrower), db: Session = Depends(get_db)
):
    loan = owned_loan(db, loan_id, user)
    if loan.status != LoanStatus.ASSESSED.value:
        raise conflict("not_listable", "Only an assessed application can be listed for matching.")
    loan.status = LoanStatus.AVAILABLE_FOR_MATCHING.value
    loan.listed_at = utcnow()
    db.commit()
    return loan_detail(loan)


@router.post(
    "/applications/{loan_id}/cancel", response_model=LoanDetail, summary="Cancel an unfunded application"
)
def cancel_application(
    loan_id: uuid.UUID, user: User = Depends(require_borrower), db: Session = Depends(get_db)
):
    # Lock the row: a matching run must not fund a loan while it is being cancelled.
    loan = db.execute(
        select(LoanApplication)
        .where(LoanApplication.id == loan_id, LoanApplication.borrower_id == user.id)
        .with_for_update()
    ).scalar_one_or_none()
    if loan is None:
        raise not_found("Loan application")
    cancellable = (
        LoanStatus.SUBMITTED.value,
        LoanStatus.ASSESSED.value,
        LoanStatus.AVAILABLE_FOR_MATCHING.value,
    )
    if loan.status not in cancellable or loan.funded_amount_paise > 0:
        db.rollback()
        raise conflict(
            "not_cancellable", "An application can only be cancelled before any capital is allocated to it."
        )
    loan.status = LoanStatus.CANCELLED.value
    loan.cancelled_at = utcnow()
    db.commit()
    return loan_detail(loan)


# --------------------------------------------------------------------------- repayments
@router.post(
    "/applications/{loan_id}/repayments",
    response_model=RepaymentOut,
    status_code=201,
    summary="Record a simulated repayment",
)
def create_repayment(
    loan_id: uuid.UUID,
    body: RepaymentCreate,
    user: User = Depends(require_borrower),
    db: Session = Depends(get_db),
):
    """Record that a repayment was made. This is a simulation: no money moves."""
    repayment = record_repayment(db, loan_id, user, body.amount_paise)
    return repayment_out(repayment, repayment.loan)


@router.get(
    "/applications/{loan_id}/repayments",
    response_model=RepaymentList,
    summary="Repayment history of one own loan",
)
def loan_repayments(
    loan_id: uuid.UUID, user: User = Depends(require_borrower), db: Session = Depends(get_db)
):
    loan = owned_loan(db, loan_id, user)
    items = [repayment_out(r, loan) for r in reversed(loan.repayments)]
    return {"items": items, "total": len(items)}


@router.get("/repayments", response_model=RepaymentList, summary="Repayment history across own loans")
def all_repayments(user: User = Depends(require_borrower), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Repayment, LoanApplication)
        .join(LoanApplication, Repayment.loan_id == LoanApplication.id)
        .where(LoanApplication.borrower_id == user.id)
        .order_by(Repayment.created_at.desc())
    ).all()
    total = db.execute(
        select(func.count(Repayment.id))
        .join(LoanApplication, Repayment.loan_id == LoanApplication.id)
        .where(LoanApplication.borrower_id == user.id)
    ).scalar_one()
    return {"items": [repayment_out(r, loan) for r, loan in rows], "total": total}
