import { useState } from "react";
import { Link, Outlet } from "react-router-dom";
import { logout } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { Button } from "./Button";
import { Wordmark } from "./Wordmark";

/** The frame around every signed-in page: a top bar and the page itself. */
export function AppShell() {
  const { token, signOut } = useAuth();
  const [busy, setBusy] = useState(false);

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
          <Button
            variant="light"
            onClick={handleLogout}
            loading={busy}
            loadingLabel="Logging out…"
          >
            Log out
          </Button>
        </div>
      </header>
      <main className="shell__main" id="main">
        <Outlet />
      </main>
    </div>
  );
}
