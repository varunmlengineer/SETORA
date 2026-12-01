"use client";

/**
 * Charts (Recharts). House rules, applied to every chart in this file:
 *  - thin marks: bars at most 20px, lines 2px, a rounded data-end and a square baseline
 *  - quiet, solid hairline grid; axis text in text colours, never in the series colour
 *  - a hover tooltip on every chart, and the same numbers always exist as a table on the page
 *  - colour follows meaning and is fixed: lime = the main series, mint = the comparison
 *    or "lowers", orange = "raises". Each pair was checked for colour-blind separation.
 */
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatDate } from "@/lib/format";
import { compactINR, formatINR, formatPct } from "@/lib/money";
import type { Contribution, Grade, Metrics } from "@/lib/types";

const LIME = "#D7FF78";
const MINT = "#56D6B0";
const ORANGE = "#E8A45E";
const GRID = "#232D27";
const AXIS = "#3B4A40";
const TEXT = "#B4BAAF";
const SURFACE = "#070807";

const tick = { fill: TEXT, fontSize: 12.5, fontFamily: '"IBM Plex Mono", monospace' };

interface TipRow {
  label: string;
  value: string;
  color?: string;
}

function TipBox({ title, rows }: { title?: string; rows: TipRow[] }) {
  return (
    <div className="border border-line-strong bg-charcoal px-3.5 py-2.5 text-[13.5px] shadow-[0_8px_24px_rgba(0,0,0,0.5)]">
      {title && <p className="mb-1.5 text-muted">{title}</p>}
      {rows.map((row) => (
        <p key={row.label} className="flex items-center gap-2.5">
          {row.color && <span className="h-0.5 w-3.5 flex-none" style={{ background: row.color }} />}
          <span className="font-semibold text-ivory">{row.value}</span>
          <span className="text-muted">{row.label}</span>
        </p>
      ))}
    </div>
  );
}

/** A bar with a 4px rounded data-end and a square end on the baseline. */
function barPath(x: number, y: number, width: number, height: number, end: "top" | "left" | "right") {
  const w = Math.abs(width);
  const h = Math.abs(height);
  const left = width < 0 ? x + width : x;
  const top = height < 0 ? y + height : y;
  const r = Math.min(4, w / 2, h / 2);
  if (end === "top") {
    return `M${left},${top + h}V${top + r}Q${left},${top} ${left + r},${top}H${left + w - r}Q${left + w},${top} ${left + w},${top + r}V${top + h}Z`;
  }
  if (end === "right") {
    return `M${left},${top}H${left + w - r}Q${left + w},${top} ${left + w},${top + r}V${top + h - r}Q${left + w},${top + h} ${left + w - r},${top + h}H${left}Z`;
  }
  return `M${left + w},${top}H${left + r}Q${left},${top} ${left},${top + r}V${top + h - r}Q${left},${top + h} ${left + r},${top + h}H${left + w}Z`;
}

// --------------------------------------------------------------------------- factor contributions
/**
 * Diverging bars: what pushed this estimate up (orange) or down (mint), largest first.
 * Each label sits on its own line above its bar, so long labels never wrap into each
 * other and the bars keep the full width on a phone.
 */
