// The Setora mark and wordmark, drawn as inline SVG so they stay sharp at any size.

const LIME = "#D7FF78";
const IVORY = "#F4F2EA";

const TOP = "M90 405C180 320 290 195 345 158C375 138 405 125 445 125L832 125C790 170 740 230 700 262C668 288 640 300 595 300L345 300C280 300 200 318 90 405Z";
const MIDDLE = "M92 407L255 407C320 407 370 425 425 468L585 597L370 597C310 597 270 567 235 535L92 407Z";
const BOTTOM = "M475 378L622 378C690 378 730 395 775 435L815 472C860 512 870 565 835 612L690 776C655 815 615 832 555 832L120 832C190 772 280 690 320 672C340 663 365 660 400 660L690 660C740 658 775 645 797 626L475 378Z";

/** The S mark. `emphasis` dims one half: lime for investors, ivory for borrowers. */
export function LogoMark({
  className,
  emphasis = "both",
}: {
  className?: string;
  emphasis?: "both" | "lime" | "ivory";
}) {
  return (
    <svg viewBox="88 123 786 712" fill="none" aria-hidden="true" className={className}>
      <path fill={LIME} opacity={emphasis === "ivory" ? 0.24 : 1} d={TOP} />
      <path fill={LIME} opacity={emphasis === "ivory" ? 0.24 : 1} d={MIDDLE} />
      <path fill={IVORY} opacity={emphasis === "lime" ? 0.24 : 1} d={BOTTOM} />
    </svg>
  );
}

/** Mark plus the SETORA wordmark. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 500 100" fill="none" role="img" aria-label="Setora" className={className}>
      <g transform="scale(0.14045) translate(-88 -123)">
        <path fill={LIME} d={TOP} />
        <path fill={LIME} d={MIDDLE} />
        <path fill={IVORY} d={BOTTOM} />
      </g>
      <g transform="translate(146.5 29) scale(0.2625) translate(-62 -52)">
        <g stroke={IVORY} strokeWidth="28">
          <path d="M243 66H109A33 33 0 0 0 109 132H196A33 33 0 0 1 196 198H62" />
          <path d="M339 52V212M339 66H465M339 132H465M339 198H465" />
          <path d="M535 66H672M603.5 66V212" />
          <ellipse cx="816.5" cy="132" rx="74.5" ry="66" />
          <path d="M999 52V212M999 66H1093A33 33 0 0 1 1093 132H999" />
        </g>
        <path fill={IVORY} d="M1052 146H1088L1142 212H1106Z" />
        <path fill={IVORY} d="M1208 212L1308 52L1408 212H1375L1308 104.8L1241 212Z" />
      </g>
    </svg>
  );
}
