import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { getMe, login as loginRequest } from "../services/auth";
import { setUnauthorizedHandler } from "../services/http";
import { clearToken, getToken, getTokenExpiry, isTokenExpired, setToken } from "../services/tokenStorage";
import type { User } from "../types/api";

export type AuthStatus = "loading" | "authenticated" | "anonymous";

interface AuthContextValue {
  status: AuthStatus;
  user: User | null;
  /** Shown once on the login page, e.g. "Your session has expired." */
  notice: string | null;
  login: (email: string, password: string) => Promise<void>;
  logout: (notice?: string) => void;
  updateUser: (user: User) => void;
  clearNotice: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

// Fires a little before the token expires, so the user is sent to login
// cleanly instead of hitting a 401 in the middle of an action.
const EXPIRY_MARGIN_MS = 30_000;

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<User | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const expiryTimer = useRef<number | undefined>(undefined);

  const clearExpiryTimer = useCallback(() => {
    if (expiryTimer.current !== undefined) window.clearTimeout(expiryTimer.current);
    expiryTimer.current = undefined;
  }, []);

  const logout = useCallback(
    (message?: string) => {
      const hadSession = getToken() !== null || status === "authenticated";
      clearToken();
      clearExpiryTimer();
      setUser(null);
      setStatus("anonymous");
      if (message && hadSession) setNotice(message);
    },
    [clearExpiryTimer, status],
  );

  const scheduleExpiry = useCallback(
    (token: string) => {
      clearExpiryTimer();
      const exp = getTokenExpiry(token);
      if (exp === null) return;
      const delay = exp * 1000 - Date.now() - EXPIRY_MARGIN_MS;
      expiryTimer.current = window.setTimeout(
        () => logout("Your session has expired. Please sign in again."),
        Math.max(delay, 0),
      );
    },
    [clearExpiryTimer, logout],
  );

  // Restore an existing session on first load.
  useEffect(() => {
    let cancelled = false;

    async function restore() {
      const token = getToken();
      if (!token) {
        setStatus("anonymous");
        return;
      }
      if (isTokenExpired(token)) {
        clearToken();
        setNotice("Your session has expired. Please sign in again.");
        setStatus("anonymous");
        return;
      }
      try {
        const me = await getMe();
        if (cancelled) return;
        setUser(me);
        setStatus("authenticated");
        scheduleExpiry(token);
      } catch {
        if (cancelled) return;
        clearToken();
        setStatus("anonymous");
      }
    }

    void restore();
    return () => {
      cancelled = true;
    };
  }, [scheduleExpiry]);

  // Any 401 from a protected API call ends the session once.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (getToken() === null) return;
      logout("Your session has expired. Please sign in again.");
    });
    return () => setUnauthorizedHandler(null);
  }, [logout]);

  useEffect(() => clearExpiryTimer, [clearExpiryTimer]);

  const login = useCallback(
    async (email: string, password: string) => {
      const token = await loginRequest(email, password);
      setToken(token.access_token);
      const me = await getMe();
      setUser(me);
      setNotice(null);
      setStatus("authenticated");
      scheduleExpiry(token.access_token);
    },
    [scheduleExpiry],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      notice,
      login,
      logout,
      updateUser: setUser,
      clearNotice: () => setNotice(null),
    }),
    [status, user, notice, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
