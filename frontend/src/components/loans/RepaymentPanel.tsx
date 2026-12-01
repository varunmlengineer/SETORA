"use client";

import { useState, type FormEvent } from "react";
import { BalanceChart } from "@/components/charts";
import { Button, Meter, Notice, Stat } from "@/components/ui";
import { MoneyField } from "@/components/ui/fields";
import { api, ApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { formatINR, parseRupees, rupeesInput } from "@/lib/money";
import type { LoanDetail, Repayment } from "@/lib/types";

export function RepaymentPanel({
  loan,
  repayments,
  onRecorded,
}: {
  loan: LoanDetail;
  repayments: Repayment[]; // newest first
  onRecorded: () => void;
}) {
  const total = loan.total_repayable_paise ?? 0;
  const outstanding = loan.outstanding_paise ?? 0;
  const instalment = Math.min(Math.ceil(total / loan.term_months), outstanding);
  const [amount, setAmount] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaved(null);
    const paise = parseRupees(amount);
    if (paise === null || paise <= 0) return setError("Enter an amount in rupees greater than zero.");
    if (paise > outstanding) return setError(`That is more than the outstanding balance of ${formatINR(outstanding)}.`);
    setError(null);
    setLoading(true);
    try {
      await api(`/api/borrower/applications/${loan.id}/repayments`, { method: "POST", body: { amount_paise: paise } });
      setSaved(`Repayment of ${formatINR(paise)} recorded.`);
      setAmount("");
      onRecorded();
    } catch (caught) {
      setError((caught as ApiError).message);
    } finally {
      setLoading(false);
    }
  }

  // Balance over time, oldest first, starting from the day the loan was fully funded.
  const points = [
    { at: loan.fully_funded_at ?? loan.created_at, outstanding: total },
    ...[...repayments].reverse().map((r) => ({ at: r.recorded_at, outstanding: r.outstanding_after_paise })),
  ];

  return (
    <div className="flex flex-col gap-9">
      <div className="grid grid-cols-2 gap-x-8 gap-y-6 md:grid-cols-4">
        <Stat label="Total repayable" value={formatINR(total)} hint="Principal plus simple interest" />
        <Stat label="Interest for the term" value={formatINR(total - loan.requested_amount_paise)} />
        <Stat label="Repaid so far" value={formatINR(loan.repaid_amount_paise)} />
        <Stat label="Outstanding" value={formatINR(outstanding)} />
      </div>
      <Meter percent={total ? (100 * loan.repaid_amount_paise) / total : 0} label="Repayment progress" tone="mint" />

      {outstanding === 0 ? (
        <Notice tone="success" title="Repaid in full">Every simulated repayment for this loan has been recorded.</Notice>
      ) : (
        <form onSubmit={submit} noValidate className="flex flex-col gap-5 border border-line bg-charcoal p-6">
          <div>
            <h3 className="text-[17px] font-semibold">Record a simulated repayment</h3>
            <p className="mt-1 max-w-[60ch] text-[14.5px] leading-relaxed text-muted">
              This only records that a repayment happened. No payment is taken and no money moves.
            </p>
          </div>
          {saved && <Notice tone="success" title={saved} />}
          <div className="flex flex-wrap items-start gap-4">
            <div className="w-full max-w-[280px]">
              <MoneyField label="Amount" value={amount} onChange={(e) => setAmount(e.target.value)}
                error={error ?? undefined} placeholder={rupeesInput(instalment)} />
            </div>
            <div className="flex flex-wrap gap-3 pt-[31px]">
              <Button type="submit" loading={loading}>Record repayment</Button>
              <Button type="button" variant="outline" onClick={() => setAmount(rupeesInput(instalment))}>
                Use one instalment ({formatINR(instalment)})
              </Button>
            </div>
          </div>
        </form>
      )}

      {repayments.length > 0 && (
        <div className="grid gap-x-12 gap-y-9 lg:grid-cols-2">
          <div>
            <h3 className="mb-4 text-[17px] font-semibold">Outstanding balance over time</h3>
            <BalanceChart points={points} />
          </div>
          <div>
            <h3 className="mb-2 text-[17px] font-semibold">Repayment history</h3>
            <table className="table">
              <thead>
                <tr>
                  <th>Recorded</th>
                  <th className="text-right">Amount</th>
                  <th className="text-right">Outstanding after</th>
                </tr>
              </thead>
              <tbody>
                {repayments.map((r) => (
                  <tr key={r.id}>
                    <td className="text-muted">{formatDateTime(r.recorded_at)}</td>
                    <td className="num text-right">{formatINR(r.amount_paise)}</td>
                    <td className="num text-right text-muted">{formatINR(r.outstanding_after_paise)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
