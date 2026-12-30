import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { changePassword, updateProfile } from "./auth";
import { setToken, clearToken } from "./tokenStorage";

const fetchSpy = vi.fn();

function fakeJwt(): string {
  const encode = (value: object) => btoa(JSON.stringify(value)).replace(/=+$/, "");
  return `${encode({ alg: "HS256" })}.${encode({ sub: "1", exp: Math.floor(Date.now() / 1000) + 3600 })}.sig`;
}

describe("profile and password requests", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    setToken(fakeJwt());
    fetchSpy.mockReset();
    fetchSpy.mockResolvedValue(new Response(JSON.stringify({ id: 1, name: "A", email: "a@b.co", message: "ok" }), { status: 200 }));
    vi.stubGlobal("fetch", fetchSpy);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    clearToken();
  });

  it("updateProfile sends PATCH /auth/me with a JSON body", async () => {
    await updateProfile({ name: "New Name" });
    const [url, init] = fetchSpy.mock.calls[0] ?? [];
    expect(String(url)).toMatch(/\/auth\/me$/);
    expect(init.method).toBe("PATCH");
    expect(JSON.parse(init.body)).toEqual({ name: "New Name" });
  });

  it("changePassword sends PATCH /auth/me/password", async () => {
    await changePassword({ current_password: "old-password-1", new_password: "new-password-2" });
    const [url, init] = fetchSpy.mock.calls[0] ?? [];
    expect(String(url)).toMatch(/\/auth\/me\/password$/);
    expect(init.method).toBe("PATCH");
  });
});
