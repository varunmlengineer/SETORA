"use client";

import Link from "next/link";
import { useState } from "react";
import { MatchingBatchNotice } from "@/components/loans/MatchingNotice";
import { Arrow, Button, EmptyState, Loading, Meter, Notice, PageHeader, Section } from "@/components/ui";
import { GradeBadge, LoanStatusBadge } from "@/components/ui/badges";
import { api, ApiError } from "@/lib/api";
import { humanise } from "@/lib/format";
import { formatINR, formatPct, formatRate } from "@/lib/money";
import type { InvestorPosition, InvestorProfile, MarketplaceLoan, MatchingResult, Page, Policy } from "@/lib/types";
import { useApi } from "@/lib/useApi";

type Filter = "all" | "limits";

/** Inside this investor's own limits: the grade is accepted and the per-loan cap has room left. */
const withinLimits = (loan: MarketplaceLoan) => loan.my.within_grade_limit && loan.my.cap_remaining_paise > 0;

const detailHref = (loanId: string) => `/investor/marketplace/${loanId}`;

/** The investor's own standing on one loan, in words. */
function Position({ my }: { my: InvestorPosition }) {
  return (
    <div className="flex flex-col gap-1 text-[14px] leading-snug">
      {my.allocated_paise > 0 && (
        <span className="num font-semibold text-lime">You hold {formatINR(my.allocated_paise)}</span>
      )}
      {my.eligible ? (
        <span className="text-ivory">
          {my.interested ? "Joined: you go first when matched" : "Eligible for automatic allocation"}
        </span>
      ) : (
        <span className="text-muted">{my.ineligible_reason}</span>
      )}
    </div>
  );
}

function MarketplaceRows({ loans }: { loans: MarketplaceLoan[] }) {
  return (
    <ul className="m-0 flex list-none flex-col border-b border-line p-0">
      {loans.map((loan) => (
        <li key={loan.id} className="border-t border-line">
          <Link href={detailHref(loan.id)}
            className="group grid items-center gap-x-6 gap-y-4 py-5 md:grid-cols-[minmax(0,1.35fr)_minmax(0,0.85fr)_minmax(0,1.1fr)_minmax(0,1.1fr)_auto]">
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
              <span className="num text-[15px]">
                {formatRate(loan.indicative_rate_bps)} <span className="font-sans text-[14px] text-muted">indicative</span>
              </span>
              <span className="text-[14px] text-muted">{formatPct(loan.probability_of_default)} estimated default</span>
            </div>
            <div className="flex flex-col gap-2">
              <LoanStatusBadge status={loan.status} />
              <Meter percent={loan.funding_percentage} label={`Funding progress for ${loan.reference}`} />
              <p className="text-[13.5px] leading-snug text-muted">
                <span className="num">{formatINR(loan.funded_amount_paise)} of {formatINR(loan.requested_amount_paise)}</span>
                <span className="block text-dim">
                  {loan.investors_count === 1 ? "1 investor" : `${loan.investors_count} investors`}
                </span>
              </p>
            </div>
            <Position my={loan.my} />
            <Arrow className="hidden h-5 w-5 text-dim group-hover:text-lime md:block" />
          </Link>
        </li>
      ))}
    </ul>
  );
}

export default function MarketplacePage() {
  const market = useApi<Page<MarketplaceLoan>>("/api/investor/marketplace");
  const profile = useApi<InvestorProfile>("/api/investor/profile");
  const { data: policy } = useApi<Policy>("/api/meta/policy");
  const [filter, setFilter] = useState<Filter>("all");
  const [running, setRunning] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const [results, setResults] = useState<MatchingResult[] | null>(null);

  async function runAll() {
    setRunning(true);
    setFailure(null);
    setResults(null);
    try {
      const batch = await api<Page<MatchingResult>>("/api/matching/run", { method: "POST" });
      setResults(batch.items);
      await Promise.all([market.reload(), profile.reload()]);
    } catch (caught) {
      setFailure((caught as ApiError).message);
    } finally {
      setRunning(false);
    }
  }

  const loans = market.data?.items ?? [];
  const inLimits = loans.filter(withinLimits);
  const shown = filter === "all" ? loans : inLimits;
  const me = profile.data;

  return (
    <>
      <PageHeader
        title="Marketplace"
        intro="Loans open for matching, oldest listing first. Borrowers are never named: you see the request, its risk estimate and an anonymous financial snapshot."
        actions={loans.length > 0 && (
          <Button onClick={() => void runAll()} loading={running}>Run matching for all open loans</Button>
        )}
      />
      {market.error && <Notice tone="error" title="Could not load the marketplace">{market.error.message}</Notice>}
      {market.loading && !market.data && <Loading label="Loading open loans" />}

      {market.data && (
        <div className="flex flex-col gap-8">
          {failure && <Notice tone="error" title="The matching engine did not run">{failure}</Notice>}
          {results && <MatchingBatchNotice results={results} hrefFor={detailHref} />}

          {me && (
            <p className="flex flex-wrap items-baseline gap-x-6 gap-y-1 text-[14.5px] text-muted">
              <span>
                Your limits: grade {me.max_risk_grade} or safer, at most {formatINR(me.max_allocation_per_loan_paise)} per loan,
                automatic allocation {me.auto_allocate ? "on" : "off"}.
              </span>
              <span className="num text-ivory">{formatINR(me.available_capital_paise)} available</span>
              <Link href="/investor/profile" className="inline-flex min-h-[44px] items-center hover:text-lime">Change limits</Link>
            </p>
          )}

          {loans.length === 0 ? (
            <EmptyState title="No loans are open for matching">
              Loans appear here once a borrower accepts their indicative terms and lists the loan. Fully funded loans
              leave the marketplace; the ones you funded stay under Allocations.
            </EmptyState>
          ) : (
            <>
              <div role="group" aria-label="Which loans to show" className="flex flex-wrap gap-2">
                {([["all", "All open loans", loans.length], ["limits", "Within my limits", inLimits.length]] as const).map(
                  ([value, label, count]) => {
                    const active = filter === value;
                    return (
                      <button key={value} type="button" aria-pressed={active} onClick={() => setFilter(value)}
                        className={`flex min-h-[44px] items-center gap-2.5 border px-4 text-[15px] font-medium ${
                          active ? "border-lime bg-lime text-ink" : "border-line-strong text-ivory hover:border-ivory"}`}>
                        {label}
                        <span className={`num text-[13px] ${active ? "text-ink/70" : "text-dim"}`}>{count}</span>
                      </button>
                    );
                  }
                )}
              </div>
              {shown.length === 0 ? (
                <EmptyState title="No open loans fit your limits"
                  action={<Link href="/investor/profile" className="inline-flex min-h-[44px] items-center gap-2 text-[15px] font-medium hover:text-lime">
                    Review your limits <Arrow className="h-4 w-4" />
                  </Link>}>
                  Every open loan is either riskier than the grade you accept or already holds as much of your capital as
                  your per-loan cap allows.
                </EmptyState>
              ) : (
                <MarketplaceRows loans={shown} />
              )}
            </>
          )}

          {policy && (
            <Section title="How the matching engine decides" className="mt-6">
              <ol className="m-0 flex max-w-[78ch] list-decimal flex-col gap-2.5 pl-5 text-[15px] leading-relaxed text-muted marker:text-dim">
                {policy.matching_rule.map((rule) => <li key={rule}>{rule}</li>)}
              </ol>
            </Section>
          )}
        </div>
      )}
    </>
  );
}
