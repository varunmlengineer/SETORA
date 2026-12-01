import type { LoanStatus } from "@/lib/types";

const STAGES: { status: LoanStatus; label: string }[] = [
  { status: "SUBMITTED", label: "Submitted" },
  { status: "ASSESSED", label: "Assessed" },
  { status: "AVAILABLE_FOR_MATCHING", label: "Open for matching" },
  { status: "PARTIALLY_FUNDED", label: "Partially funded" },
  { status: "FULLY_FUNDED", label: "Fully funded" },
];

/** The loan's position in its lifecycle. Stopped loans (not eligible, cancelled) show no track. */
export function LoanLifecycle({ status }: { status: LoanStatus }) {
  const index = STAGES.findIndex((stage) => stage.status === status);
  if (index === -1) return null;
  return (
    <ol className="m-0 grid list-none grid-cols-5 p-0" aria-label="Loan progress">
      {STAGES.map((stage, i) => {
        const done = i < index;
        const current = i === index;
        return (
          <li key={stage.status} aria-current={current ? "step" : undefined}
            className={`relative border-t pt-3.5 ${done || current ? "border-lime" : "border-line-strong"}`}>
            <span className={`absolute -top-[5px] left-0 h-[9px] w-[9px] rounded-full ${
              current ? "bg-lime ring-4 ring-lime/20" : done ? "bg-lime" : "border border-line-strong bg-ink"}`} />
            <span className={`block pr-2 text-[13px] leading-snug sm:text-[14px] ${
              current ? "font-semibold text-ivory" : done ? "text-muted" : "text-dim"}`}>
              {stage.label}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
