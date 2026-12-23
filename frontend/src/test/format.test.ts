import { describe, expect, it } from "vitest";
import { money, monthLabel, num, pct } from "../format";

describe("format", () => {
  it("formats money, numbers and percentages", () => {
    expect(money(1234567.4, "EGP")).toBe("1,234,567 EGP");
    expect(money(1234567, "EGP", true)).toBe("1.2M EGP");
    expect(money(null)).toBe("–");
    expect(num(1999.6)).toBe("2,000");
    expect(pct(0.2346)).toBe("23.5%");
    expect(pct(null)).toBe("–");
    expect(monthLabel("2025-03-01")).toBe("Mar 25");
  });
});
