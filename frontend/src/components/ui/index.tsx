import Link from "next/link";
import type { ButtonHTMLAttributes, ReactNode } from "react";

// --------------------------------------------------------------------------- buttons
type Variant = "primary" | "ivory" | "outline" | "danger";

const BUTTON_BASE =
  "inline-flex min-h-[48px] items-center justify-center gap-2.5 rounded-cut px-5 text-[15.5px] font-semibold " +
  "transition-colors disabled:cursor-not-allowed disabled:opacity-50 whitespace-nowrap";

const BUTTON_VARIANT: Record<Variant, string> = {
  primary: "bg-lime text-ink hover:bg-ivory",
  ivory: "bg-ivory text-ink hover:bg-lime",
  outline: "border border-line-strong text-ivory hover:border-ivory",
  danger: "border border-red/60 text-red hover:bg-red/10",
};

export function Arrow({ className = "h-[18px] w-[18px]" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true" className={className}>
      <path d="M5 12h14M13 6l6 6-6 6" />
    </svg>
  );
}

export function Spinner({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true" className={`${className} animate-spin`}>
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.25" strokeWidth="2.5" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
    </svg>
  );
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  loading?: boolean;
}

export function Button({ variant = "primary", loading, children, className = "", disabled, ...rest }: ButtonProps) {
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={`${BUTTON_BASE} ${BUTTON_VARIANT[variant]} ${className}`}
    >
      {loading && <Spinner />}
      {children}
    </button>
  );
}

export function ButtonLink({
  href,
  variant = "primary",
  children,
  className = "",
}: {
  href: string;
  variant?: Variant;
  children: ReactNode;
  className?: string;
}) {
  return (
    <Link href={href} className={`${BUTTON_BASE} ${BUTTON_VARIANT[variant]} ${className}`}>
      {children}
    </Link>
  );
}

// --------------------------------------------------------------------------- notices
type Tone = "error" | "warning" | "success" | "info";

const TONE: Record<Tone, { box: string; icon: string; path: string }> = {
  error: { box: "border-red/50", icon: "text-red", path: "M12 8v5m0 3.5v.5M12 3l9.5 17h-19L12 3z" },
  warning: { box: "border-orange/50", icon: "text-orange", path: "M12 8v5m0 3.5v.5M12 3l9.5 17h-19L12 3z" },
  success: { box: "border-mint/50", icon: "text-mint", path: "M5 12.5l4.5 4.5L19 7.5" },
  info: { box: "border-line-strong", icon: "text-ivory", path: "M12 11v6m0-9.5V8M12 21a9 9 0 100-18 9 9 0 000 18z" },
};

/** A message with an icon and a label: never colour alone. */
export function Notice({
  tone = "info",
  title,
  children,
  className = "",
}: {
  tone?: Tone;
  title?: string;
  children?: ReactNode;
  className?: string;
}) {
  const style = TONE[tone];
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={`flex gap-3 border bg-charcoal px-4 py-3.5 text-[15px] leading-relaxed ${style.box} ${className}`}
    >
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round"
        strokeLinejoin="round" aria-hidden="true" className={`mt-0.5 h-5 w-5 flex-none ${style.icon}`}>
        <path d={style.path} />
      </svg>
      <div className="min-w-0">
        {title && <p className="font-semibold text-ivory">{title}</p>}
        {children && <div className="text-muted">{children}</div>}
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------- layout pieces
export function PageHeader({
  title,
  intro,
  actions,
  back,
}: {
  title: ReactNode;
  intro?: ReactNode;
  actions?: ReactNode;
  back?: { href: string; label: string };
}) {
  return (
    <header className="mb-10 flex flex-wrap items-end justify-between gap-x-8 gap-y-5">
      <div className="min-w-0">
        {back && (
          <Link href={back.href} className="mb-4 inline-flex min-h-[44px] items-center gap-2 text-[14.5px] text-muted hover:text-lime">
            <Arrow className="h-4 w-4 rotate-180" />
            {back.label}
          </Link>
        )}
        <h1 className="display text-[clamp(30px,3.4vw,44px)]">{title}</h1>
        {intro && <p className="mt-3 max-w-[60ch] text-[16.5px] leading-relaxed text-muted">{intro}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-3">{actions}</div>}
    </header>
  );
}

/** A titled block separated from its neighbours by a hairline, not a floating card. */
export function Section({
  title,
  aside,
  children,
  className = "",
}: {
  title: string;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`border-t border-line-strong pt-7 ${className}`}>
      <div className="mb-6 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
        <h2 className="display text-[22px]">{title}</h2>
        {aside && <div className="text-[14.5px] text-muted">{aside}</div>}
      </div>
      {children}
    </section>
  );
}

/** Headline figure with a plain label. */
export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: ReactNode }) {
  return (
    <div className="min-w-0">
      <p className="text-[14px] text-dim">{label}</p>
      <p className="mt-1.5 text-[clamp(22px,2.2vw,28px)] font-semibold leading-tight tracking-[-0.01em]">{value}</p>
      {hint && <p className="mt-1 text-[13.5px] text-muted">{hint}</p>}
    </div>
  );
}

/** A row of stats divided by hairlines. */
export function StatRow({ children }: { children: ReactNode }) {
  return (
    <div className="grid grid-cols-2 gap-x-8 gap-y-7 border-y border-line py-7 md:grid-cols-4">{children}</div>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-start gap-4 border border-dashed border-line-strong px-6 py-9">
      <svg viewBox="0 0 64 64" fill="none" aria-hidden="true" className="h-12 w-12">
        <circle cx="32" cy="32" r="27" stroke="#3B4A40" strokeDasharray="2 5" />
        <circle cx="32" cy="32" r="17" stroke="#D7FF78" strokeWidth="1.25" />
        <circle cx="32" cy="32" r="3.5" fill="#F4F2EA" />
        <circle cx="44" cy="20" r="3" fill="#D7FF78" />
      </svg>
      <div>
        <p className="text-[18px] font-semibold">{title}</p>
        {children && <p className="mt-1.5 max-w-[56ch] text-[15.5px] leading-relaxed text-muted">{children}</p>}
      </div>
      {action}
    </div>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 py-10 text-[15px] text-muted">
      <Spinner className="h-5 w-5 text-lime" />
      {label}
    </div>
  );
}

/** Progress meter. The track is a darker step of the same hue as the fill. */
export function Meter({ percent, label, tone = "lime" }: { percent: number; label: string; tone?: "lime" | "mint" }) {
  const value = Math.max(0, Math.min(100, percent));
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(value)}
      className={`h-2 w-full overflow-hidden rounded-full ${tone === "lime" ? "bg-[#2F3A1C]" : "bg-[#15362E]"}`}
    >
      <div
        className={`h-full rounded-full ${tone === "lime" ? "bg-lime" : "bg-mint"}`}
        style={{ width: `${value}%` }}
      />
    </div>
  );
}

/** Key/value rows for detail panels. */
export function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-1 text-[15px]">
      {rows.map(([key, value]) => (
        <div key={key} className="flex flex-wrap justify-between gap-x-6 gap-y-1 border-b border-line py-3">
          <dt className="text-muted">{key}</dt>
          <dd className="min-w-0 break-words text-right text-ivory">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
