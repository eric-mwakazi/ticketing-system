import { useState } from "react";
import { logout } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { Button } from "../components/Button";
import { Wordmark } from "../components/Wordmark";

/**
 * A placeholder for the signed-in area, so logging in has somewhere to land
 * and logging out can be tried. The real dashboard replaces this page.
 */
export function HomePage() {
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
    <main className="home">
      <div className="home__card">
        <Wordmark />
        <h1 className="auth__title">You're signed in</h1>
        <p className="auth__lede">
          Your tickets will appear here once the dashboard is built.
        </p>
        <Button
          variant="outline"
          onClick={handleLogout}
          loading={busy}
          loadingLabel="Logging out…"
        >
          Log out
        </Button>
      </div>
    </main>
  );
}
