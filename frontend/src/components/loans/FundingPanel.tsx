import { EmptyState, Meter } from "@/components/ui";
import { formatDateTime } from "@/lib/format";
import { formatINR } from "@/lib/money";
import type { Allocation, LoanSummary } from "@/lib/types";

interface Contributor {
  reference: string;
  amount: number;
  isYou: boolean;
}

const ROW = 52; // height of one investor row, px
const GAP = 10;

/**
 * Who funds what: investors on the left, the loan on the right, one fine line per contribution.
 * The loan bar is drawn to scale, so the unfunded part is visible as empty space.
 */
function AllocationFlow({ loan, contributors }: { loan: LoanSummary; contributors: Contributor[] }) {
  const height = Math.max(contributors.length * (ROW + GAP) - GAP, 150);
  const scale = height / loan.requested_amount_paise;
  let offset = 0;
  const segments = contributors.map((c, index) => {
    const size = Math.max(c.amount * scale, 3);
    const segment = { ...c, top: offset, size, from: index * (ROW + GAP) + ROW / 2, to: offset + size / 2 };
    offset += size;
    return segment;
  });

  return (
    <figure className="m-0">
      <div className="flex items-stretch">
        <ul className="m-0 flex w-[46%] max-w-[300px] list-none flex-col p-0" style={{ gap: GAP }}>
          {segments.map((s) => (
            <li key={s.reference} style={{ height: ROW }}
              className={`flex flex-col justify-center border px-3 ${s.isYou ? "border-lime" : "border-line-strong"}`}>
              <span className="truncate font-mono text-[12.5px] text-muted">
                {s.reference}{s.isYou && <span className="ml-2 font-sans font-semibold text-lime">You</span>}
              </span>
              <span className="num text-[15px] font-medium">{formatINR(s.amount)}</span>
            </li>
          ))}
        </ul>
        <svg viewBox={`0 0 100 ${height}`} preserveAspectRatio="none" aria-hidden="true"
          className="min-w-[36px] flex-1" style={{ height }}>
          {segments.map((s) => (
            <path key={s.reference} d={`M0 ${s.from} C 50 ${s.from}, 50 ${s.to}, 100 ${s.to}`} fill="none"
              stroke={s.isYou ? "#D7FF78" : "#8C968C"} strokeWidth={s.isYou ? 1.75 : 1.25}
              vectorEffect="non-scaling-stroke" />
          ))}
        </svg>
        <div className="relative w-[22%] min-w-[84px] max-w-[150px] border border-line-strong" style={{ height }}>
          {segments.map((s) => (
            <div key={s.reference} className="absolute inset-x-0 border-b-2 border-ink"
              style={{ top: s.top, height: s.size, background: s.isYou ? "#D7FF78" : "#56D6B0" }} />
          ))}
        </div>
      </div>
      <figcaption className="mt-3 flex flex-wrap justify-between gap-x-6 gap-y-1 text-[13.5px] text-muted">
        <span>{contributors.length === 1 ? "1 investor" : `${contributors.length} investors`} contributing</span>
        <span>
          Loan requirement {formatINR(loan.requested_amount_paise)}
          {loan.remaining_amount_paise > 0 && `, ${formatINR(loan.remaining_amount_paise)} still open`}
        </span>
      </figcaption>
    </figure>
  );
}

export function FundingPanel({ loan, allocations }: { loan: LoanSummary; allocations: Allocation[] }) {
  // One entry per investor, in the order they first contributed.
  const byInvestor = new Map<string, Contributor>();
  for (const a of allocations) {
    const entry = byInvestor.get(a.investor_reference) ?? { reference: a.investor_reference, amount: 0, isYou: a.is_you };
    entry.amount += a.amount_paise;
    byInvestor.set(a.investor_reference, entry);
  }
  const contributors = [...byInvestor.values()];
  const showsYou = contributors.some((c) => c.isYou);

  return (
    <div className="flex flex-col gap-9">
      <div>
        <div className="mb-3 flex flex-wrap items-end justify-between gap-x-8 gap-y-2">
          <p className="text-[clamp(26px,3vw,36px)] font-semibold leading-none">
            {loan.funding_percentage.toFixed(loan.funding_percentage % 1 ? 1 : 0)}% funded
          </p>
          <p className="num text-[15px] text-muted">
            {formatINR(loan.funded_amount_paise)} of {formatINR(loan.requested_amount_paise)}
          </p>
        </div>
        <Meter percent={loan.funding_percentage} label="Funding progress" tone={loan.remaining_amount_paise === 0 ? "mint" : "lime"} />
        <p className="mt-2.5 text-[14.5px] text-muted">
          {loan.remaining_amount_paise === 0
            ? "The full amount has been allocated."
            : `${formatINR(loan.remaining_amount_paise)} remaining.`}
        </p>
      </div>

      {contributors.length === 0 ? (
        <EmptyState title="No capital allocated yet">
          When the matching engine runs, each investor&apos;s contribution appears here.
        </EmptyState>
      ) : (
        <>
          <AllocationFlow loan={loan} contributors={contributors} />
          <div className="relative overflow-x-auto">
            <table className="table min-w-[520px]">
              <thead>
                <tr>
                  <th>Investor</th>
                  <th className="text-right">Amount allocated</th>
                  <th className="text-right">Share of loan</th>
                  <th>Allocated</th>
                </tr>
              </thead>
              <tbody>
                {allocations.map((a) => (
                  <tr key={a.id}>
                    <td className="font-mono text-[13.5px]">
                      {a.investor_reference}
                      {a.is_you && <span className="ml-2.5 font-sans text-[14px] font-semibold text-lime">You</span>}
                    </td>
                    <td className="num text-right">{formatINR(a.amount_paise)}</td>
                    <td className="num text-right text-muted">{a.share_pct.toFixed(1)}%</td>
                    <td className="text-muted">{formatDateTime(a.allocated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-[13.5px] leading-relaxed text-dim">
            Investors are shown by reference code only{showsYou ? "; your own slices are marked" : ""}. Names and
            contact details are never shared between borrowers and investors.
          </p>
        </>
      )}
    </div>
  );
}
