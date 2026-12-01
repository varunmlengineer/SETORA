// Shapes returned by the Setora API. Money is always whole paise.

export type Role = "BORROWER" | "INVESTOR";
export type Grade = "A" | "B" | "C" | "D" | "E" | "F";

export type LoanStatus =
  | "SUBMITTED"
  | "ASSESSED"
  | "AVAILABLE_FOR_MATCHING"
  | "PARTIALLY_FUNDED"
  | "FULLY_FUNDED"
  | "INELIGIBLE"
  | "CANCELLED";

export type AuditStatus = "PENDING" | "SUBMITTED" | "CONFIRMED" | "FAILED";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  profile_completed: boolean;
  created_at: string;
}

export interface FinancialDetails {
  annual_income_paise: number;
  employment_status: string;
  employment_tenure_years: number | null;
  housing_status: string;
  monthly_debt_paise: number;
  credit_utilisation_pct: number;
  total_credit_accounts: number;
  credit_history_years: number;
  delinquencies_2y: number;
}

export interface Contribution {
  feature: string;
  label: string;
  contribution: number;
  direction: "raises" | "lowers";
}

export interface RiskAssessment {
  probability_of_default: number;
  risk_grade: Grade;
  base_rate_bps: number;
  risk_premium_bps: number;
  indicative_rate_bps: number;
  model_version: string;
  assessed_at: string;
  explanation: Contribution[];
  model_inputs: Record<string, unknown>;
}

export interface Allocation {
  id: string;
  investor_reference: string;
  amount_paise: number;
  share_pct: number;
  allocated_at: string;
  is_you: boolean;
}

export interface Reason {
  code: string;
  message: string;
}

export interface LoanSummary {
  id: string;
  reference: string;
  status: LoanStatus;
  requested_amount_paise: number;
  term_months: number;
  purpose: string;
  funded_amount_paise: number;
  remaining_amount_paise: number;
  funding_percentage: number;
  risk_grade: Grade | null;
  probability_of_default: number | null;
  indicative_rate_bps: number | null;
  total_repayable_paise: number | null;
  repaid_amount_paise: number;
  outstanding_paise: number | null;
  created_at: string;
  listed_at: string | null;
  fully_funded_at: string | null;
}

export interface LoanDetail extends LoanSummary {
  financial_details: FinancialDetails;
  ineligibility_reasons: Reason[] | null;
  assessment: RiskAssessment | null;
  allocations: Allocation[];
  assessment_error: Reason | null;
}

export interface Repayment {
  id: string;
  loan_id: string;
  loan_reference: string;
  amount_paise: number;
  outstanding_after_paise: number;
  recorded_at: string;
}

export interface InvestorProfile {
  id: string;
  reference: string;
  available_capital_paise: number;
  allocated_capital_paise: number;
  total_capital_paise: number;
  max_risk_grade: Grade;
  max_allocation_per_loan_paise: number;
  auto_allocate: boolean;
  updated_at: string;
}

export interface InvestorPosition {
  interested: boolean;
  allocated_paise: number;
  within_grade_limit: boolean;
  cap_remaining_paise: number;
  eligible: boolean;
  ineligible_reason: string | null;
}

export interface MarketplaceLoan extends LoanSummary {
  investors_count: number;
  my: InvestorPosition;
}

export interface BorrowerSnapshot {
  employment_status: string;
  employment_tenure_years: number | null;
  housing_status: string;
  debt_to_income_pct: number;
  loan_to_income_pct: number;
  credit_utilisation_pct: number;
  total_credit_accounts: number;
  credit_history_years: number;
  delinquencies_2y: number;
}

export interface MarketplaceLoanDetail extends MarketplaceLoan {
  borrower: BorrowerSnapshot;
  assessment: RiskAssessment;
  allocations: Allocation[];
}

export interface Holding {
  loan: LoanSummary;
  allocated_paise: number;
  share_of_loan_pct: number;
  first_allocated_at: string;
  last_allocated_at: string;
}

export interface HoldingList extends Page<Holding> {
  total_allocated_paise: number;
}

export interface AllocationEvent {
  allocation_id: string;
  matching_run_id: string;
  loan_id: string;
  loan_reference: string;
  loan_status: LoanStatus;
  risk_grade: Grade | null;
  indicative_rate_bps: number | null;
  amount_paise: number;
  allocated_at: string;
}

export interface MatchingResult {
  loan_id: string;
  loan_reference: string;
  status: LoanStatus;
  requested_amount_paise: number;
  funded_amount_paise: number;
  remaining_amount_paise: number;
  funding_percentage: number;
  run_id: string;
  allocated_in_this_run_paise: number;
  allocations: { allocation_id: string; investor_reference: string; amount_paise: number; allocated_at: string }[];
  message: string | null;
}

export interface AuditEvent {
  id: string;
  event_type: "LoanCreated" | "FundingCompleted" | "RepaymentRecorded";
  loan_id: string;
  loan_reference: string;
  occurred_at: string;
  status: AuditStatus;
  tx_hash: string | null;
  block_number: number | null;
  contract_address: string | null;
  record_hash: string;
  event_id: string;
  loan_ref: string;
  attempts: number;
  last_error: string | null;
  submitted_at: string | null;
  confirmed_at: string | null;
  payload?: Record<string, unknown>;
}

export interface Verification {
  audit_event_id: string;
  status: AuditStatus;
  result: "VERIFIED" | "MISMATCH" | "NOT_CONFIRMED" | "CHAIN_UNAVAILABLE";
  message: string;
  recomputed_record_hash: string | null;
  stored_record_hash: string;
  onchain_record_hash: string | null;
  record_matches_stored: boolean;
  chain_checked: boolean;
  checked_at: string;
  note: string;
}

export interface Policy {
  grades: { grade: Grade; pd_from: number; pd_to: number }[];
  pricing: {
    formula: string;
    base_rate_bps: number;
    loss_severity_bps: number;
    max_rate_bps: number;
    risk_premium_rule: string;
  };
  loan_limits: { min_amount_paise: number; max_amount_paise: number; terms_months: number[] };
  eligibility: {
    max_debt_to_income_pct: number;
    max_loan_to_income: number;
    min_credit_accounts: number;
    max_listable_pd: number;
  };
  investor_limits: { max_simulated_capital_paise: number; min_allocation_cap_paise: number };
  matching_rule: string[];
  loan_purposes: string[];
  employment_statuses: string[];
  housing_statuses: string[];
  disclaimer: string;
}

export interface Metrics {
  roc_auc: number;
  pr_auc: number;
  brier: number;
  threshold: number;
  precision: number;
  recall: number;
  f1: number;
  accuracy: number;
  confusion_matrix: { tn: number; fp: number; fn: number; tp: number };
  calibration: { bin: number; count: number; mean_predicted: number; observed_rate: number }[];
}

export interface ModelCard {
  model_version: string;
  model_type: string;
  trained_at: string | null;
  dataset: { name: string | null; url: string | null; rows: number | null; target_rate: number | null };
  split: { strategy: string; train: number; validation: number; test: number } | null;
  features: { name: string; label: string }[];
  test_metrics: Metrics | null;
  baseline_test_metrics: Metrics | null;
  global_influence: { method: string; features: { feature: string; share: number }[] } | null;
  explanation_method: string;
  limitations: string[];
}

export interface Page<T> {
  items: T[];
  total: number;
}
