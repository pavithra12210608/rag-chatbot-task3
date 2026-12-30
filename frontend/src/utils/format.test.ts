import { describe, expect, it } from "vitest";
import { formatBytes, initialsOf, parseApiDate } from "./format";

describe("format helpers", () => {
  it("treats naive API timestamps as UTC", () => {
    const date = parseApiDate("2026-12-29T04:50:38");
    expect(date?.toISOString()).toBe("2026-12-29T04:50:38.000Z");
  });

  it("keeps timestamps that already carry a zone", () => {
    expect(parseApiDate("2026-12-29T04:50:38Z")?.toISOString()).toBe("2026-12-29T04:50:38.000Z");
  });

  it("returns null for missing or invalid dates", () => {
    expect(parseApiDate(null)).toBeNull();
    expect(parseApiDate("not a date")).toBeNull();
  });

  it("formats sizes in B, KB and MB", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2.0 KB");
    expect(formatBytes(5 * 1024 * 1024)).toBe("5.0 MB");
  });

  it("builds initials from first and last name", () => {
    expect(initialsOf("Ada Lovelace")).toBe("AL");
    expect(initialsOf("Cher")).toBe("C");
    expect(initialsOf("")).toBe("?");
  });
});
