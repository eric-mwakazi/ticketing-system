import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError } from "../api/client";
import { listTickets, type Ticket } from "../api/tickets";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { AssignForm } from "../components/AssignForm";
import { Button } from "../components/Button";
import { usePolling } from "../hooks/usePolling";
import { formatDate } from "../lib/dates";

const REFRESH_MS = 30_000;

type Load =
  | { state: "loading" }
  | { state: "error"; message: string }
  | { state: "ready"; tickets: Ticket[] };

function excerpt(text: string, max = 200): string {
  const flat = text.replace(/\s+/g, " ").trim();
  return flat.length > max ? `${flat.slice(0, max).trimEnd()}…` : flat;
}

/**
 * Admin only: tickets nobody has taken yet, oldest first, each with the form
 * to hand it to a team and a person.
 */
export function PendingPage() {
  const { token } = useAuth();
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [assigningId, setAssigningId] = useState<number | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const refresh = useCallback(() => {
    if (!token) return;
    listTickets(token, { status: "pending" })
      .then((list) =>
        setLoad({
          state: "ready",
          tickets: [...list.tickets].sort((a, b) => a.id - b.id), // oldest first
        }),
      )
      .catch((error: unknown) =>
        // Keep showing what we have if a refresh fails; only the first load
        // needs an error screen.
        setLoad((current) =>
          current.state === "ready"
            ? current
            : {
                state: "error",
                message:
                  error instanceof ApiError
                    ? error.message
                    : "Something went wrong. Please try again.",
              },
        ),
      );
  }, [token]);

  // New pending tickets show up on their own while the page is open.
  usePolling(refresh, REFRESH_MS, Boolean(token));

  const tickets = load.state === "ready" ? load.tickets : [];

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <h1 className="page__title">Pending tickets</h1>
          <p className="page__lede">
            {load.state === "ready"
              ? tickets.length === 0
                ? "Nothing is waiting for you."
                : `${tickets.length} waiting to be assigned, oldest first.`
              : "Tickets waiting to be assigned to a team and a person."}
          </p>
        </div>
      </div>

      {notice && <Alert kind="success">{notice}</Alert>}

      {load.state === "loading" && (
        <p className="state" role="status">
          <span className="spinner spinner--dark" aria-hidden="true" />
          Loading pending tickets…
        </p>
      )}

      {load.state === "error" && (
        <div className="state state--box">
          <Alert kind="error">{load.message}</Alert>
          <Button
            variant="outline"
            onClick={() => {
              setLoad({ state: "loading" });
              refresh();
            }}
          >
            Try again
          </Button>
        </div>
      )}

      {load.state === "ready" && tickets.length === 0 && (
        <div className="state state--box">
          <h2 className="state__title">All caught up</h2>
          <p>New tickets will appear here as people raise them.</p>
        </div>
      )}

      {tickets.length > 0 && (
        <ul className="tickets tickets--single">
          {tickets.map((ticket) => {
            const open = assigningId === ticket.id;
            const files = ticket.attachments.length;
            return (
              <li key={ticket.id} className="ticket ticket--pending">
                <div className="ticket__top">
                  <h2 className="ticket__title">
                    <Link to={`/tickets/${ticket.id}`} className="ticket__link">
                      {ticket.title}
                    </Link>
                  </h2>
                </div>
                <p className="ticket__excerpt">{excerpt(ticket.description)}</p>
                <dl className="ticket__meta">
                  <div>
                    <dt className="sr-only">Ticket number</dt>
                    <dd>#{ticket.id}</dd>
                  </div>
                  <div>
                    <dt className="sr-only">Raised by</dt>
                    <dd>Raised by {ticket.created_by?.name ?? "someone"}</dd>
                  </div>
                  <div>
                    <dt className="sr-only">Created</dt>
                    <dd>{formatDate(ticket.created_at)}</dd>
                  </div>
                  {files > 0 && (
                    <div>
                      <dt className="sr-only">Attachments</dt>
                      <dd>
                        {files} {files === 1 ? "file" : "files"}
                      </dd>
                    </div>
                  )}
                </dl>

                <div className="ticket__actions">
                  <Button
                    variant={open ? "outline" : "primary"}
                    aria-expanded={open}
                    onClick={() => setAssigningId(open ? null : ticket.id)}
                  >
                    {open ? "Cancel" : "Assign"}
                    <span className="sr-only"> ticket #{ticket.id}</span>
                  </Button>
                </div>

                {open && (
                  <div className="admin-box">
                    <AssignForm
                      ticket={ticket}
                      onAssigned={(updated) => {
                        setAssigningId(null);
                        setNotice(
                          `Ticket #${updated.id} assigned to ${updated.assigned_to?.name ?? "the chosen person"} (${updated.team?.name ?? "team"}).`,
                        );
                        setLoad((current) =>
                          current.state === "ready"
                            ? {
                                state: "ready",
                                tickets: current.tickets.filter(
                                  (t) => t.id !== updated.id,
                                ),
                              }
                            : current,
                        );
                      }}
                    />
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
