import { describe, expect, it } from "vitest";
import { isValidEmail, passwordProblem, validateProfilePicture, validateUploadFile } from "./validation";

const file = (name: string, size: number, type = "") => {
  const blob = new Blob([new Uint8Array(size)], { type });
  return new File([blob], name, { type });
};

describe("validation", () => {
  it("checks email shape", () => {
    expect(isValidEmail("ada@example.com")).toBe(true);
    expect(isValidEmail("ada@example")).toBe(false);
    expect(isValidEmail("not an email")).toBe(false);
  });

  it("mirrors the backend password rule (8 to 128 characters)", () => {
    expect(passwordProblem("short")).toMatch(/at least 8/);
    expect(passwordProblem("x".repeat(129))).toMatch(/at most 128/);
    expect(passwordProblem("long-enough")).toBeNull();
  });

  it("accepts PDF and TXT files only", () => {
    expect(validateUploadFile(file("policy.PDF", 10))).toBeNull();
    expect(validateUploadFile(file("notes.txt", 10))).toBeNull();
    expect(validateUploadFile(file("photo.png", 10))).toMatch(/not supported/);
  });

  it("rejects empty files and files over 25 MB", () => {
    expect(validateUploadFile(file("empty.txt", 0))).toMatch(/empty/);
    expect(validateUploadFile(file("big.pdf", 26 * 1024 * 1024))).toMatch(/maximum size/);
  });

  it("validates profile pictures by type and size", () => {
    expect(validateProfilePicture(file("a.png", 100, "image/png"))).toBeNull();
    expect(validateProfilePicture(file("a.gif", 100, "image/gif"))).toMatch(/JPEG, PNG or WebP/);
    expect(validateProfilePicture(file("a.jpg", 3 * 1024 * 1024, "image/jpeg"))).toMatch(/2 MB/);
  });
});
