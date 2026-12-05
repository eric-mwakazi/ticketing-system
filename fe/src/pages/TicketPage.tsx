import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getFileLink } from "../api/files";
import { ApiError } from "../api/client";
import {
  getTicket,
  setTicketStatus,
  type TicketDetail,
  type TicketStatus,
} from "../api/tickets";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { AssignForm } from "../components/AssignForm";
import { Button } from "../components/Button";
import { CommentsSection } from "../components/CommentsSection";
import { StatusBadge } from "../components/StatusBadge";
import { formatDate, formatDateTime } from "../lib/dates";
import { openInNewTab } from "../lib/openFile";
import { STATUS_LABELS, availableMoves, canClose } from "../lib/ticketActions";

type Load =
  | { state: "loading" }
  | { state: "missing" }
  | { state: "error"; message: string }
  | { state: "ready"; ticket: TicketDetail };

function messageOf(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Something went wrong. Please try again.";
}

function fileLabel(url: string, index: number): string {
  const extension = url.split("?")[0]?.split(".").pop()?.toUpperCase();
  return `Attachment ${index + 1}${extension && extension.length <= 5 ? ` · ${extension}` : ""}`;
}

/** One ticket: details, files, what you can do next, and the conversation. */
export function TicketPage() {
  const { id } = useParams();
  const ticketId = Number(id);
  const { token, me, isAdmin } = useAuth();

  const [load, setLoad] = useState<Load>(
    Number.isInteger(ticketId) ? { state: "loading" } : { state: "missing" },
  );
  const [attempt, setAttempt] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [working, setWorking] = useState<TicketStatus | "close" | null>(null);
  const [confirmClose, setConfirmClose] = useState(false);
  const [openingFile, setOpeningFile] = useState<number | null>(null);

  useEffect(() => {
    if (!token || !Number.isInteger(ticketId)) return;
    let cancelled = false;
    getTicket(token, ticketId)
      .then((ticket) => {
        if (!cancelled) setLoad({ state: "ready", ticket });
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        if (error instanceof ApiError && error.status === 404) {
          setLoad({ state: "missing" });
        } else {
          setLoad({ state: "error", message: messageOf(error) });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token, ticketId, attempt]);

  if (load.state === "loading") {
    return (
      <div className="page">
        <p className="state" role="status">
          <span className="spinner spinner--dark" aria-hidden="true" />
          Loading the ticket…
        </p>
      </div>
    );
  }

  if (load.state === "missing") {
    return (
      <div className="page">
        <div className="state state--box">
          <h1 className="state__title">We couldn't find that ticket</h1>
          <p>
            It may not exist, or it may belong to someone else. Only the person
            who raised a ticket, the person it is assigned to and admins can see
            it.
          </p>
          <Link to="/" className="btn btn--primary">
            Back to my tickets
          </Link>
        </div>
      </div>
    );
  }

  if (load.state === "error") {
    return (
      <div className="page">
        <div className="state state--box">
          <Alert kind="error">{load.message}</Alert>
          <Button
            variant="outline"
            onClick={() => {
              setLoad({ state: "loading" });
              setAttempt((n) => n + 1);
            }}
          >
            Try again
          </Button>
        </div>
      </div>
    );
  }

  const { ticket } = load;
  const who = {
    isCreator: ticket.created_by?.id === me?.id,
    isAssignee: ticket.assigned_to?.id === me?.id,
    isAdmin,
  };
  const closed = ticket.status === "closed";
  const moves = availableMoves(ticket.status, who);
  const mayClose = canClose(ticket.status, who);

  async function move(to: TicketStatus, key: TicketStatus | "close") {
    if (!token) return;
    setActionError(null);
    setNotice(null);
    setWorking(key);
    try {
      const updated = await setTicketStatus(token, ticket.id, to);
      setLoad({ state: "ready", ticket: updated });
      setConfirmClose(false);
      setNotice(
        to === "closed"
          ? "The ticket is closed."
          : `Moved to ${STATUS_LABELS[to]}.`,
      );
    } catch (error) {
      setActionError(messageOf(error));
    } finally {
      setWorking(null);
    }
  }

  async function openFile(url: string, index: number) {
    if (!token) return;
    setActionError(null);
    setOpeningFile(index);
    try {
      await openInNewTab(() => getFileLink(token, url));
    } catch (error) {
      setActionError(messageOf(error));
    } finally {
      setOpeningFile(null);
    }
  }

  return (
    <div className="page page--ticket">
      <p>
        <Link to="/" className="link">
          ← My tickets
        </Link>
      </p>

      <header className="ticket-head">
        <div className="ticket-head__top">
          <h1 className="page__title ticket-head__title">{ticket.title}</h1>
          <StatusBadge status={ticket.status} />
        </div>
        <dl className="ticket-head__meta">
          <div>
            <dt>Ticket</dt>
            <dd>#{ticket.id}</dd>
          </div>
          <div>
            <dt>Raised by</dt>
            <dd>
              {who.isCreator ? "You" : (ticket.created_by?.name ?? "Someone")}
            </dd>
          </div>
          <div>
            <dt>Created</dt>
            <dd>{formatDate(ticket.created_at)}</dd>
          </div>
          <div>
            <dt>Team</dt>
            <dd className="ticket__team">{ticket.team?.name ?? "Not yet"}</dd>
          </div>
          <div>
            <dt>Assigned to</dt>
            <dd>
              {ticket.assigned_to
                ? who.isAssignee
                  ? "You"
                  : ticket.assigned_to.name
                : "Not yet"}
            </dd>
          </div>
        </dl>
      </header>

      {notice && <Alert kind="success">{notice}</Alert>}
      {actionError && <Alert kind="error">{actionError}</Alert>}

      <section className="panel" aria-labelledby="details-heading">
        <h2 id="details-heading" className="panel__title">
          Details
        </h2>
        <p className="panel__text">{ticket.description}</p>

        {ticket.attachments.length > 0 && (
          <>
            <h3 className="panel__subtitle">Files</h3>
            <ul className="attachments">
              {ticket.attachments.map((url, index) => (
                <li key={url} className="attachment">
                  <span>{fileLabel(url, index)}</span>
                  <Button
                    variant="outline"
                    onClick={() => openFile(url, index)}
                    loading={openingFile === index}
                    loadingLabel="Opening…"
                  >
                    Open
                    <span className="sr-only"> {fileLabel(url, index)}</span>
                  </Button>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>

      <section className="panel" aria-labelledby="next-heading">
        <h2 id="next-heading" className="panel__title">
          What happens next
        </h2>

        {closed && (
          <p className="panel__text">
            This ticket was closed
            {ticket.closed_at ? ` on ${formatDate(ticket.closed_at)}` : ""}.
            Nothing more can be changed.
          </p>
        )}

        {ticket.status === "pending" && !isAdmin && (
          <p className="panel__text">
            Waiting for an admin to assign this ticket to a team and a person.
            You'll get a notification as soon as that happens.
          </p>
        )}

        {moves.length > 0 && (
          <div className="actions">
            {moves.map((m) => (
              <div key={m.label} className="actions__item">
                <Button
                  onClick={() => move(m.to, m.to)}
                  loading={working === m.to}
                  loadingLabel="Updating…"
                  disabled={working !== null}
                >
                  {m.label}
                </Button>
                <p className="field__hint">{m.hint}</p>
              </div>
            ))}
          </div>
        )}

        {mayClose && (
          <div className="actions">
            {confirmClose ? (
              <div className="confirm" role="group" aria-label="Confirm close">
                <p>
                  Close this ticket? It can't be reopened, and nobody can add to
                  the conversation afterwards.
                </p>
                <div className="actions__row">
                  <Button
                    onClick={() => move("closed", "close")}
                    loading={working === "close"}
                    loadingLabel="Closing…"
                  >
                    Yes, close it
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => setConfirmClose(false)}
                    disabled={working !== null}
                  >
                    Keep it open
                  </Button>
                </div>
              </div>
            ) : (
              <div className="actions__item">
                <Button
                  variant="outline"
                  onClick={() => setConfirmClose(true)}
                  disabled={working !== null}
                >
                  Close ticket
                </Button>
                <p className="field__hint">
                  Only the person who raised a ticket can close it.
                </p>
              </div>
            )}
          </div>
        )}

        {isAdmin && !closed && (
          <div className="admin-box">
            <h3 className="panel__subtitle">
              {ticket.assigned_to ? "Reassign" : "Assign this ticket"}
            </h3>
            <AssignForm
              key={`${ticket.team?.id}-${ticket.assigned_to?.id}`}
              ticket={ticket}
              onAssigned={(updated) => {
                setLoad({ state: "ready", ticket: updated });
                setNotice(
                  `Assigned to ${updated.assigned_to?.name ?? "the chosen person"}.`,
                );
              }}
            />
          </div>
        )}

        {!closed &&
          moves.length === 0 &&
          !mayClose &&
          !isAdmin &&
          ticket.status !== "pending" && (
            <p className="panel__text">
              {who.isAssignee
                ? "Nothing for you to do right now."
                : "The team is working on it. You'll be notified of changes."}
            </p>
          )}
      </section>

      <CommentsSection ticketId={ticket.id} closed={closed} />

      <details className="panel history">
        <summary className="panel__title history__summary">History</summary>
        <ol className="history__list">
          {ticket.history.map((item, index) => (
            <li key={index}>
              {item.from_status
                ? `${STATUS_LABELS[item.from_status]} → ${STATUS_LABELS[item.to_status]}`
                : `Created as ${STATUS_LABELS[item.to_status]}`}
              <span className="comment__time">
                {" · "}
                {formatDateTime(item.changed_at)}
              </span>
            </li>
          ))}
        </ol>
      </details>
    </div>
  );
}
