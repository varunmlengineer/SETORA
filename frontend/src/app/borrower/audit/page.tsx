import { AuditListPage } from "@/components/audit/AuditPages";

export default function BorrowerAuditPage() {
  return (
    <AuditListPage basePath="/borrower/audit"
      intro="A hash of each key event on your loans is written to the local audit chain. The records themselves stay in the database." />
  );
}
