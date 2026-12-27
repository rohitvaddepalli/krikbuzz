import { describe, expect, it } from "vitest";
import {
  formatOverBall,
  formatOvers,
  formatRunRate,
  tokenBadgeStyle,
} from "../lib/format-cricket";

describe("format-cricket helpers", () => {
  it("formats legal balls into cricket over notation", () => {
    expect(formatOvers(0)).toBe("0.0");
    expect(formatOvers(5)).toBe("0.5");
    expect(formatOvers(6)).toBe("1.0");
    expect(formatOvers(110)).toBe("18.2");
  });

  it("formats run rates safely", () => {
    expect(formatRunRate(8.5)).toBe("8.50");
    expect(formatRunRate(null)).toBe("0.00");
    expect(formatRunRate(undefined)).toBe("0.00");
  });

  it("formats over.ball display", () => {
    expect(formatOverBall(1, 1)).toBe("0.1");
    expect(formatOverBall(19, 3)).toBe("18.3");
  });

  it("returns distinct styles for wicket, six, four, and extras", () => {
    expect(tokenBadgeStyle("W")).toContain("danger");
    expect(tokenBadgeStyle("6")).toContain("accent");
    expect(tokenBadgeStyle("4")).toContain("info");
    expect(tokenBadgeStyle("Wd")).toContain("warning");
  });
});
