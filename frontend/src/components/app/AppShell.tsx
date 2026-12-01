"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Logo } from "@/components/Logo";
import { useAuth } from "@/lib/auth";
import type { Role } from "@/lib/types";

const NAV: Record<Role, { href: string; label: string }[]> = {
  BORROWER: [
    { href: "/borrower/dashboard", label: "Dashboard" },
    { href: "/borrower/applications", label: "Applications" },
    { href: "/borrower/repayments", label: "Repayments" },
    { href: "/borrower/audit", label: "Audit trail" },
    { href: "/borrower/profile", label: "Profile" },
  ],
  INVESTOR: [
    { href: "/investor/dashboard", label: "Dashboard" },
    { href: "/investor/marketplace", label: "Marketplace" },
    { href: "/investor/allocations", label: "Allocations" },
    { href: "/investor/history", label: "History" },
    { href: "/investor/audit", label: "Audit trail" },
    { href: "/investor/profile", label: "Profile" },
  ],
};

function LogoutButton({ className = "" }: { className?: string }) {
  const { logout } = useAuth();
  return (
    <button type="button" onClick={() => void logout()}
      className={`inline-flex min-h-[44px] items-center gap-2.5 text-[15px] font-medium text-ivory hover:text-lime ${className}`}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"
        strokeLinejoin="round" aria-hidden="true" className="h-[18px] w-[18px]">
        <path d="M14 4h5v16h-5M10 8l-4 4 4 4M6 12h9" />
      </svg>
      Log out
    </button>
  );
}

/** Frame for every signed-in page: navigation, the account, and a visible log-out. */
export function AppShell({ role, children }: { role: Role; children: React.ReactNode }) {
  const pathname = usePathname();
  const { user } = useAuth();
  const items = NAV[role];
  const active = (href: string) => pathname === href || pathname.startsWith(href + "/");

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[250px_minmax(0,1fr)]">
      {/* Desktop: side rail */}
      <aside className="sticky top-0 hidden h-screen flex-col border-r border-line px-6 py-7 lg:flex">
        <Link href="/" aria-label="Setora home" className="flex min-h-[44px] items-center">
          <Logo className="h-[30px] w-auto" />
        </Link>
        <p className="meta mt-8 mb-2">{role === "BORROWER" ? "Borrower" : "Investor"} account</p>
        <nav aria-label="Account" className="flex flex-col">
          {items.map((item) => (
            <Link key={item.href} href={item.href} aria-current={active(item.href) ? "page" : undefined}
              className={`-mx-3 flex min-h-[44px] items-center gap-3 px-3 text-[15.5px] ${
                active(item.href) ? "font-semibold text-ivory" : "text-muted hover:text-ivory"}`}>
              <span className={`h-1.5 w-1.5 flex-none ${active(item.href) ? "bg-lime" : "bg-transparent"}`} />
              {item.label}
            </Link>
          ))}
        </nav>
        <div className="mt-auto border-t border-line pt-5">
          <p className="truncate text-[15px] font-medium">{user?.full_name ?? " "}</p>
          <p className="truncate text-[13.5px] text-dim">{user?.email ?? " "}</p>
          <LogoutButton className="mt-2" />
        </div>
      </aside>

      <div className="min-w-0">
        {/* Mobile: top bar and a scrollable row of links */}
        <header className="sticky top-0 z-20 border-b border-line bg-ink lg:hidden">
          <div className="flex min-h-[64px] items-center justify-between px-5">
            <Link href="/" aria-label="Setora home" className="flex min-h-[44px] items-center">
              <Logo className="h-[26px] w-auto" />
            </Link>
            <LogoutButton />
          </div>
          <nav aria-label="Account" className="flex gap-1 overflow-x-auto px-3 pb-1">
            {items.map((item) => (
              <Link key={item.href} href={item.href} aria-current={active(item.href) ? "page" : undefined}
                className={`flex min-h-[44px] flex-none items-center border-b-2 px-2.5 text-[15px] ${
                  active(item.href) ? "border-lime font-semibold text-ivory" : "border-transparent text-muted"}`}>
                {item.label}
              </Link>
            ))}
          </nav>
        </header>

        <p className="flex items-center gap-2.5 border-b border-line bg-charcoal px-5 py-2.5 text-[13.5px] text-muted lg:px-10">
          <span className="h-2 w-2 flex-none rounded-full bg-orange" />
          Simulated prototype. No real money moves here, and estimates are not guarantees.
        </p>
        <main className="mx-auto w-full max-w-[1160px] px-5 pb-24 pt-9 lg:px-10 lg:pt-12">{children}</main>
      </div>
    </div>
  );
}
