import Link from "next/link";
import { Notice } from "@/components/ui";
import { LoanStatusBadge } from "@/components/ui/badges";
import { formatINR } from "@/lib/money";
import type { MatchingResult } from "@/lib/types";

const investors = (count: number) => (count === 1 ? "1 investor" : `${count} investors`);

/** What one run of the matching engine did to one loan. */
export function MatchingResultNotice({ result }: { result: MatchingResult }) {
  const allocated = result.allocated_in_this_run_paise > 0;
  return (
    <Notice tone={allocated ? "success" : "info"}
      title={allocated
        ? `${formatINR(result.allocated_in_this_run_paise)} allocated in this run`
        : "No capital was allocated in this run"}>
      {result.message ??
        `${investors(result.allocations.length)} contributed. ${formatINR(result.remaining_amount_paise)} remaining.`}
    </Notice>
  );
}

/** What one run over every open loan did, with a row per loan that received capital. */
export function MatchingBatchNotice({ results, hrefFor }: { results: MatchingResult[]; hrefFor: (loanId: string) => string }) {
  const funded = results.filter((r) => r.allocated_in_this_run_paise > 0);
  const total = funded.reduce((sum, r) => sum + r.allocated_in_this_run_paise, 0);
  const completed = funded.filter((r) => r.status === "FULLY_FUNDED").length;

  if (results.length === 0) {
    return <Notice tone="info" title="There were no open loans to match" />;
  }
  if (funded.length === 0) {
    return (
      <Notice tone="info" title="No capital was allocated in this run">
        The engine checked {results.length === 1 ? "the 1 open loan" : `all ${results.length} open loans`}. None had
        an eligible investor with capital left under their limits.
      </Notice>
    );
  }
  return (
    <div className="flex flex-col gap-4">
      <Notice tone="success" title={`${formatINR(total)} allocated across ${funded.length === 1 ? "1 loan" : `${funded.length} loans`}`}>
        The engine checked {results.length === 1 ? "1 open loan" : `${results.length} open loans`}, oldest listing first.
        {completed > 0 && ` ${completed === 1 ? "1 loan is" : `${completed} loans are`} now fully funded.`}
      </Notice>
      <div className="relative overflow-x-auto">
        <table className="table min-w-[560px]">
          <thead>
            <tr>
              <th>Loan</th>
              <th className="text-right">Allocated in this run</th>
              <th className="text-right">Investors</th>
              <th className="text-right">Funded now</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {funded.map((r) => (
              <tr key={r.loan_id}>
                <td>
                  <Link href={hrefFor(r.loan_id)} className="font-mono text-[13.5px] hover:text-lime">{r.loan_reference}</Link>
                </td>
                <td className="num text-right">{formatINR(r.allocated_in_this_run_paise)}</td>
                <td className="num text-right text-muted">{r.allocations.length}</td>
                <td className="num text-right text-muted">{r.funding_percentage.toFixed(1)}%</td>
                <td><LoanStatusBadge status={r.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
