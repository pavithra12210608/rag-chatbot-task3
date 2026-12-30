import { describe, expect, it } from "vitest";
import { API_BASE_URL } from "../config/env";

describe("configuration", () => {
  it("defaults the API base path to /api (proxied in development)", () => {
    expect(API_BASE_URL).toBe("/api");
  });
});
