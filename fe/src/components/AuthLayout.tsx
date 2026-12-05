import type { ReactNode } from "react";
import { Wordmark } from "./Wordmark";

interface AuthLayoutProps {
  eyebrow: string;
  title: string;
  subtitle: string;
  children: ReactNode;
  footer: ReactNode;
}

const POINTS = [
  "Raise a ticket in a minute and attach the files that explain it.",
  "Follow every step from pending to closed.",
  "Talk to the team handling it, right inside the ticket.",
];

/**
 * Shared frame for the login and signup pages: a brand panel on one side
 * (a slim band on phones) and the form card on the other.
 */
export function AuthLayout({
  eyebrow,
  title,
  subtitle,
  children,
  footer,
}: AuthLayoutProps) {
  return (
    <div className="auth">
      <a className="skip-link" href="#main">
        Skip to the form
      </a>

      <aside className="auth__brand">
        <div className="auth__brand-inner">
          <Wordmark />
          <p className="auth__tagline">Raise it. Track it. Get it solved.</p>
          <div className="auth__pitch">
            <p className="eyebrow">Support, simplified</p>
            <h2 className="auth__pitch-title">
              Raise it. Track it. Get it solved.
            </h2>
            <ul className="auth__points">
              {POINTS.map((point) => (
                <li key={point}>{point}</li>
              ))}
            </ul>
          </div>
          <p className="auth__legal">
            © {new Date().getFullYear()} Ticketing System
          </p>
        </div>
        <span className="auth__shape auth__shape--ring" aria-hidden="true" />
        <span className="auth__shape auth__shape--dot" aria-hidden="true" />
      </aside>

      <main className="auth__main" id="main">
        <div className="auth__card">
          <header className="auth__header">
            <p className="eyebrow">{eyebrow}</p>
            <h1 className="auth__title">{title}</h1>
            <p className="auth__lede">{subtitle}</p>
          </header>
          {children}
          <footer className="auth__footer">{footer}</footer>
        </div>
      </main>
    </div>
  );
}
