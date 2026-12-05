import { useEffect, useId, useMemo, useState, type KeyboardEvent } from "react";
import { Link, useLocation } from "react-router-dom";
import { listTickets, type Ticket } from "../api/tickets";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { userIdFromToken } from "../auth/jwt";
import { AllTicketsPanel } from "../components/AllTicketsPanel";
import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { TicketCard } from "../components/TicketCard";

type View = "created" | "assigned" | "all";
type MyView = Exclude<View, "all">;
type Load =
  | { state: "loading" }
  | { state: "error"; message: string }
  | { state: "ready"; tickets: Ticket[]; total: number };

const MY_VIEWS: { id: View; label: string }[] = [
  { id: "created", label: "Created by me" },
  { id: "assigned", label: "Assigned to me" },
];
const ADMIN_VIEWS: { id: View; label: string }[] = [
  { id: "all", label: "All tickets" },
  ...MY_VIEWS,
];

const EMPTY_TEXT: Record<MyView, { title: string; body: string }> = {
  created: {
    title: "You haven't created any tickets yet",
    body: "Something not working? Raise a ticket and the team will pick it up.",
  },
  assigned: {
    title: "Nothing is assigned to you right now",
    body: "Tickets an admin assigns to you will show up here.",
  },
};

export function TicketsPage() {
  const { token, isAdmin } = useAuth();
  const myId = userIdFromToken(token);
  const notice = (useLocation().state as { notice?: string } | null)?.notice;
  const tabsId = useId();

  // Admins start on every ticket; everyone else on their own.
  const [chosen, setView] = useState<View | null>(null);
  const VIEWS = isAdmin ? ADMIN_VIEWS : MY_VIEWS;
  const view: View =
    chosen && VIEWS.some((v) => v.id === chosen)
      ? chosen
      : isAdmin
        ? "all"
        : "created";
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    listTickets(token)
      .then((list) => {
        if (!cancelled) {
          setLoad({
            state: "ready",
            tickets: list.tickets,
            total: list.total,
          });
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setLoad({
            state: "error",
            message:
              error instanceof ApiError
                ? error.message
                : "Something went wrong. Please try again.",
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token, reloadKey]);

  // The server returns everything I created or was assigned; sort it here.
  const groups = useMemo(() => {
    const tickets = load.state === "ready" ? load.tickets : [];
    return {
      created: tickets.filter((t) => t.created_by?.id === myId),
      assigned: tickets.filter((t) => t.assigned_to?.id === myId),
    } satisfies Record<MyView, Ticket[]>;
  }, [load, myId]);

  function retry() {
    setLoad({ state: "loading" });
    setReloadKey((key) => key + 1);
  }

  // Arrow keys move between tabs, as people expect from a tab list.
  function handleTabKeys(event: KeyboardEvent<HTMLButtonElement>) {
    const index = VIEWS.findIndex((v) => v.id === view);
    let next = index;
    if (event.key === "ArrowRight") next = (index + 1) % VIEWS.length;
    else if (event.key === "ArrowLeft")
      next = (index - 1 + VIEWS.length) % VIEWS.length;
    else return;
    event.preventDefault();
    const target = VIEWS[next];
    if (target) {
      setView(target.id);
      document.getElementById(`${tabsId}-tab-${target.id}`)?.focus();
    }
  }

  const visible = view === "all" ? [] : groups[view];

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <h1 className="page__title">{isAdmin ? "Tickets" : "My tickets"}</h1>
          <p className="page__lede">
            {isAdmin
              ? "Every ticket in the system. Filter by who it's assigned to, who raised it, team or status."
              : "Everything you've raised, and everything waiting on you."}
          </p>
        </div>
        <Link to="/tickets/new" className="btn btn--primary">
          New ticket
        </Link>
      </div>

      {notice && <Alert kind="success">{notice}</Alert>}

      <div className="tabs" role="tablist" aria-label="Ticket lists">
        {VIEWS.map(({ id, label }) => {
          const selected = view === id;
          return (
            <button
              key={id}
              id={`${tabsId}-tab-${id}`}
              type="button"
              role="tab"
              className="tabs__tab"
              aria-selected={selected}
              aria-controls={`${tabsId}-panel`}
              tabIndex={selected ? 0 : -1}
              onClick={() => setView(id)}
              onKeyDown={handleTabKeys}
            >
              {label}
              {load.state === "ready" && (
                <span className="tabs__count">
                  {id === "all" ? load.total : groups[id].length}
                </span>
              )}
            </button>
          );
        })}
      </div>

      <div
        id={`${tabsId}-panel`}
        role="tabpanel"
        aria-labelledby={`${tabsId}-tab-${view}`}
        className="page__panel"
      >
        {view === "all" && <AllTicketsPanel myId={myId} />}

        {view !== "all" && load.state === "loading" && (
          <p className="state" role="status">
            <span className="spinner spinner--dark" aria-hidden="true" />
            Loading your tickets…
          </p>
        )}

        {view !== "all" && load.state === "error" && (
          <div className="state state--box">
            <Alert kind="error">{load.message}</Alert>
            <Button variant="outline" onClick={retry}>
              Try again
            </Button>
          </div>
        )}

        {view !== "all" && load.state === "ready" && visible.length === 0 && (
          <div className="state state--box">
            <h2 className="state__title">{EMPTY_TEXT[view].title}</h2>
            <p>{EMPTY_TEXT[view].body}</p>
            {view === "created" && (
              <Link to="/tickets/new" className="btn btn--primary">
                Create your first ticket
              </Link>
            )}
          </div>
        )}

        {view !== "all" && load.state === "ready" && visible.length > 0 && (
          <ul className="tickets">
            {visible.map((ticket) => (
              <TicketCard key={ticket.id} ticket={ticket} view={view} />
            ))}
          </ul>
        )}

        {view !== "all" &&
          load.state === "ready" &&
          load.total > load.tickets.length && (
            <p className="field__hint page__note">
              Showing the newest {load.tickets.length} of {load.total} tickets.
            </p>
          )}
      </div>
    </div>
  );
}
