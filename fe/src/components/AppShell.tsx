import { useCallback, useEffect, useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { logout } from "../api/auth";
import { countPending } from "../api/tickets";
import { useAuth } from "../auth/AuthContext";
import { usePolling } from "../hooks/usePolling";
import { onTicketsChanged } from "../lib/events";
import { Button } from "./Button";
import { NotificationBell } from "./NotificationBell";
import { Wordmark } from "./Wordmark";

const CHECK_EVERY_MS = 30_000;

/** Admins: how many tickets are waiting to be assigned, kept up to date. */
function usePendingCount(enabled: boolean, token: string | null): number {
  const [count, setCount] = useState(0);

  const refresh = useCallback(() => {
    if (!token) return;
    countPending(token)
      .then(setCount)
      .catch(() => {
        // Not worth interrupting anyone; the next check will try again.
      });
  }, [token]);

  usePolling(refresh, CHECK_EVERY_MS, enabled && Boolean(token));
  // Refresh straight away when something on this page changes tickets.
  useEffect(
    () => (enabled ? onTicketsChanged(refresh) : undefined),
    [enabled, refresh],
  );
  return enabled ? count : 0;
}

/** The frame around every signed-in page: a top bar and the page itself. */
export function AppShell() {
  const { token, signOut, isAdmin } = useAuth();
  const [busy, setBusy] = useState(false);
  const pending = usePendingCount(isAdmin, token);

  async function handleLogout() {
    setBusy(true);
    try {
      if (token) await logout(token); // revokes the token on the server
    } catch {
      // Even if the server cannot be reached, end the session here.
    } finally {
      signOut();
    }
  }

  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="shell__bar">
        <div className="shell__bar-inner">
          <Link to="/" className="shell__brand" aria-label="Ticketing home">
            <Wordmark />
          </Link>

          <nav className="shell__nav" aria-label="Main">
            <NavLink to="/" end className="shell__link">
              My tickets
            </NavLink>
            {isAdmin && (
              <NavLink to="/admin/pending" className="shell__link">
                Pending
                {pending > 0 && (
                  <span className="shell__count">
                    <span aria-hidden="true">{pending}</span>
                    <span className="sr-only"> waiting to be assigned</span>
                  </span>
                )}
              </NavLink>
            )}
            {isAdmin && (
              <NavLink to="/admin/people" className="shell__link">
                People
              </NavLink>
            )}
            {isAdmin && (
              <NavLink to="/admin/teams" className="shell__link">
                Teams
              </NavLink>
            )}
            {isAdmin && (
              <NavLink to="/admin/roles" className="shell__link">
                Roles
              </NavLink>
            )}
            {isAdmin && (
              <NavLink to="/admin/alerts" className="shell__link">
                Alerts
              </NavLink>
            )}
          </nav>

          <div className="shell__actions">
            <NotificationBell />
            <Button
              variant="light"
              onClick={handleLogout}
              loading={busy}
              loadingLabel="Logging out…"
            >
              Log out
            </Button>
          </div>
        </div>
      </header>
      <main className="shell__main" id="main">
        <Outlet />
      </main>
    </div>
  );
}
