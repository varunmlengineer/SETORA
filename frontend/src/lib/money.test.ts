import { describe, expect, it } from "vitest";
import { compactINR, formatINR, formatPct, formatRate, parseRupees, rupeesInput } from "./money";

describe("formatINR", () => {
  it("formats whole rupees with Indian digit grouping", () => {
    expect(formatINR(15000000)).toBe("₹1,50,000");
    expect(formatINR(100000000)).toBe("₹10,00,000");
    expect(formatINR(1000000000)).toBe("₹1,00,00,000");
  });

  it("shows paise only when they are not zero", () => {
    expect(formatINR(250050)).toBe("₹2,500.50");
    expect(formatINR(250005)).toBe("₹2,500.05");
    expect(formatINR(250000)).toBe("₹2,500");
    expect(formatINR(5)).toBe("₹0.05");
    expect(formatINR(0)).toBe("₹0");
  });

  it("puts the sign before the rupee symbol", () => {
    expect(formatINR(-150000)).toBe("-₹1,500");
  });

  it("shows a dash for a missing amount", () => {
    expect(formatINR(null)).toBe("–");
    expect(formatINR(undefined)).toBe("–");
  });
});

describe("parseRupees", () => {
  it("reads plain and grouped amounts into paise", () => {
    expect(parseRupees("150000")).toBe(15000000);
    expect(parseRupees("1,00,000")).toBe(10000000);
    expect(parseRupees("100,000")).toBe(10000000);
    expect(parseRupees("0")).toBe(0);
  });

  it("ignores the rupee symbol and spaces", () => {
    expect(parseRupees("₹ 2500.50")).toBe(250050);
    expect(parseRupees("  ₹1,500 ")).toBe(150000);
  });

  it("reads one or two decimal places without floating-point error", () => {
    expect(parseRupees("2500.5")).toBe(250050);
    expect(parseRupees("0.1")).toBe(10);
    expect(parseRupees("19.99")).toBe(1999); // 19.99 * 100 is 1998.9999999999998 in floating point
    expect(parseRupees("1.10")).toBe(110);
  });

  it("rejects text that is not a non-negative amount", () => {
    for (const bad of ["", " ", "abc", "-5", "1.234", "1e5", ".", "5.", ".5", "1,00,000.5.0", "12a"]) {
      expect(parseRupees(bad), JSON.stringify(bad)).toBeNull();
    }
  });

  it("rejects amounts too large to hold exactly", () => {
    expect(parseRupees("99999999999999999")).toBeNull();
  });
});

describe("rupeesInput", () => {
  it("writes paise as the plain text an amount field shows", () => {
    expect(rupeesInput(15000000)).toBe("150000");
    expect(rupeesInput(250050)).toBe("2500.50");
    expect(rupeesInput(250005)).toBe("2500.05");
    expect(rupeesInput(5)).toBe("0.05");
    expect(rupeesInput(0)).toBe("0");
  });

  it("is empty for a missing amount", () => {
    expect(rupeesInput(null)).toBe("");
    expect(rupeesInput(undefined)).toBe("");
  });

  it("round-trips through parseRupees", () => {
    for (const paise of [0, 1, 99, 100, 250050, 15000000, 100000000]) {
      expect(parseRupees(rupeesInput(paise))).toBe(paise);
    }
  });
});

describe("formatRate", () => {
  it("turns basis points into a percentage with two decimals", () => {
    expect(formatRate(1614)).toBe("16.14%");
    expect(formatRate(900)).toBe("9.00%");
    expect(formatRate(3000)).toBe("30.00%");
    expect(formatRate(5)).toBe("0.05%");
  });

  it("shows a dash for a missing rate", () => {
    expect(formatRate(null)).toBe("–");
    expect(formatRate(undefined)).toBe("–");
  });
});

describe("formatPct", () => {
  it("turns a fraction into a percentage", () => {
    expect(formatPct(0.1429)).toBe("14.3%");
    expect(formatPct(0.08, 0)).toBe("8%");
    expect(formatPct(null)).toBe("–");
  });
});

describe("compactINR", () => {
  it("uses thousand, lakh and crore steps", () => {
    expect(compactINR(50000)).toBe("₹500");
    expect(compactINR(4500000)).toBe("₹45K");
    expect(compactINR(15000000)).toBe("₹1.5L");
    expect(compactINR(2000000000)).toBe("₹2Cr");
  });
});
