"""Request and response shapes. Money is always whole paise (integers)."""
from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app import risk_policy
from app.models import LOAN_PURPOSES, EmploymentStatus, HousingStatus, Role

Grade = Literal["A", "B", "C", "D", "E", "F"]


# --------------------------------------------------------------------------- auth
class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Role
    accept_terms: bool

    @field_validator("full_name")
    @classmethod
    def tidy_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Please enter your full name.")
        return value

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("password")
    @classmethod
    def strong_enough(cls, value: str) -> str:
        if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("Password must contain at least one letter and one number.")
        return value

    @field_validator("accept_terms")
    @classmethod
    def must_accept(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("You need to accept the terms and privacy notice to register.")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, value: str) -> str:
        return value.strip().lower()


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: Role
    profile_completed: bool
    created_at: datetime


class AuthResponse(BaseModel):
    user: UserOut
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime


class Message(BaseModel):
    message: str


# --------------------------------------------------------------------------- borrower
class FinancialDetails(BaseModel):
    """Self-declared figures. They are exactly what the risk model needs, nothing more."""

    annual_income_paise: int = Field(gt=0, le=10**13, description="Yearly income before tax, in paise")
    employment_status: EmploymentStatus
    employment_tenure_years: int | None = Field(
        default=None, ge=0, le=60, description="Years in current work; required if employed"
    )
    housing_status: HousingStatus
    monthly_debt_paise: int = Field(
        ge=0, le=10**12,
        description="Existing monthly debt repayments (EMIs, card minimums), excluding rent and home-loan EMI",
    )
    credit_utilisation_pct: int = Field(ge=0, le=100, description="Share of credit-card limit in use")
    total_credit_accounts: int = Field(ge=0, le=99, description="Credit accounts ever held, open or closed")
    credit_history_years: int = Field(ge=0, le=65, description="Years since the first credit account")
    delinquencies_2y: int = Field(ge=0, le=29, description="Payments 30+ days late in the past two years")

    @model_validator(mode="after")
    def tenure_follows_status(self):
        working = self.employment_status in (EmploymentStatus.EMPLOYED, EmploymentStatus.SELF_EMPLOYED)
        if working and self.employment_tenure_years is None:
            raise ValueError("Please say how many years you have been in your current work.")
        if not working:
            self.employment_tenure_years = None
        return self


class BorrowerProfileOut(FinancialDetails):
    id: uuid.UUID
    updated_at: datetime


class LoanCreate(FinancialDetails):
    requested_amount_paise: int = Field(
        ge=risk_policy.MIN_LOAN_PAISE, le=risk_policy.MAX_LOAN_PAISE
    )
    term_months: int
    purpose: str

    @field_validator("term_months")
    @classmethod
    def allowed_term(cls, value: int) -> int:
        if value not in risk_policy.ALLOWED_TERMS_MONTHS:
            options = " or ".join(str(t) for t in risk_policy.ALLOWED_TERMS_MONTHS)
            raise ValueError(f"Loan duration must be {options} months.")
        return value

    @field_validator("purpose")
    @classmethod
    def known_purpose(cls, value: str) -> str:
        if value not in LOAN_PURPOSES:
            raise ValueError("Please choose a loan purpose from the list.")
        return value


class Contribution(BaseModel):
    feature: str
    label: str
    contribution: float = Field(description="Push on the estimate in log-odds; positive raises it")
    direction: Literal["raises", "lowers"]


class RiskAssessmentOut(BaseModel):
    probability_of_default: float
    risk_grade: Grade
    base_rate_bps: int
    risk_premium_bps: int
    indicative_rate_bps: int
    model_version: str
    assessed_at: datetime
    explanation: list[Contribution]
    model_inputs: dict


class AllocationOut(BaseModel):
    id: uuid.UUID
    investor_reference: str
    amount_paise: int
    share_pct: float = Field(description="Share of the requested amount")
    allocated_at: datetime
    is_you: bool = False


class Reason(BaseModel):
    code: str
    message: str


class LoanSummary(BaseModel):
    id: uuid.UUID
    reference: str
    status: str
    requested_amount_paise: int
    term_months: int
    purpose: str
    funded_amount_paise: int
    remaining_amount_paise: int
    funding_percentage: float
    risk_grade: Grade | None
    probability_of_default: float | None
    indicative_rate_bps: int | None
    total_repayable_paise: int | None
    repaid_amount_paise: int
    outstanding_paise: int | None
    created_at: datetime
    listed_at: datetime | None
    fully_funded_at: datetime | None


class LoanDetail(LoanSummary):
    financial_details: FinancialDetails
    ineligibility_reasons: list[Reason] | None
    assessment: RiskAssessmentOut | None
    allocations: list[AllocationOut]
    assessment_error: Reason | None = Field(
        default=None, description="Set when the application was saved but could not be assessed yet"
    )


class LoanList(BaseModel):
    items: list[LoanSummary]
    total: int


class RepaymentCreate(BaseModel):
    amount_paise: int = Field(gt=0, le=10**13)


class RepaymentOut(BaseModel):
    id: uuid.UUID
    loan_id: uuid.UUID
    loan_reference: str
    amount_paise: int
    outstanding_after_paise: int
    recorded_at: datetime


