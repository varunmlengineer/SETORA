"use client";

import Link from "next/link";
import { ButtonLink, EmptyState, Loading, Notice, PageHeader } from "@/components/ui";
import { GradeBadge, LoanStatusBadge } from "@/components/ui/badges";
import { formatDateTime } from "@/lib/format";
import { formatINR, formatRate } from "@/lib/money";
import type { AllocationEvent, Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function HistoryPage() {
  const { data, error, loading } = useApi<Page<AllocationEvent>>("/api/investor/history");
  const total = (data?.items ?? []).reduce((sum, event) => sum + event.amount_paise, 0);

  return (
    <>
      <PageHeader title="History"
        intro="Every allocation the matching engine has made from your capital, newest first. A loan can appear more than once if it was matched in several runs." />
      {error && <Notice tone="error" title="Could not load your history">{error.message}</Notice>}
      {loading && !data && <Loading label="Loading history" />}
      {data && (data.items.length === 0 ? (
        <EmptyState title="Nothing allocated yet" action={<ButtonLink href="/investor/marketplace" variant="outline">Browse the marketplace</ButtonLink>}>
          Each time the matching engine allocates some of your capital, the allocation is listed here.
        </EmptyState>
      ) : (
        <div className="flex flex-col gap-5">
          <p className="text-[15px] text-muted">
            {data.total === 1 ? "1 allocation" : `${data.total} allocations`},{" "}
            <span className="num text-ivory">{formatINR(total)}</span> in total.
          </p>
          <div className="relative overflow-x-auto">
            <table className="table min-w-[720px]">
              <thead>
                <tr>
                  <th>Allocated</th>
                  <th>Loan</th>
                  <th>Grade</th>
                  <th className="text-right">Rate</th>
                  <th>Loan status now</th>
                  <th className="text-right">Amount</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((event) => (
                  <tr key={event.allocation_id}>
                    <td className="text-muted">{formatDateTime(event.allocated_at)}</td>
                    <td>
                      <Link href={`/investor/marketplace/${event.loan_id}`} className="font-mono text-[13.5px] hover:text-lime">
                        {event.loan_reference}
                      </Link>
                    </td>
                    <td><GradeBadge grade={event.risk_grade} /></td>
                    <td className="num text-right text-muted">{formatRate(event.indicative_rate_bps)}</td>
                    <td><LoanStatusBadge status={event.loan_status} /></td>
                    <td className="num text-right">{formatINR(event.amount_paise)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
    </>
  );
}
