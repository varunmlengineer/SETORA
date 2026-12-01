import { AppShell } from "@/components/app/AppShell";

export default function BorrowerLayout({ children }: { children: React.ReactNode }) {
  return <AppShell role="BORROWER">{children}</AppShell>;
}
