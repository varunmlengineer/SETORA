import type { Config } from "tailwindcss";

/**
 * Setora design tokens.
 *
 * Black and the two dark greens do most of the work. Ivory is for text and the
 * occasional light surface. Acid lime is the one loud colour: primary actions
 * and the thing a screen is about, never decoration.
 */
const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#070807",          // page background (true black, slightly green)
        charcoal: "#111613",     // raised surface
        forest: "#1C2520",       // secondary surface, hover
        line: "#232D27",         // hairline borders
        "line-strong": "#3B4A40",
        lime: "#D7FF78",         // primary accent and CTA
        mint: "#56D6B0",         // positive states, secondary accent
        ivory: "#F4F2EA",        // primary text, light surfaces
        muted: "#B4BAAF",        // body text on dark
        dim: "#8C968C",          // labels on dark
        orange: "#E8A45E",       // warnings
        red: "#F87171",          // errors
      },
      fontFamily: {
        sans: ['"Archivo Variable"', "Helvetica Neue", "Arial", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "Menlo", "Consolas", "monospace"],
      },
      maxWidth: { wrap: "1280px" },
      borderRadius: {
        // Setora's signature: opposite corners rounded, the other two square.
        cut: "14px 0 14px 0",
        "cut-lg": "32px 0 32px 0",
      },
    },
  },
  plugins: [],
};

export default config;
