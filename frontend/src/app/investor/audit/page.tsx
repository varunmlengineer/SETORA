import { AuditListPage } from "@/components/audit/AuditPages";

export default function InvestorAuditPage() {
  return (
    <AuditListPage basePath="/investor/audit"
      intro="A hash of each key event on the loans you hold a share of is written to the local audit chain. The records themselves stay in the database." />
  );
}
