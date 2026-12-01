"use client";

import { useParams } from "next/navigation";
import { AuditRecordPage } from "@/components/audit/AuditPages";

export default function InvestorAuditRecordPage() {
  const { id } = useParams<{ id: string }>();
  return <AuditRecordPage id={id} basePath="/investor/audit" />;
}