export function FactorChart({ contributions }: { contributions: Contribution[] }) {
  const data = contributions.map((c) => ({ ...c, value: c.contribution }));
  const extent = Math.max(0.1, ...data.map((d) => Math.abs(d.value)));
  const ROW = 46; // label line + bar
  return (
    <div>
      <div className="mb-3 flex flex-wrap gap-x-6 gap-y-1 text-[13.5px] text-muted">
        <span className="flex items-center gap-2"><span className="h-2.5 w-2.5 bg-mint" />Lowers the estimate</span>
        <span className="flex items-center gap-2"><span className="h-2.5 w-2.5 bg-orange" />Raises the estimate</span>
      </div>
      <div style={{ height: data.length * ROW + 30 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 0, right: 22, bottom: 0, left: 22 }} barCategoryGap={0}>
            <CartesianGrid horizontal={false} stroke={GRID} />
            <XAxis type="number" domain={[-extent, extent]} tick={tick} tickLine={false} axisLine={{ stroke: AXIS }}
              tickFormatter={(v: number) => (v > 0 ? `+${v.toFixed(1)}` : v.toFixed(1))} tickCount={5} />
            <YAxis type="category" dataKey="label" width={1} tickLine={false} axisLine={false} interval={0}
              tick={(props: any) => (
                <text x={0} y={props.y - 13} fill="#F4F2EA" fontSize={13.5}>{props.payload.value}</text>
              )} />
            <ReferenceLine x={0} stroke={AXIS} />
            <Tooltip cursor={{ fill: "#111613" }} isAnimationActive={false}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const row = payload[0].payload as Contribution;
                return (
                  <TipBox title={row.label} rows={[{
                    value: `${row.contribution > 0 ? "+" : ""}${row.contribution.toFixed(3)}`,
                    label: `${row.direction} the estimate (log-odds)`,
                    color: row.contribution > 0 ? ORANGE : MINT,
                  }]} />
                );
              }} />
            <Bar dataKey="value" barSize={14} isAnimationActive={false}
              shape={(props: any) => (
                <path d={barPath(props.x, props.y, props.width, props.height, props.payload.value >= 0 ? "right" : "left")}
                  fill={props.payload.value >= 0 ? ORANGE : MINT} />
              )} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------- outstanding balance
/** Outstanding balance after each recorded repayment (single series, so no legend). */
export function BalanceChart({ points }: { points: { at: string; outstanding: number }[] }) {
  const data = points.map((p) => ({ ...p, time: new Date(p.at).getTime() }));
  const last = data[data.length - 1];
  return (
    <div className="h-[240px]">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 12, right: 16, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="time" type="number" scale="time" domain={["dataMin", "dataMax"]} tick={tick} tickLine={false}
            axisLine={{ stroke: AXIS }} tickFormatter={(t: number) => formatDate(new Date(t).toISOString()).replace(/ \d{4}$/, "")}
            minTickGap={48} />
          <YAxis tick={tick} tickLine={false} axisLine={false} width={64} tickFormatter={(v: number) => compactINR(v)}
            domain={[0, "dataMax"]} tickCount={5} />
          <Tooltip cursor={{ stroke: AXIS }} isAnimationActive={false}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const row = payload[0].payload as { at: string; outstanding: number };
              return <TipBox title={formatDate(row.at)} rows={[{ value: formatINR(row.outstanding), label: "outstanding", color: LIME }]} />;
            }} />
          <Area type="stepAfter" dataKey="outstanding" stroke={LIME} strokeWidth={2} fill={LIME} fillOpacity={0.1}
            isAnimationActive={false}
            dot={(props: any) =>
              props.index === data.length - 1 ? (
                <circle key="end" cx={props.cx} cy={props.cy} r={5} fill={LIME} stroke={SURFACE} strokeWidth={2} />
              ) : (
                <g key={props.index} />
              )
            }
            activeDot={{ r: 5, fill: LIME, stroke: SURFACE, strokeWidth: 2 }} />
        </AreaChart>
      </ResponsiveContainer>
      <p className="sr-only">Outstanding balance is now {last ? formatINR(last.outstanding) : "unknown"}.</p>
    </div>
  );
}

