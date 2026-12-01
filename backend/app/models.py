"""Database tables.

Conventions
* Every primary key is a random UUID, so nothing public is guessable or sequential.
* Money is stored as whole paise in BIGINT columns. No floats touch money.
* CHECK constraints repeat the rules the code enforces. If a bug or a race
  ever tried to overfund a loan or overdraw an investor, PostgreSQL would
  reject the transaction.
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def in_list(column: str, values) -> str:
    return f"{column} IN ({', '.join(repr(str(v)) for v in values)})"


# --------------------------------------------------------------------------- enumerations
class Role(str, enum.Enum):
    BORROWER = "BORROWER"
    INVESTOR = "INVESTOR"


class LoanStatus(str, enum.Enum):
    SUBMITTED = "SUBMITTED"
    ASSESSED = "ASSESSED"
    AVAILABLE_FOR_MATCHING = "AVAILABLE_FOR_MATCHING"
    PARTIALLY_FUNDED = "PARTIALLY_FUNDED"
    FULLY_FUNDED = "FULLY_FUNDED"
    INELIGIBLE = "INELIGIBLE"
    CANCELLED = "CANCELLED"


class EmploymentStatus(str, enum.Enum):
    EMPLOYED = "EMPLOYED"
    SELF_EMPLOYED = "SELF_EMPLOYED"
    UNEMPLOYED = "UNEMPLOYED"
    STUDENT = "STUDENT"
    RETIRED = "RETIRED"


class HousingStatus(str, enum.Enum):
    OWN = "OWN"
    MORTGAGE = "MORTGAGE"
    RENT = "RENT"
    OTHER = "OTHER"


class AuditEventType(str, enum.Enum):
    LOAN_CREATED = "LoanCreated"
    FUNDING_COMPLETED = "FundingCompleted"
    REPAYMENT_RECORDED = "RepaymentRecorded"


class AuditStatus(str, enum.Enum):
    PENDING = "PENDING"
    SUBMITTED = "SUBMITTED"
    CONFIRMED = "CONFIRMED"
    FAILED = "FAILED"


LOAN_PURPOSES = (
    "debt_consolidation", "credit_card", "home_improvement", "major_purchase",
    "small_business", "car", "medical", "wedding", "moving", "house",
    "vacation", "educational", "renewable_energy", "other",
)
GRADES = ("A", "B", "C", "D", "E", "F")


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


# --------------------------------------------------------------------------- users
class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(in_list("role", [r.value for r in Role]), name="ck_users_role"),
        CheckConstraint("email = lower(email)", name="ck_users_email_lowercase"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    terms_accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    borrower_profile: Mapped[BorrowerProfile | None] = relationship(back_populates="user")
    investor_profile: Mapped[InvestorProfile | None] = relationship(back_populates="user")


class RevokedToken(Base):
    """Tokens that were logged out before they expired."""

    __tablename__ = "revoked_tokens"

    jti: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# --------------------------------------------------------------------------- profiles
class FinancialDetailsMixin:
    """The self-declared figures the risk model needs.

    They live on the borrower profile (as defaults) and are copied onto each
    loan application, so an assessment can always be traced to its inputs.
    """

    annual_income_paise: Mapped[int] = mapped_column(BigInteger)
    employment_status: Mapped[str] = mapped_column(String(20))
    employment_tenure_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    housing_status: Mapped[str] = mapped_column(String(20))
    monthly_debt_paise: Mapped[int] = mapped_column(BigInteger)
    credit_utilisation_pct: Mapped[int] = mapped_column(Integer)
    total_credit_accounts: Mapped[int] = mapped_column(Integer)
    credit_history_years: Mapped[int] = mapped_column(Integer)
    delinquencies_2y: Mapped[int] = mapped_column(Integer)


def financial_checks(prefix: str) -> tuple:
    return (
        CheckConstraint("annual_income_paise > 0", name=f"ck_{prefix}_income_positive"),
        CheckConstraint("monthly_debt_paise >= 0", name=f"ck_{prefix}_debt_nonnegative"),
        CheckConstraint(
            in_list("employment_status", [e.value for e in EmploymentStatus]),
            name=f"ck_{prefix}_employment_status",
        ),
        CheckConstraint(
            in_list("housing_status", [h.value for h in HousingStatus]),
            name=f"ck_{prefix}_housing_status",
        ),
        CheckConstraint(
            "credit_utilisation_pct BETWEEN 0 AND 100", name=f"ck_{prefix}_utilisation_range"
        ),
    )


class BorrowerProfile(FinancialDetailsMixin, TimestampMixin, Base):
    __tablename__ = "borrower_profiles"
    __table_args__ = financial_checks("borrower_profiles")

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    user: Mapped[User] = relationship(back_populates="borrower_profile")


class InvestorProfile(TimestampMixin, Base):
    __tablename__ = "investor_profiles"
    __table_args__ = (
        CheckConstraint("available_capital_paise >= 0", name="ck_investor_available_nonnegative"),
        CheckConstraint("allocated_capital_paise >= 0", name="ck_investor_allocated_nonnegative"),
        CheckConstraint("max_allocation_per_loan_paise > 0", name="ck_investor_cap_positive"),
        CheckConstraint(in_list("max_risk_grade", GRADES), name="ck_investor_max_grade"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    reference: Mapped[str] = mapped_column(String(12), unique=True)  # shown instead of a name
    available_capital_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    allocated_capital_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    max_risk_grade: Mapped[str] = mapped_column(String(1), default="C")
    max_allocation_per_loan_paise: Mapped[int] = mapped_column(BigInteger)
    auto_allocate: Mapped[bool] = mapped_column(Boolean, default=True)

    user: Mapped[User] = relationship(back_populates="investor_profile")


# --------------------------------------------------------------------------- loans
class LoanApplication(FinancialDetailsMixin, TimestampMixin, Base):
    __tablename__ = "loan_applications"
    __table_args__ = financial_checks("loans") + (
        CheckConstraint(in_list("status", [s.value for s in LoanStatus]), name="ck_loans_status"),
        CheckConstraint("requested_amount_paise > 0", name="ck_loans_amount_positive"),
        CheckConstraint("term_months IN (36, 60)", name="ck_loans_term"),
        CheckConstraint(in_list("purpose", LOAN_PURPOSES), name="ck_loans_purpose"),
        # The two constraints that make overfunding and over-repayment impossible.
        CheckConstraint(
            "funded_amount_paise >= 0 AND funded_amount_paise <= requested_amount_paise",
            name="ck_loans_not_overfunded",
        ),
        CheckConstraint(
            "repaid_amount_paise >= 0 AND "
            "(total_repayable_paise IS NULL OR repaid_amount_paise <= total_repayable_paise)",
            name="ck_loans_not_overrepaid",
        ),
        Index("ix_loans_status_listed", "status", "listed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    reference: Mapped[str] = mapped_column(String(12), unique=True)
    borrower_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = mapped_column(String(30), default=LoanStatus.SUBMITTED.value)
    requested_amount_paise: Mapped[int] = mapped_column(BigInteger)
    term_months: Mapped[int] = mapped_column(Integer)
    purpose: Mapped[str] = mapped_column(String(30))

    funded_amount_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    total_repayable_paise: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    repaid_amount_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    ineligibility_reasons: Mapped[list | None] = mapped_column(JSONB, nullable=True)

    listed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fully_funded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    assessment: Mapped[RiskAssessment | None] = relationship(back_populates="loan")
    allocations: Mapped[list[Allocation]] = relationship(
        back_populates="loan", order_by="Allocation.created_at"
    )
    repayments: Mapped[list[Repayment]] = relationship(
        back_populates="loan", order_by="Repayment.created_at"
    )

    @property
    def remaining_amount_paise(self) -> int:
        return self.requested_amount_paise - self.funded_amount_paise

    @property
    def outstanding_paise(self) -> int | None:
        if self.total_repayable_paise is None:
            return None
        return self.total_repayable_paise - self.repaid_amount_paise


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    __table_args__ = (
        CheckConstraint(
            "probability_of_default >= 0 AND probability_of_default <= 1", name="ck_risk_pd_range"
        ),
        CheckConstraint(in_list("risk_grade", GRADES), name="ck_risk_grade"),
        CheckConstraint(
            "indicative_rate_bps = base_rate_bps + risk_premium_bps", name="ck_risk_rate_sums"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    loan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("loan_applications.id", ondelete="CASCADE"), unique=True
    )
    probability_of_default: Mapped[float] = mapped_column(Numeric(7, 6, asdecimal=False))
    risk_grade: Mapped[str] = mapped_column(String(1))
    base_rate_bps: Mapped[int] = mapped_column(Integer)
    risk_premium_bps: Mapped[int] = mapped_column(Integer)
    indicative_rate_bps: Mapped[int] = mapped_column(Integer)
    model_version: Mapped[str] = mapped_column(String(80))
    model_inputs: Mapped[dict] = mapped_column(JSONB)       # the exact features sent to the model
    explanation: Mapped[list] = mapped_column(JSONB)        # per-feature contributions
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    loan: Mapped[LoanApplication] = relationship(back_populates="assessment")


# --------------------------------------------------------------------------- funding
class LoanInterest(Base):
    """An investor asking to be considered first for one particular loan."""

    __tablename__ = "loan_interests"
    __table_args__ = (
        UniqueConstraint("loan_id", "investor_profile_id", name="uq_interest_loan_investor"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    loan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("loan_applications.id", ondelete="CASCADE"), index=True
    )
    investor_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("investor_profiles.id", ondelete="CASCADE")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Allocation(Base):
    """One slice of one loan, funded by one investor in one matching run."""

    __tablename__ = "allocations"
    __table_args__ = (CheckConstraint("amount_paise > 0", name="ck_allocations_amount_positive"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    loan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("loan_applications.id", ondelete="RESTRICT"), index=True
    )
    investor_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("investor_profiles.id", ondelete="RESTRICT"), index=True
    )
    matching_run_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    loan: Mapped[LoanApplication] = relationship(back_populates="allocations")
    investor: Mapped[InvestorProfile] = relationship()


class Repayment(Base):
    """A simulated repayment recorded by the borrower. No money moves."""

    __tablename__ = "repayments"
    __table_args__ = (
        CheckConstraint("amount_paise > 0", name="ck_repayments_amount_positive"),
        CheckConstraint("outstanding_after_paise >= 0", name="ck_repayments_outstanding_nonnegative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    loan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("loan_applications.id", ondelete="RESTRICT"), index=True
    )
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    outstanding_after_paise: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    loan: Mapped[LoanApplication] = relationship(back_populates="repayments")


# --------------------------------------------------------------------------- audit outbox
class AuditEvent(TimestampMixin, Base):
    """Outbox row: a business event waiting to be (or already) anchored on-chain.

    The row is inserted in the same transaction as the business change it
    describes, so an event can never exist without its business record or
    the other way round. A background worker then sends it to the contract.
    """

    __tablename__ = "audit_events"
    __table_args__ = (
        CheckConstraint(
            in_list("event_type", [t.value for t in AuditEventType]), name="ck_audit_event_type"
        ),
        CheckConstraint(in_list("status", [s.value for s in AuditStatus]), name="ck_audit_status"),
        # One event per business fact: retries and double submissions cannot create a second.
        UniqueConstraint("event_type", "subject_id", name="uq_audit_type_subject"),
        Index("ix_audit_status_next_attempt", "status", "next_attempt_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    event_type: Mapped[str] = mapped_column(String(30))
    loan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("loan_applications.id", ondelete="RESTRICT"), index=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(Uuid)      # the loan or the repayment
    event_id_hex: Mapped[str] = mapped_column(String(66), unique=True)
    loan_ref_hex: Mapped[str] = mapped_column(String(66))
    record_hash_hex: Mapped[str] = mapped_column(String(66))
    payload: Mapped[dict] = mapped_column(JSONB)             # what was hashed (no personal data)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    status: Mapped[str] = mapped_column(String(12), default=AuditStatus.PENDING.value)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    tx_hash: Mapped[str | None] = mapped_column(String(66), nullable=True)
    block_number: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    contract_address: Mapped[str | None] = mapped_column(String(42), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    loan: Mapped[LoanApplication] = relationship()
