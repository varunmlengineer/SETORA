// Money helpers. The API speaks whole paise; people type and read rupees.

const INR = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

/** 15000000 -> "₹1,50,000"; paise are shown only when they are not zero. */
export function formatINR(paise: number | null | undefined): string {
  if (paise === null || paise === undefined) return "–";
  const sign = paise < 0 ? "-" : "";
  const abs = Math.abs(Math.round(paise));
  const rupees = Math.floor(abs / 100);
  const rest = abs % 100;
  return `${sign}₹${INR.format(rupees)}${rest ? "." + String(rest).padStart(2, "0") : ""}`;
}

/** Short form for chart axes: ₹45K, ₹1.5L, ₹2Cr. */
export function compactINR(paise: number): string {
  const rupees = paise / 100;
  const trim = (n: number) => String(Number(n.toFixed(1)));
  if (rupees >= 1e7) return `₹${trim(rupees / 1e7)}Cr`;
  if (rupees >= 1e5) return `₹${trim(rupees / 1e5)}L`;
  if (rupees >= 1e3) return `₹${trim(rupees / 1e3)}K`;
  return `₹${Math.round(rupees)}`;
}

/**
 * Parse what a person typed ("1,00,000", "₹ 2500.50") into paise.
 * Done on the string, digit by digit, so no floating-point rounding is involved.
 * Returns null when the text is not a valid non-negative amount.
 */
export function parseRupees(input: string): number | null {
  const cleaned = input.replace(/[₹,\s]/g, "");
  if (!/^\d+(\.\d{1,2})?$/.test(cleaned)) return null;
  const [whole, fraction = ""] = cleaned.split(".");
  const paise = Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
  return Number.isSafeInteger(paise) ? paise : null;
}

/** Paise -> the plain string an amount field should show ("150000" or "2500.50"). */
export function rupeesInput(paise: number | null | undefined): string {
  if (paise === null || paise === undefined) return "";
  const rest = paise % 100;
  return `${Math.floor(paise / 100)}${rest ? "." + String(rest).padStart(2, "0") : ""}`;
}

/** 0.1429 -> "14.3%" */
export function formatPct(fraction: number | null | undefined, digits = 1): string {
  if (fraction === null || fraction === undefined) return "–";
  return `${(fraction * 100).toFixed(digits)}%`;
}

/** 1614 basis points -> "16.14%" */
export function formatRate(bps: number | null | undefined): string {
  if (bps === null || bps === undefined) return "–";
  return `${(bps / 100).toFixed(2)}%`;
}
