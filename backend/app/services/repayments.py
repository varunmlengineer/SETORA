"""Simulated repayments. A borrower records that a repayment happened; no money moves.

Total repayable is fixed when the loan becomes fully funded:
    principal + simple interest at the indicative rate for the whole term.
Each recorded repayment reduces the outstanding balance and can never exceed it.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import bad_request, conflict, not_found
from app.models import AuditEventType, LoanApplication, LoanStatus, Repayment, User
from app.services import audit


def record_repayment(db: Session, loan_id: uuid.UUID, borrower: User, amount_paise: int) -> Repayment:
    # Lock the loan so two repayments submitted together cannot both pass the balance check.
    loan = db.execute(
        select(LoanApplication)
        .where(LoanApplication.id == loan_id, LoanApplication.borrower_id == borrower.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if loan is None:
        raise not_found("Loan")
    if loan.status != LoanStatus.FULLY_FUNDED.value or loan.total_repayable_paise is None:
        db.rollback()
        raise conflict(
            "loan_not_repayable", "Repayments can only be recorded once a loan is fully funded."
        )
    outstanding = loan.total_repayable_paise - loan.repaid_amount_paise
    if outstanding == 0:
        db.rollback()
        raise conflict("loan_already_repaid", "This loan has already been repaid in full.")
    if amount_paise > outstanding:
        db.rollback()
        raise bad_request(
            "amount_exceeds_outstanding",
            "The repayment is larger than the outstanding balance.",
            {"outstanding_paise": outstanding},
        )

    loan.repaid_amount_paise += amount_paise
    repayment = Repayment(
        loan_id=loan.id,
        amount_paise=amount_paise,
        outstanding_after_paise=outstanding - amount_paise,
    )
    db.add(repayment)
    db.flush()  # assigns the id and timestamp that the audit record refers to
    audit.enqueue(
        db,
        AuditEventType.REPAYMENT_RECORDED,
        loan,
        subject_id=repayment.id,
        payload=audit.repayment_recorded_payload(loan, repayment),
        occurred_at=repayment.created_at,
    )
    db.commit()
    return repayment
