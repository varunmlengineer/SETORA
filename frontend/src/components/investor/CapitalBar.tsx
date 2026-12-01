import { formatINR } from "@/lib/money";

/**
 * Available versus allocated capital as one bar split in two (a part-to-whole of two
 * values reads better as a split bar than as a pie). Values are written out underneath.
 */
export function CapitalBar({ available, allocated }: { available: number; allocated: number }) {
  const total = available + allocated;
  const share = (value: number) => (total ? (100 * value) / total : 0);
  const parts = [
    { label: "Available to allocate", value: available, color: "#D7FF78" },
    { label: "Allocated to loans", value: allocated, color: "#56D6B0" },
  ];
  const shown = parts.filter((p) => p.value > 0);
  return (
    <figure className="m-0">
      <div className="flex h-3 w-full gap-[2px] overflow-hidden rounded-full" role="img"
        aria-label={`${formatINR(available)} available, ${formatINR(allocated)} allocated, of ${formatINR(total)} in total`}>
        {shown.length === 0 ? (
          <div className="h-full w-full bg-line" />
        ) : (
          shown.map((p) => (
            <div key={p.label} className="h-full" style={{ width: `${share(p.value)}%`, background: p.color }} />
          ))
        )}
      </div>
      <figcaption className="mt-4 grid gap-x-10 gap-y-3 sm:grid-cols-2">
        {parts.map((p) => (
          <div key={p.label} className="flex items-baseline gap-3">
            <span className="h-2.5 w-2.5 flex-none rounded-[2px]" style={{ background: p.color }} />
            <span className="text-[14.5px] text-muted">{p.label}</span>
            <span className="num ml-auto text-[15px] font-medium text-ivory">
              {formatINR(p.value)}
              <span className="ml-2 font-normal text-dim">{share(p.value).toFixed(0)}%</span>
            </span>
          </div>
        ))}
      </figcaption>
    </figure>
  );
}
