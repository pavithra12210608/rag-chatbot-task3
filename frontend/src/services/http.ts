import { API_BASE_URL } from "../config/env";
import { getToken, isTokenExpired } from "./tokenStorage";

/** Error with a user-safe message. Never carries stack traces or secrets. */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

let unauthorizedHandler: (() => void) | null = null;

/** AuthContext registers a handler that clears the session and redirects. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export function buildUrl(path: string): string {
  return `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}

const STATUS_MESSAGES: Record<number, string> = {
  400: "The request was not accepted. Please check the details and try again.",
  403: "You do not have permission to do that.",
  404: "That item could not be found.",
  409: "This conflicts with existing data.",
  413: "The file is too large.",
  422: "Some of the information is invalid. Please check the form.",
  429: "Too many requests. Please wait a moment and try again.",
  500: "Something went wrong on the server. Please try again.",
  502: "The AI service did not respond. Please try again.",
  503: "A required service is temporarily unavailable.",
};

/** Turns FastAPI's `detail` (string, or a list of validation items) into text. */
export function extractDetail(payload: unknown): string | null {
  if (!payload || typeof payload !== "object") return null;
  const detail = (payload as { detail?: unknown }).detail;

  if (typeof detail === "string") return detail;

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) =>
        item && typeof item === "object" && "msg" in item ? String((item as { msg: unknown }).msg) : null,
      )
      .filter((m): m is string => Boolean(m));
    return messages.length ? messages.join(" ") : null;
  }

  return null;
}

export async function toApiError(response: Response): Promise<ApiError> {
  let detail: string | null = null;

  try {
    detail = extractDetail(await response.json());
  } catch {
    detail = null;
  }

  // Show the API's detail for client errors. For 5xx, show it only where the
  // backend deliberately exposes user-facing text (503 carries a document's
  // processing error). Other 5xx responses use a generic message.
  const exposeDetail = response.status < 500 || response.status === 503;
  const fallback = STATUS_MESSAGES[response.status] ?? "Unexpected error. Please try again.";

  return new ApiError(response.status, exposeDetail && detail ? detail : fallback);
}

interface RequestOptions extends RequestInit {
  /** Set false for login/register, which do not carry a session token. */
  auth?: boolean;
}

/** Shared entry point for JSON API calls. */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { auth = true, headers: rawHeaders, ...init } = options;
  const headers = new Headers(rawHeaders);
  const token = auth ? getToken() : null;

  if (auth) {
    // Do not spend a round trip on a token the server would reject anyway.
    if (!token || isTokenExpired(token)) {
      handleUnauthorized(Boolean(token));
      throw new ApiError(401, "Your session has expired. Please sign in again.");
    }
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(buildUrl(path), { ...init, headers });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check that the backend is running and try again.");
  }

  if (response.status === 401 && auth) {
    handleUnauthorized(true);
    throw new ApiError(401, "Your session has expired. Please sign in again.");
  }

  if (!response.ok) {
    throw await toApiError(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

function handleUnauthorized(hadToken: boolean): void {
  // Only react once per session: the handler itself is idempotent.
  if (hadToken && unauthorizedHandler) {
    unauthorizedHandler();
  }
}

/** Standard headers for a JSON body. */
export function jsonBody(body: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}
