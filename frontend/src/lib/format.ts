import type { AuditStatus, LoanStatus } from "./types";

const DATE = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" });
const DATE_TIME = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

export const formatDate = (iso: string | null | undefined) => (iso ? DATE.format(new Date(iso)) : "–");
export const formatDateTime = (iso: string | null | undefined) => (iso ? DATE_TIME.format(new Date(iso)) : "–");

/** "debt_consolidation" -> "Debt consolidation" */
export function humanise(value: string): string {
  const text = value.replace(/_/g, " ").toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export const LOAN_STATUS_LABEL: Record<LoanStatus, string> = {
  SUBMITTED: "Submitted",
  ASSESSED: "Assessed",
  AVAILABLE_FOR_MATCHING: "Open for matching",
  PARTIALLY_FUNDED: "Partially funded",
  FULLY_FUNDED: "Fully funded",
  INELIGIBLE: "Not eligible",
  CANCELLED: "Cancelled",
};

export const AUDIT_STATUS_LABEL: Record<AuditStatus, string> = {
  PENDING: "Pending",
  SUBMITTED: "Submitted to chain",
  CONFIRMED: "Confirmed",
  FAILED: "Failed",
};

export const AUDIT_EVENT_LABEL: Record<string, string> = {
  LoanCreated: "Loan created",
  FundingCompleted: "Funding completed",
  RepaymentRecorded: "Repayment recorded",
};

export const EMPLOYMENT_LABEL: Record<string, string> = {
  EMPLOYED: "Employed",
  SELF_EMPLOYED: "Self-employed",
  UNEMPLOYED: "Not working",
  STUDENT: "Student",
  RETIRED: "Retired",
};

export const HOUSING_LABEL: Record<string, string> = {
  OWN: "Own home, no home loan",
  MORTGAGE: "Own home, with a home loan",
  RENT: "Renting",
  OTHER: "Other (for example, living with family)",
};

/** 0x1234…abcd for long hashes in tight spaces. The full value is always available on the detail page. */
export function shortHash(hash: string | null | undefined, lead = 10, tail = 6): string {
  if (!hash) return "–";
  return hash.length <= lead + tail + 1 ? hash : `${hash.slice(0, lead)}…${hash.slice(-tail)}`;
}
