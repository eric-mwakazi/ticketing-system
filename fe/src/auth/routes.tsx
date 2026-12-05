import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "./AuthContext";

/** Only for logged-in people; everyone else is sent to the login page. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { token } = useAuth();
  return token ? children : <Navigate to="/login" replace />;
}

/** Login and signup pages: logged-in people are sent on to the app. */
export function GuestOnly({ children }: { children: ReactNode }) {
  const { token } = useAuth();
  return token ? <Navigate to="/" replace /> : children;
}

/**
 * Admin pages. Waits until the server has said who you are, and sends
 * everyone who is not an admin back to their tickets.
 */
export function RequireAdmin({ children }: { children: ReactNode }) {
  const { me, isAdmin } = useAuth();
  if (!me) {
    return (
      <p className="state" role="status">
        <span className="spinner spinner--dark" aria-hidden="true" />
        Checking your access…
      </p>
    );
  }
  return isAdmin ? children : <Navigate to="/" replace />;
}
