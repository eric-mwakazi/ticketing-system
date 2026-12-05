import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { fetchMe, type Me } from "../api/auth";
import { setUnauthorizedHandler } from "../api/client";

/**
 * Holds the idToken returned by login. It is kept in sessionStorage so a page
 * refresh does not log you out, but closing the tab does.
 */
export const TOKEN_STORAGE_KEY = "idToken";

interface AuthState {
  token: string | null;
  /** Who is logged in. null until the server has told us. */
  me: Me | null;
  isAdmin: boolean;
  signIn: (token: string) => void;
  signOut: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

function readStoredToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null; // storage can be blocked, for example in private modes
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(readStoredToken);
  // Remember which token the profile belongs to, so a new login never shows
  // the previous person's details.
  const [profile, setProfile] = useState<{ token: string; me: Me } | null>(
    null,
  );

  const signIn = useCallback((value: string) => {
    try {
      sessionStorage.setItem(TOKEN_STORAGE_KEY, value);
    } catch {
      // keep the token in memory only
    }
    setToken(value);
  }, []);

  const signOut = useCallback(() => {
    try {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    } catch {
      // nothing stored to remove
    }
    setToken(null);
  }, []);

  // If the server says our token is no longer valid, end the session so the
  // route guard sends us back to the login page.
  useEffect(() => {
    setUnauthorizedHandler(signOut);
    return () => setUnauthorizedHandler(null);
  }, [signOut]);

  // Ask the server who we are (name and role) once we have a token.
  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    fetchMe(token)
      .then((me) => {
        if (!cancelled) setProfile({ token, me });
      })
      .catch(() => {
        // The app still works without it; admin pages just stay hidden.
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  const me = profile && profile.token === token ? profile.me : null;

  const value = useMemo(
    () => ({ token, me, isAdmin: me?.role === "admin", signIn, signOut }),
    [token, me, signIn, signOut],
  );
  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
