"use client";

import { useParams } from "next/navigation";
import { AuditRecordPage } from "@/components/audit/AuditPages";

export default function BorrowerAuditRecordPage() {
  const { id } = useParams<{ id: string }>();
  return <AuditRecordPage id={id} basePath="/borrower/audit" />;
}
