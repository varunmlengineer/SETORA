import Link from "next/link";
import { Arrow, Meter } from "@/components/ui";
import { GradeBadge, LoanStatusBadge } from "@/components/ui/badges";
import { humanise } from "@/lib/format";
import { formatINR, formatRate } from "@/lib/money";
import type { LoanSummary } from "@/lib/types";

const FUNDING_STATES = ["AVAILABLE_FOR_MATCHING", "PARTIALLY_FUNDED", "FULLY_FUNDED"];

/** A borrower's loans as a list of rows that work from phone to desktop. */
export function LoanRows({ loans, hrefFor }: { loans: LoanSummary[]; hrefFor: (loan: LoanSummary) => string }) {
  return (
    <ul className="m-0 flex list-none flex-col border-b border-line p-0">
      {loans.map((loan) => (
        <li key={loan.id} className="border-t border-line">
          <Link href={hrefFor(loan)}
            className="group grid items-center gap-x-6 gap-y-3 py-5 md:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,1.2fr)_auto]">
            <div className="flex min-w-0 items-center gap-4">
              <GradeBadge grade={loan.risk_grade} />
              <div className="min-w-0">
                <p className="truncate text-[17px] font-semibold group-hover:text-lime">
                  {formatINR(loan.requested_amount_paise)} for {humanise(loan.purpose).toLowerCase()}
                </p>
                <p className="meta mt-0.5">{loan.reference}, {loan.term_months} months</p>
              </div>
            </div>
            <div className="flex flex-col gap-1">
              <LoanStatusBadge status={loan.status} />
              <span className="text-[14px] text-muted">
                {loan.indicative_rate_bps ? `${formatRate(loan.indicative_rate_bps)} indicative` : "No rate yet"}
              </span>
            </div>
            <div>
              {FUNDING_STATES.includes(loan.status) ? (
                <>
                  <Meter percent={loan.funding_percentage} label={`Funding progress for ${loan.reference}`}
                    tone={loan.status === "FULLY_FUNDED" ? "mint" : "lime"} />
                  <p className="num mt-2 text-[13.5px] text-muted">
                    {formatINR(loan.funded_amount_paise)} of {formatINR(loan.requested_amount_paise)} funded
                  </p>
                </>
              ) : (
                <p className="text-[14px] text-dim">Not listed for funding</p>
              )}
            </div>
            <Arrow className="hidden h-5 w-5 text-dim group-hover:text-lime md:block" />
          </Link>
        </li>
      ))}
    </ul>
  );
}
