/**
 * The access token lives in sessionStorage: it is cleared when the browser tab
 * closes, and it is never written to a cookie or to localStorage.
 *
 * Limitation: any script running on this page could read sessionStorage. The
 * app mitigates this by never rendering raw HTML (see MarkdownContent) and by
 * keeping third-party scripts out. A true HttpOnly cookie would need backend
 * changes, which are out of scope here.
 */
const TOKEN_KEY = "docchat.access_token";

export function getToken(): string | null {
  try {
    return window.sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  window.sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  try {
    window.sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    // Storage can be unavailable (private mode, disabled cookies). Nothing to clear.
  }
}

/** Reads the `exp` claim WITHOUT verifying the signature (the server does that). */
export function getTokenExpiry(token: string): number | null {
  try {
    const payload = token.split(".")[1];
    if (!payload) return null;
    const base64 = payload.replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "=");
    const json = JSON.parse(atob(padded)) as { exp?: unknown };
    return typeof json.exp === "number" ? json.exp : null;
  } catch {
    return null;
  }
}

/** True when the token is expired or will expire within `skewSeconds`. */
export function isTokenExpired(token: string, skewSeconds = 30, now = Date.now()): boolean {
  const exp = getTokenExpiry(token);
  if (exp === null) return true;
  return exp * 1000 - skewSeconds * 1000 <= now;
}