// --------------------------------------------------------------------------- holdings by grade
/** Allocated capital per risk grade: one series, one hue; the grade is on the axis. */
export function GradeChart({ data }: { data: { grade: Grade; amount: number }[] }) {
  return (
    <div className="h-[220px]">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 20, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="grade" tick={{ ...tick, fill: "#F4F2EA", fontSize: 13.5 }} tickLine={false} axisLine={{ stroke: AXIS }} />
          <YAxis tick={tick} tickLine={false} axisLine={false} width={64} tickFormatter={(v: number) => compactINR(v)} tickCount={4} />
          <Tooltip cursor={{ fill: "#111613" }} isAnimationActive={false}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const row = payload[0].payload as { grade: Grade; amount: number };
              return <TipBox title={`Grade ${row.grade}`} rows={[{ value: formatINR(row.amount), label: "allocated", color: LIME }]} />;
            }} />
          <Bar dataKey="amount" barSize={20} isAnimationActive={false}
            shape={(props: any) => <path d={barPath(props.x, props.y, props.width, props.height, "top")} fill={LIME} />}>
            {data.map((row) => (
              <Cell key={row.grade} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

// --------------------------------------------------------------------------- calibration
/** Predicted versus observed default rate in ten equal groups of test loans. */
export function CalibrationChart({ rows }: { rows: Metrics["calibration"] }) {
  const data = rows.map((r) => ({ group: r.bin, predicted: r.mean_predicted, observed: r.observed_rate, count: r.count }));
  const end = data[data.length - 1];
  const direct = (dataKey: "predicted" | "observed", text: string, dy: number) => (props: any) =>
    props.index === data.length - 1 ? (
      <text key={dataKey} x={props.x - 10} y={props.y + dy} textAnchor="end" fill="#F4F2EA" fontSize={12.5}>
        {text} {formatPct(end[dataKey], 1)}
      </text>
    ) : (
      <g key={`${dataKey}-${props.index}`} />
    );
  const observedAbove = end.observed >= end.predicted;
  return (
    <div>
      <div className="mb-3 flex flex-wrap gap-x-6 gap-y-1 text-[13.5px] text-muted">
        <span className="flex items-center gap-2"><span className="h-0.5 w-4 bg-lime" />Mean predicted probability</span>
        <span className="flex items-center gap-2"><span className="h-2 w-2 rotate-45 bg-mint" />Observed default rate</span>
      </div>
      <div className="h-[280px]">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 22, right: 18, bottom: 4, left: 0 }}>
            <CartesianGrid vertical={false} stroke={GRID} />
            <XAxis dataKey="group" tick={tick} tickLine={false} axisLine={{ stroke: AXIS }} />
            <YAxis tick={tick} tickLine={false} axisLine={false} width={48} tickFormatter={(v: number) => `${Math.round(v * 100)}%`}
              domain={[0, "auto"]} tickCount={5} />
            <Tooltip cursor={{ stroke: AXIS }} isAnimationActive={false}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const row = payload[0].payload as (typeof data)[number];
                return (
                  <TipBox title={`Group ${row.group} of 10 (${row.count.toLocaleString("en-IN")} loans)`}
                    rows={[
                      { value: formatPct(row.predicted, 1), label: "predicted", color: LIME },
                      { value: formatPct(row.observed, 1), label: "observed", color: MINT },
                    ]} />
                );
              }} />
            <Line type="linear" dataKey="predicted" stroke={LIME} strokeWidth={2} isAnimationActive={false}
              dot={{ r: 4, fill: LIME, stroke: SURFACE, strokeWidth: 2 }} activeDot={{ r: 5, fill: LIME, stroke: SURFACE, strokeWidth: 2 }}
              label={direct("predicted", "Predicted", observedAbove ? 20 : -12)} />
            <Line type="linear" dataKey="observed" stroke={MINT} strokeWidth={2} isAnimationActive={false}
              dot={(props: any) => (
                <rect key={props.index} x={props.cx - 4} y={props.cy - 4} width={8} height={8} fill={MINT} stroke={SURFACE}
                  strokeWidth={2} transform={`rotate(45 ${props.cx} ${props.cy})`} />
              )}
              activeDot={{ r: 5, fill: MINT, stroke: SURFACE, strokeWidth: 2 }}
              label={direct("observed", "Observed", observedAbove ? -12 : 20)} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-2 text-[13.5px] text-muted">
        Horizontal axis: test loans sorted by predicted probability and cut into ten equal groups (1 = lowest).
      </p>
    </div>
  );
}
