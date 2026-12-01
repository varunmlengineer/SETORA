"use client";

import Link from "next/link";
import { ButtonLink, EmptyState, Loading, Meter, Notice, PageHeader, Stat, StatRow } from "@/components/ui";
import { GradeBadge, LoanStatusBadge } from "@/components/ui/badges";
import { formatDateTime, humanise } from "@/lib/format";
import { formatINR, formatRate } from "@/lib/money";
import type { HoldingList, InvestorProfile } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function AllocationsPage() {
  const holdings = useApi<HoldingList>("/api/investor/allocations");
  const profile = useApi<InvestorProfile>("/api/investor/profile");
  const error = holdings.error ?? profile.error;
  const items = holdings.data?.items ?? [];
  const total = holdings.data?.total_allocated_paise ?? 0;
  const fullyFunded = items.filter((h) => h.loan.status === "FULLY_FUNDED").length;
  const weightedRate = total
    ? items.reduce((sum, h) => sum + h.allocated_paise * (h.loan.indicative_rate_bps ?? 0), 0) / total
    : null;

  return (
    <>
      <PageHeader title="Allocations"
        intro="Your simulated capital in each loan, most recently allocated first. Amounts are what the matching engine committed; nothing is paid out."
        actions={<ButtonLink href="/investor/marketplace" variant="outline">Browse the marketplace</ButtonLink>} />
      {error && <Notice tone="error" title="Could not load your allocations">{error.message}</Notice>}
      {holdings.loading && !holdings.data && <Loading label="Loading allocations" />}
      {holdings.data && (items.length === 0 ? (
        <EmptyState title="No allocations yet" action={<ButtonLink href="/investor/marketplace">Browse the marketplace</ButtonLink>}>
          When the matching engine allocates your capital to a loan, the loan and your share of it appear here.
        </EmptyState>
      ) : (
        <div className="flex flex-col gap-10">
          <StatRow>
            <Stat label="Allocated in total" value={formatINR(total)} />
            <Stat label="Loans" value={items.length} hint={`${fullyFunded} fully funded`} />
            <Stat label="Available capital" value={profile.data ? formatINR(profile.data.available_capital_paise) : "–"}
              hint="Simulated, free to allocate" />
            <Stat label="Average indicative rate" value={weightedRate === null ? "–" : formatRate(Math.round(weightedRate))}
              hint="Weighted by amount. Not a promised return." />
          </StatRow>

          <div className="relative overflow-x-auto">
            <table className="table min-w-[880px]">
              <thead>
                <tr>
                  <th>Loan</th>
                  <th>Grade</th>
                  <th className="text-right">Rate</th>
                  <th>Status</th>
                  <th className="w-[180px]">Loan funding</th>
                  <th className="text-right">Your allocation</th>
                  <th className="text-right">Share of loan</th>
                  <th>Last allocated</th>
                </tr>
              </thead>
              <tbody>
                {items.map((h) => (
                  <tr key={h.loan.id}>
                    <td>
                      <Link href={`/investor/marketplace/${h.loan.id}`} className="group block min-w-0">
                        <span className="block font-mono text-[13.5px] group-hover:text-lime">{h.loan.reference}</span>
                        <span className="block text-[13.5px] text-muted">
                          {formatINR(h.loan.requested_amount_paise)}, {humanise(h.loan.purpose).toLowerCase()}, {h.loan.term_months} months
                        </span>
                      </Link>
                    </td>
                    <td><GradeBadge grade={h.loan.risk_grade} /></td>
                    <td className="num text-right text-muted">{formatRate(h.loan.indicative_rate_bps)}</td>
                    <td><LoanStatusBadge status={h.loan.status} /></td>
                    <td>
                      <Meter percent={h.loan.funding_percentage} label={`Funding progress for ${h.loan.reference}`}
                        tone={h.loan.status === "FULLY_FUNDED" ? "mint" : "lime"} />
                      <span className="num mt-1.5 block text-[12.5px] text-dim">{h.loan.funding_percentage.toFixed(1)}% funded</span>
                    </td>
                    <td className="num text-right font-medium">{formatINR(h.allocated_paise)}</td>
                    <td className="num text-right text-muted">{h.share_of_loan_pct.toFixed(1)}%</td>
                    <td className="text-muted">{formatDateTime(h.last_allocated_at)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr>
                  <td colSpan={5} className="border-b-0 pt-4 font-semibold">
                    Total across {items.length === 1 ? "1 loan" : `${items.length} loans`}
                  </td>
                  <td className="num border-b-0 pt-4 text-right font-semibold">{formatINR(total)}</td>
                  <td colSpan={2} className="border-b-0" />
                </tr>
              </tfoot>
            </table>
          </div>
          <p className="text-[14px] leading-relaxed text-dim">
            Indicative rates come from the pricing rule at the time each loan was assessed. They are not a forecast of
            what a real loan would return.
          </p>
        </div>
      ))}
    </>
  );
}
