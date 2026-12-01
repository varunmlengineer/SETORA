"use client";

import Link from "next/link";
import { Arrow, ButtonLink, EmptyState, Loading, Meter, Notice, PageHeader, Section, Stat, StatRow } from "@/components/ui";
import { formatDateTime, humanise } from "@/lib/format";
import { formatINR } from "@/lib/money";
import type { LoanSummary, Page, Repayment } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function RepaymentsPage() {
  const loans = useApi<Page<LoanSummary>>("/api/borrower/applications");
  const history = useApi<Page<Repayment>>("/api/borrower/repayments");
  const funded = (loans.data?.items ?? []).filter((loan) => loan.status === "FULLY_FUNDED");
  const sum = (pick: (loan: LoanSummary) => number) => funded.reduce((total, loan) => total + pick(loan), 0);
  const error = loans.error ?? history.error;

  return (
    <>
      <PageHeader title="Repayments"
        intro="Simulated repayments on your fully funded loans. Recording one changes the balance shown here and nothing else: no money moves." />
      {error && <Notice tone="error" title="Could not load repayments">{error.message}</Notice>}
      {loans.loading && !loans.data && <Loading />}
      {loans.data && (funded.length === 0 ? (
        <EmptyState title="Nothing to repay yet" action={<ButtonLink href="/borrower/applications" variant="outline">View applications</ButtonLink>}>
          Repayments can be recorded once a loan is fully funded.
        </EmptyState>
      ) : (
        <div className="flex flex-col gap-12">
          <StatRow>
            <Stat label="Loans in repayment" value={funded.filter((l) => (l.outstanding_paise ?? 0) > 0).length}
              hint={`${funded.length} fully funded`} />
            <Stat label="Total repayable" value={formatINR(sum((l) => l.total_repayable_paise ?? 0))} />
            <Stat label="Repaid so far" value={formatINR(sum((l) => l.repaid_amount_paise))} />
            <Stat label="Outstanding" value={formatINR(sum((l) => l.outstanding_paise ?? 0))} />
          </StatRow>

          <Section title="By loan">
            <ul className="m-0 flex list-none flex-col border-b border-line p-0">
              {funded.map((loan) => {
                const total = loan.total_repayable_paise ?? 0;
                const outstanding = loan.outstanding_paise ?? 0;
                return (
                  <li key={loan.id} className="border-t border-line">
                    <Link href={`/borrower/applications/${loan.id}`}
                      className="group grid items-center gap-x-8 gap-y-3 py-5 md:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)_auto]">
                      <div className="min-w-0">
                        <p className="truncate text-[17px] font-semibold group-hover:text-lime">
                          {formatINR(loan.requested_amount_paise)} for {humanise(loan.purpose).toLowerCase()}
                        </p>
                        <p className="meta mt-0.5">{loan.reference}</p>
                      </div>
                      <div>
                        <Meter percent={total ? (100 * loan.repaid_amount_paise) / total : 0}
                          label={`Repayment progress for ${loan.reference}`} tone="mint" />
                        <p className="num mt-2 text-[13.5px] text-muted">
                          {outstanding === 0
                            ? `Repaid in full, ${formatINR(total)}`
                            : `${formatINR(loan.repaid_amount_paise)} repaid, ${formatINR(outstanding)} outstanding`}
                        </p>
                      </div>
                      <span className="inline-flex items-center gap-2 text-[14.5px] font-medium group-hover:text-lime">
                        {outstanding === 0 ? "View loan" : "Record a repayment"}
                        <Arrow className="h-4 w-4" />
                      </span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </Section>

          <Section title="History" aside={history.data ? `${history.data.total} recorded` : undefined}>
            {!history.data ? <Loading label="Loading history" /> : history.data.items.length === 0 ? (
              <p className="text-[15.5px] text-muted">No repayments have been recorded yet.</p>
            ) : (
              <div className="relative overflow-x-auto">
                <table className="table min-w-[560px]">
                  <thead>
                    <tr>
                      <th>Recorded</th>
                      <th>Loan</th>
                      <th className="text-right">Amount</th>
                      <th className="text-right">Outstanding after</th>
                    </tr>
                  </thead>
                  <tbody>
                    {history.data.items.map((r) => (
                      <tr key={r.id}>
                        <td className="text-muted">{formatDateTime(r.recorded_at)}</td>
                        <td>
                          <Link href={`/borrower/applications/${r.loan_id}`} className="font-mono text-[13.5px] hover:text-lime">
                            {r.loan_reference}
                          </Link>
                        </td>
                        <td className="num text-right">{formatINR(r.amount_paise)}</td>
                        <td className="num text-right text-muted">{formatINR(r.outstanding_after_paise)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Section>
        </div>
      ))}
    </>
  );
}
