import { AppShell } from "@/components/app/AppShell";
import { InvestorGate } from "@/components/app/InvestorGate";

export default function InvestorLayout({ children }: { children: React.ReactNode }) {
  return (
    <AppShell role="INVESTOR">
      <InvestorGate>{children}</InvestorGate>
    </AppShell>
  );
}
