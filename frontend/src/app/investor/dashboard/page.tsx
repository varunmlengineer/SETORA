"use client";

import Link from "next/link";
import { GradeChart } from "@/components/charts";
import { CapitalBar } from "@/components/investor/CapitalBar";
import { ButtonLink, EmptyState, Facts, Loading, Notice, PageHeader, Section, Stat, StatRow } from "@/components/ui";
import { GradeBadge } from "@/components/ui/badges";
import { useAuth } from "@/lib/auth";
import { formatDateTime } from "@/lib/format";
import { formatINR, formatRate } from "@/lib/money";
import type { AllocationEvent, Grade, Holding, InvestorProfile, Page } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const GRADES: Grade[] = ["A", "B", "C", "D", "E", "F"];

export default function InvestorDashboard() {
  const { user } = useAuth();
  const profile = useApi<InvestorProfile>("/api/investor/profile");
  const holdings = useApi<Page<Holding>>("/api/investor/allocations");
  const history = useApi<Page<AllocationEvent>>("/api/investor/history");
  const error = profile.error ?? holdings.error ?? history.error;
  const held = holdings.data?.items ?? [];

  // Average indicative rate across holdings, weighted by the amount in each loan.
  const allocated = held.reduce((total, h) => total + h.allocated_paise, 0);
  const weightedRate = allocated
    ? held.reduce((total, h) => total + h.allocated_paise * (h.loan.indicative_rate_bps ?? 0), 0) / allocated
    : null;
  const byGrade = GRADES.map((grade) => ({
    grade,
    amount: held.filter((h) => h.loan.risk_grade === grade).reduce((total, h) => total + h.allocated_paise, 0),
  }));

  return (
    <>
      <PageHeader
        title={user ? `Hello, ${user.full_name.split(" ")[0]}.` : "Hello."}
        intro="Your simulated capital, where it is allocated, and the limits the matching engine applies for you."
        actions={<ButtonLink href="/investor/marketplace">Browse the marketplace</ButtonLink>}
      />
      {error && <Notice tone="error" title="Could not load your dashboard">{error.message}</Notice>}
      {!profile.data && profile.loading && <Loading />}
      {profile.data && (
        <div className="flex flex-col gap-12">
          <StatRow>
            <Stat label="Available capital" value={formatINR(profile.data.available_capital_paise)} hint="Simulated, free to allocate" />
            <Stat label="Allocated capital" value={formatINR(profile.data.allocated_capital_paise)} />
            <Stat label="Loans funded" value={held.length} />
            <Stat label="Average indicative rate" value={weightedRate === null ? "–" : formatRate(Math.round(weightedRate))}
              hint="Weighted by amount. Not a promised return." />
          </StatRow>

          <Section title="Capital" aside={`${formatINR(profile.data.total_capital_paise)} in total`}>
            <CapitalBar available={profile.data.available_capital_paise} allocated={profile.data.allocated_capital_paise} />
          </Section>

          <div className="grid gap-x-14 gap-y-12 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
            <Section title="Allocated capital by risk grade">
              {held.length === 0 ? (
                <EmptyState title="No allocations yet" action={<ButtonLink href="/investor/marketplace" variant="outline">Browse the marketplace</ButtonLink>}>
                  When the matching engine allocates your capital to a loan, the split by risk grade appears here.
                </EmptyState>
              ) : (
                <>
                  <GradeChart data={byGrade} />
                  <table className="table mt-5">
                    <thead>
                      <tr><th>Grade</th><th className="text-right">Loans</th><th className="text-right">Allocated</th></tr>
                    </thead>
                    <tbody>
                      {byGrade.filter((row) => row.amount > 0).map((row) => (
                        <tr key={row.grade}>
                          <td><GradeBadge grade={row.grade} /></td>
                          <td className="num text-right text-muted">{held.filter((h) => h.loan.risk_grade === row.grade).length}</td>
                          <td className="num text-right">{formatINR(row.amount)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              )}
            </Section>

            <Section title="Your limits" aside={<Link href="/investor/profile" className="hover:text-lime">Change</Link>}>
              <Facts rows={[
                ["Riskiest grade accepted", <GradeBadge key="g" grade={profile.data.max_risk_grade} />],
                ["Most in any one loan", formatINR(profile.data.max_allocation_per_loan_paise)],
                ["Automatic allocation", profile.data.auto_allocate ? "On" : "Off"],
                ["Investor reference", <span key="r" className="font-mono text-[13.5px]">{profile.data.reference}</span>],
              ]} />
              <p className="mt-4 text-[14px] leading-relaxed text-muted">
                {profile.data.auto_allocate
                  ? "With automatic allocation on, the engine includes you in every loan within these limits."
                  : "With automatic allocation off, you only take part in loans you ask to join."}
              </p>
            </Section>
          </div>

          <Section title="Recent allocations" aside={(history.data?.total ?? 0) > 0 && <Link href="/investor/history" className="hover:text-lime">Full history</Link>}>
            {!history.data ? <Loading label="Loading allocations" /> : history.data.items.length === 0 ? (
              <p className="text-[15.5px] text-muted">Nothing has been allocated from your capital yet.</p>
            ) : (
              <div className="relative overflow-x-auto">
                <table className="table min-w-[560px]">
                  <thead>
                    <tr><th>Allocated</th><th>Loan</th><th>Grade</th><th className="text-right">Rate</th><th className="text-right">Amount</th></tr>
                  </thead>
                  <tbody>
                    {history.data.items.slice(0, 5).map((event) => (
                      <tr key={event.allocation_id}>
                        <td className="text-muted">{formatDateTime(event.allocated_at)}</td>
                        <td>
                          <Link href={`/investor/marketplace/${event.loan_id}`} className="font-mono text-[13.5px] hover:text-lime">
                            {event.loan_reference}
                          </Link>
                        </td>
                        <td><GradeBadge grade={event.risk_grade} /></td>
                        <td className="num text-right text-muted">{formatRate(event.indicative_rate_bps)}</td>
                        <td className="num text-right">{formatINR(event.amount_paise)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Section>
        </div>
      )}
    </>
  );
}
