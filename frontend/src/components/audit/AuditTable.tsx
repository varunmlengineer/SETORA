import Link from "next/link";
import { Arrow, EmptyState } from "@/components/ui";
import { AuditStatusBadge } from "@/components/ui/badges";
import { AUDIT_EVENT_LABEL, formatDateTime, shortHash } from "@/lib/format";
import type { AuditEvent } from "@/lib/types";

/** List of audit records. `basePath` is /borrower/audit or /investor/audit. */
export function AuditTable({
  events,
  basePath,
  showLoan = true,
}: {
  events: AuditEvent[];
  basePath: string;
  showLoan?: boolean;
}) {
  if (events.length === 0) {
    return (
      <EmptyState title="No audit records yet">
        Records appear when a loan is created, when its funding completes, and each time a repayment is recorded.
      </EmptyState>
    );
  }
  return (
    <div className="relative overflow-x-auto">
      <table className="table min-w-[760px]">
        <thead>
          <tr>
            <th>Event</th>
            {showLoan && <th>Loan</th>}
            <th>Event time</th>
            <th>Audit status</th>
            <th className="text-right">Block</th>
            <th>Transaction</th>
            <th><span className="sr-only">Open</span></th>
          </tr>
        </thead>
        <tbody>
          {events.map((event) => (
            <tr key={event.id}>
              <td className="font-medium">{AUDIT_EVENT_LABEL[event.event_type]}</td>
              {showLoan && <td className="font-mono text-[13.5px]">{event.loan_reference}</td>}
              <td className="text-muted">{formatDateTime(event.occurred_at)}</td>
              <td><AuditStatusBadge status={event.status} /></td>
              <td className="num text-right">{event.block_number ?? "–"}</td>
              <td className="font-mono text-[13px] text-muted">{shortHash(event.tx_hash)}</td>
              <td className="text-right">
                <Link href={`${basePath}/${event.id}`}
                  className="inline-flex min-h-[44px] items-center gap-2 text-[14.5px] font-medium hover:text-lime">
                  Inspect
                  <Arrow className="h-4 w-4" />
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
