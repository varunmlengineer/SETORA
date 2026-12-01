import { AUDIT_STATUS_LABEL, LOAN_STATUS_LABEL } from "@/lib/format";
import type { AuditStatus, Grade, LoanStatus } from "@/lib/types";

// Every status is a shape plus a word, so it never depends on colour alone.
type Look = { dot: string; text: string; ring?: boolean };

const LOAN_LOOK: Record<LoanStatus, Look> = {
  SUBMITTED: { dot: "bg-dim", text: "text-muted" },
  ASSESSED: { dot: "bg-ivory", text: "text-ivory" },
  AVAILABLE_FOR_MATCHING: { dot: "border border-lime", text: "text-ivory", ring: true },
  PARTIALLY_FUNDED: { dot: "bg-lime", text: "text-ivory" },
  FULLY_FUNDED: { dot: "bg-mint", text: "text-ivory" },
  INELIGIBLE: { dot: "bg-orange", text: "text-ivory" },
  CANCELLED: { dot: "bg-line-strong", text: "text-dim" },
};

const AUDIT_LOOK: Record<AuditStatus, Look> = {
  PENDING: { dot: "border border-dim", text: "text-muted", ring: true },
  SUBMITTED: { dot: "bg-orange", text: "text-ivory" },
  CONFIRMED: { dot: "bg-mint", text: "text-ivory" },
  FAILED: { dot: "bg-red", text: "text-ivory" },
};

function Badge({ look, label }: { look: Look; label: string }) {
  return (
    <span className={`inline-flex items-center gap-2 whitespace-nowrap text-[14px] font-medium ${look.text}`}>
      <span className={`h-2 w-2 flex-none rounded-full ${look.dot}`} />
      {label}
    </span>
  );
}

export function LoanStatusBadge({ status }: { status: LoanStatus }) {
  return <Badge look={LOAN_LOOK[status]} label={LOAN_STATUS_LABEL[status]} />;
}

export function AuditStatusBadge({ status }: { status: AuditStatus }) {
  return <Badge look={AUDIT_LOOK[status]} label={AUDIT_STATUS_LABEL[status]} />;
}

/** Risk grade letter. Deliberately neutral: a grade is an estimate band, not a verdict. */
export function GradeBadge({ grade, size = "md" }: { grade: Grade | null; size?: "md" | "lg" }) {
  if (!grade) return <span className="text-dim">–</span>;
  const box = size === "lg" ? "h-16 w-16 text-[34px]" : "h-8 w-8 text-[15px]";
  return (
    <span
      title={`Risk grade ${grade}`}
      className={`inline-flex flex-none items-center justify-center border border-ivory font-semibold text-ivory ${box}`}
      style={{ fontStretch: "125%" }}
    >
      <span className="sr-only">Risk grade </span>
      {grade}
    </span>
  );
}
