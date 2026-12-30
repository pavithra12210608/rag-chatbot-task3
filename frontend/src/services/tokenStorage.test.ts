import { beforeEach, describe, expect, it } from "vitest";
import { clearToken, getToken, getTokenExpiry, isTokenExpired, setToken } from "./tokenStorage";

/** Builds an unsigned JWT-shaped string. The client only reads the payload. */
function fakeJwt(payload: Record<string, unknown>): string {
  const encode = (value: object) =>
    btoa(JSON.stringify(value)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode(payload)}.signature`;
}

describe("token storage", () => {
  beforeEach(() => window.sessionStorage.clear());

  it("stores the token in sessionStorage and clears it", () => {
    setToken("abc");
    expect(getToken()).toBe("abc");
    expect(window.localStorage.length).toBe(0);
    clearToken();
    expect(getToken()).toBeNull();
  });

  it("reads the exp claim from the payload", () => {
    expect(getTokenExpiry(fakeJwt({ sub: "1", exp: 2_000_000_000 }))).toBe(2_000_000_000);
  });

  it("treats a token past its expiry as expired", () => {
    const past = Math.floor(Date.now() / 1000) - 60;
    expect(isTokenExpired(fakeJwt({ sub: "1", exp: past }))).toBe(true);
  });

  it("treats a token expiring within the safety margin as expired", () => {
    const soon = Math.floor(Date.now() / 1000) + 10;
    expect(isTokenExpired(fakeJwt({ sub: "1", exp: soon }), 30)).toBe(true);
    expect(isTokenExpired(fakeJwt({ sub: "1", exp: soon }), 0)).toBe(false);
  });

  it("treats malformed tokens as expired", () => {
    expect(isTokenExpired("not-a-token")).toBe(true);
    expect(getTokenExpiry("a.b.c")).toBeNull();
  });
});
