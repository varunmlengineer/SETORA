"use client";

import { usePathname } from "next/navigation";
import { ButtonLink, EmptyState, Loading } from "@/components/ui";
import { useAuth } from "@/lib/auth";

/** Investor pages need capital and preferences first; until then every page points to the profile. */
export function InvestorGate({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const pathname = usePathname();
  if (pathname === "/investor/profile") return <>{children}</>;
  if (loading || !user) return <Loading />;
  if (!user.profile_completed) {
    return (
      <EmptyState title="Set up your investor profile first"
        action={<ButtonLink href="/investor/profile">Set up profile</ButtonLink>}>
        Tell Setora how much simulated capital you have and how much risk you accept. The marketplace and the
        matching engine use those limits.
      </EmptyState>
    );
  }
  return <>{children}</>;
}
