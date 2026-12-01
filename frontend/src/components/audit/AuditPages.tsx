"use client";

import { useState } from "react";
import { AuditTable } from "@/components/audit/AuditTable";
import { Button, Facts, Loading, Notice, PageHeader, Section } from "@/components/ui";
import { AuditStatusBadge } from "@/components/ui/badges";
import { api, ApiError } from "@/lib/api";
import { AUDIT_EVENT_LABEL, formatDateTime } from "@/lib/format";
import type { AuditEvent, Page, Verification } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const INTEGRITY_NOTE =
  "A successful check shows that a record is the same as when its hash was anchored. " +
  "It does not prove that the original business claim or payment was truthful.";

const Hash = ({ value }: { value: string | null | undefined }) =>
  value ? <span className="break-all font-mono text-[13px]">{value}</span> : <span className="text-dim">Not available yet</span>;

/** The audit list page, shared by borrowers and investors. */
export function AuditListPage({ basePath, intro }: { basePath: string; intro: string }) {
  const { data, error, loading } = useApi<Page<AuditEvent>>("/api/audit/events");
  return (
    <>
      <PageHeader title="Audit trail" intro={intro} />
      {error && <Notice tone="error" title="Could not load audit records">{error.message}</Notice>}
      {loading && !data && <Loading label="Loading audit records" />}
      {data && (
        <div className="flex flex-col gap-8">
          <AuditTable events={data.items} basePath={basePath} />
          <Notice tone="info" title="What this trail does and does not show">{INTEGRITY_NOTE}</Notice>
        </div>
      )}
    </>
  );
}

const RESULT: Record<Verification["result"], { tone: "success" | "error" | "warning"; title: string }> = {
  VERIFIED: { tone: "success", title: "Verified: the record matches the on-chain hash" },
  MISMATCH: { tone: "error", title: "Mismatch: the record does not match the on-chain hash" },
  NOT_CONFIRMED: { tone: "warning", title: "Not confirmed yet: nothing to verify against" },
  CHAIN_UNAVAILABLE: { tone: "warning", title: "The audit chain could not be reached" },
};

/** One audit record, with its hashes, its status history and the verification action. */
export function AuditRecordPage({ id, basePath }: { id: string; basePath: string }) {
  const { data: event, error, loading, reload } = useApi<AuditEvent>(`/api/audit/events/${id}`);
  const [verification, setVerification] = useState<Verification | null>(null);
  const [verifyError, setVerifyError] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);

  async function verify() {
    setVerifying(true);
    setVerifyError(null);
    try {
      setVerification(await api<Verification>(`/api/audit/events/${id}/verify`, { method: "POST" }));
      void reload();
    } catch (caught) {
      setVerifyError((caught as ApiError).message);
    } finally {
      setVerifying(false);
    }
  }

  if (error) {
    return (
      <>
        <PageHeader title="Audit record" back={{ href: basePath, label: "Audit trail" }} />
        <Notice tone="error" title="This audit record is not available">{error.message}</Notice>
      </>
    );
  }
  if (loading && !event) return <Loading label="Loading audit record" />;
  if (!event) return null;

  return (
    <>
      <PageHeader
        title={AUDIT_EVENT_LABEL[event.event_type]}
        intro={<>Audit record for loan <span className="font-mono text-[15px] text-ivory">{event.loan_reference}</span>.</>}
        back={{ href: basePath, label: "Audit trail" }}
        actions={<AuditStatusBadge status={event.status} />}
      />
      <div className="flex flex-col gap-12">
        <Section title="Verification">
          <div className="flex flex-col gap-5">
            <p className="max-w-[68ch] text-[15.5px] leading-relaxed text-muted">
              Verifying rebuilds this record from the database as it is now, hashes it, and compares the result
              with the hash stored in the audit contract.
            </p>
            <Button onClick={() => void verify()} loading={verifying} className="self-start">
              {verification ? "Verify again" : "Verify this record"}
            </Button>
            {verifyError && <Notice tone="error" title="Verification could not run">{verifyError}</Notice>}
            {verification && (
              <div className="flex flex-col gap-4">
                <Notice tone={RESULT[verification.result].tone} title={RESULT[verification.result].title}>
                  {verification.message}
                </Notice>
                <Facts rows={[
                  ["Hash of the record as it is now", <Hash key="a" value={verification.recomputed_record_hash} />],
                  ["Hash stored with the audit record", <Hash key="b" value={verification.stored_record_hash} />],
                  ["Hash read from the audit contract", <Hash key="c" value={verification.onchain_record_hash} />],
                  ["Checked", formatDateTime(verification.checked_at)],
                ]} />
              </div>
            )}
            <p className="max-w-[68ch] text-[14.5px] leading-relaxed text-dim">{INTEGRITY_NOTE}</p>
          </div>
        </Section>

        <Section title="Record">
          <Facts rows={[
            ["Event type", event.event_type],
            ["Loan reference", <span key="l" className="font-mono text-[13.5px]">{event.loan_reference}</span>],
            ["Event time", formatDateTime(event.occurred_at)],
            ["Audit status", <AuditStatusBadge key="s" status={event.status} />],
            ["Record hash", <Hash key="r" value={event.record_hash} />],
            ["Transaction hash", <Hash key="t" value={event.tx_hash} />],
            ["Block number", event.block_number ?? <span className="text-dim">Not available yet</span>],
            ["Contract address", <Hash key="c" value={event.contract_address} />],
            ["On-chain event id", <Hash key="e" value={event.event_id} />],
            ["On-chain loan reference", <Hash key="o" value={event.loan_ref} />],
            ["Submitted to chain", event.submitted_at ? formatDateTime(event.submitted_at) : <span className="text-dim">Not yet</span>],
            ["Confirmed", event.confirmed_at ? formatDateTime(event.confirmed_at) : <span className="text-dim">Not yet</span>],
          ]} />
          {event.status === "PENDING" && (
            <Notice tone="info" title="Waiting to be anchored" className="mt-6">
              This record is saved in the database and queued for the audit chain. It is not confirmed until a
              transaction receipt has been read back.
              {event.last_error && <span className="mt-1 block font-mono text-[12.5px]">{event.last_error}</span>}
            </Notice>
          )}
          {event.status === "FAILED" && (
            <Notice tone="error" title="Anchoring failed" className="mt-6">
              The audit contract rejected this record {event.attempts} times, so it was not anchored.
              {event.last_error && <span className="mt-1 block font-mono text-[12.5px]">{event.last_error}</span>}
            </Notice>
          )}
        </Section>

        {event.payload && (
          <Section title="What was hashed" aside="No names, emails or documents">
            <pre className="overflow-x-auto border border-line bg-charcoal p-5 font-mono text-[13px] leading-relaxed text-muted">
              {JSON.stringify(event.payload, null, 2)}
            </pre>
          </Section>
        )}
      </div>
    </>
  );
}