class RepaymentList(BaseModel):
    items: list[RepaymentOut]
    total: int


# --------------------------------------------------------------------------- investor
class InvestorProfileIn(BaseModel):
    available_capital_paise: int = Field(
        ge=0, le=risk_policy.MAX_SIMULATED_CAPITAL_PAISE,
        description="Simulated capital that is free to allocate. Not real money.",
    )
    max_risk_grade: Grade = Field(description="Riskiest grade this investor accepts")
    max_allocation_per_loan_paise: int = Field(
        ge=risk_policy.MIN_ALLOCATION_CAP_PAISE, le=risk_policy.MAX_SIMULATED_CAPITAL_PAISE
    )
    auto_allocate: bool = Field(description="Take part in matching automatically")


class CapitalUpdate(BaseModel):
    available_capital_paise: int = Field(ge=0, le=risk_policy.MAX_SIMULATED_CAPITAL_PAISE)


class InvestorProfileOut(BaseModel):
    id: uuid.UUID
    reference: str
    available_capital_paise: int
    allocated_capital_paise: int
    total_capital_paise: int
    max_risk_grade: Grade
    max_allocation_per_loan_paise: int
    auto_allocate: bool
    updated_at: datetime


class BorrowerSnapshot(BaseModel):
    """What an investor may see about the borrower: ratios and counts, never identity or income."""

    employment_status: str
    employment_tenure_years: int | None
    housing_status: str
    debt_to_income_pct: float
    loan_to_income_pct: float
    credit_utilisation_pct: int
    total_credit_accounts: int
    credit_history_years: int
    delinquencies_2y: int


class InvestorPosition(BaseModel):
    interested: bool
    allocated_paise: int
    within_grade_limit: bool
    cap_remaining_paise: int
    eligible: bool
    ineligible_reason: str | None


class MarketplaceLoan(LoanSummary):
    investors_count: int
    my: InvestorPosition


class MarketplaceList(BaseModel):
    items: list[MarketplaceLoan]
    total: int


class MarketplaceLoanDetail(MarketplaceLoan):
    borrower: BorrowerSnapshot
    assessment: RiskAssessmentOut
    allocations: list[AllocationOut]


class Holding(BaseModel):
    loan: LoanSummary
    allocated_paise: int
    share_of_loan_pct: float
    first_allocated_at: datetime
    last_allocated_at: datetime


class HoldingList(BaseModel):
    items: list[Holding]
    total: int
    total_allocated_paise: int


class AllocationEvent(BaseModel):
    allocation_id: uuid.UUID
    matching_run_id: uuid.UUID
    loan_id: uuid.UUID
    loan_reference: str
    loan_status: str
    risk_grade: Grade | None
    indicative_rate_bps: int | None
    amount_paise: int
    allocated_at: datetime


class AllocationHistory(BaseModel):
    items: list[AllocationEvent]
    total: int


# --------------------------------------------------------------------------- matching
class MatchedAllocation(BaseModel):
    allocation_id: uuid.UUID
    investor_reference: str
    amount_paise: int
    allocated_at: datetime


class FundingProgress(BaseModel):
    loan_id: uuid.UUID
    loan_reference: str
    status: str
    requested_amount_paise: int
    funded_amount_paise: int
    remaining_amount_paise: int
    funding_percentage: float


class MatchingResult(FundingProgress):
    run_id: uuid.UUID
    allocated_in_this_run_paise: int
    allocations: list[MatchedAllocation]
    message: str | None


class MatchingBatchResult(BaseModel):
    items: list[MatchingResult]
    total: int


class FundingDetail(FundingProgress):
    allocations: list[AllocationOut]
    investors_count: int


# --------------------------------------------------------------------------- audit
class AuditEventOut(BaseModel):
    id: uuid.UUID
    event_type: str
    loan_id: uuid.UUID
    loan_reference: str
    occurred_at: datetime
    status: str
    tx_hash: str | None
    block_number: int | None
    contract_address: str | None
    record_hash: str
    event_id: str
    loan_ref: str
    attempts: int
    last_error: str | None
    submitted_at: datetime | None
    confirmed_at: datetime | None


class AuditEventDetail(AuditEventOut):
    payload: dict = Field(description="The canonical record that was hashed. Contains no personal data.")


class AuditEventList(BaseModel):
    items: list[AuditEventOut]
    total: int


class VerificationOut(BaseModel):
    audit_event_id: uuid.UUID
    status: str
    result: Literal["VERIFIED", "MISMATCH", "NOT_CONFIRMED", "CHAIN_UNAVAILABLE"]
    message: str
    recomputed_record_hash: str | None
    stored_record_hash: str
    onchain_record_hash: str | None
    record_matches_stored: bool
    chain_checked: bool
    checked_at: datetime
    note: str


# --------------------------------------------------------------------------- meta
class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: bool
    risk_model: bool
    risk_model_version: str | None
    audit_chain: Literal["connected", "unreachable", "not_configured"]
    audit_worker: bool
    simulated: bool = True

    model_config = ConfigDict(protected_namespaces=())
