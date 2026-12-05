import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { setUnauthorizedHandler } from "../api/client";

/**
 * Holds the idToken returned by login. It is kept in sessionStorage so a page
 * refresh does not log you out, but closing the tab does.
 */
export const TOKEN_STORAGE_KEY = "idToken";

interface AuthState {
  token: string | null;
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

  const value = useMemo(
    () => ({ token, signIn, signOut }),
    [token, signIn, signOut],
  );
  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
