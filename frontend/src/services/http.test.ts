import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiRequest, extractDetail, setUnauthorizedHandler, toApiError } from "./http";
import { setToken, clearToken } from "./tokenStorage";

function fakeJwt(exp: number): string {
  const encode = (value: object) => btoa(JSON.stringify(value)).replace(/=+$/, "");
  return `${encode({ alg: "HS256" })}.${encode({ sub: "1", exp })}.sig`;
}

const liveToken = () => fakeJwt(Math.floor(Date.now() / 1000) + 3600);

describe("extractDetail", () => {
  it("returns a string detail as-is", () => {
    expect(extractDetail({ detail: "Invalid email or password" })).toBe("Invalid email or password");
  });

  it("joins FastAPI validation messages", () => {
    expect(
      extractDetail({
        detail: [
          { loc: ["body", "email"], msg: "value is not a valid email address", type: "value_error" },
          { loc: ["body", "password"], msg: "String should have at least 8 characters", type: "string_too_short" },
        ],
      }),
    ).toBe("value is not a valid email address String should have at least 8 characters");
  });

  it("returns null when there is no usable detail", () => {
    expect(extractDetail({})).toBeNull();
    expect(extractDetail(null)).toBeNull();
  });
});

describe("toApiError", () => {
  it("hides internal 5xx details but shows the 503 processing message", async () => {
    const internal = await toApiError(new Response(JSON.stringify({ detail: "SQL: table users locked" }), { status: 500 }));
    expect(internal.message).not.toContain("SQL");
    expect(internal.message).toBe("Something went wrong on the server. Please try again.");

    const processing = await toApiError(new Response(JSON.stringify({ detail: "Redis is not reachable." }), { status: 503 }));
    expect(processing.message).toBe("Redis is not reachable.");
  });

  it("shows the API detail for client errors", async () => {
    const error = await toApiError(new Response(JSON.stringify({ detail: "Document not found or access denied." }), { status: 404 }));
    expect(error.status).toBe(404);
    expect(error.message).toBe("Document not found or access denied.");
  });
});

describe("apiRequest session handling", () => {
  const fetchSpy = vi.fn();
  const handler = vi.fn();

  beforeEach(() => {
    window.sessionStorage.clear();
    fetchSpy.mockReset();
    handler.mockReset();
    vi.stubGlobal("fetch", fetchSpy);
    setUnauthorizedHandler(handler);
  });

  afterEach(() => {
    setUnauthorizedHandler(null);
    vi.unstubAllGlobals();
    clearToken();
  });

  it("does not call the API with an expired token", async () => {
    setToken(fakeJwt(Math.floor(Date.now() / 1000) - 5));

    await expect(apiRequest("/documents")).rejects.toMatchObject({ status: 401 });
    expect(fetchSpy).not.toHaveBeenCalled();
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("attaches the Bearer token to protected requests", async () => {
    const token = liveToken();
    setToken(token);
    fetchSpy.mockResolvedValue(new Response(JSON.stringify({ documents: [] }), { status: 200 }));

    await apiRequest("/documents");

    const headers = new Headers(fetchSpy.mock.calls[0]?.[1]?.headers);
    expect(headers.get("Authorization")).toBe(`Bearer ${token}`);
  });

  it("ends the session when the server answers 401", async () => {
    setToken(liveToken());
    fetchSpy.mockResolvedValue(new Response(JSON.stringify({ detail: "Invalid or expired authentication token." }), { status: 401 }));

    await expect(apiRequest("/auth/me")).rejects.toBeInstanceOf(ApiError);
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("does not treat a failed login (401 without a session) as an expired session", async () => {
    fetchSpy.mockResolvedValue(new Response(JSON.stringify({ detail: "Invalid email or password" }), { status: 401 }));

    await expect(apiRequest("/auth/login", { auth: false, method: "POST" })).rejects.toMatchObject({
      status: 401,
      message: "Invalid email or password",
    });
    expect(handler).not.toHaveBeenCalled();
  });

  it("reports an unreachable backend as status 0 with a clear message", async () => {
    setToken(liveToken());
    fetchSpy.mockRejectedValue(new TypeError("Failed to fetch"));

    await expect(apiRequest("/documents")).rejects.toMatchObject({
      status: 0,
      message: expect.stringContaining("Cannot reach the server"),
    });
  });
});
