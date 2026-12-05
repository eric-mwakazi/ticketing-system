import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  getUnreadCount,
  listNotifications,
  markRead,
  type AppNotification,
} from "../api/notifications";
import { useAuth } from "../auth/AuthContext";
import { usePolling } from "../hooks/usePolling";
import { timeAgo } from "../lib/dates";

const CHECK_EVERY_MS = 30_000;

type Panel =
  | { state: "closed" }
  | { state: "loading" }
  | { state: "error" }
  | { state: "ready"; items: AppNotification[] };

/**
 * The bell in the top bar. Its badge is refreshed every 30 seconds (and when
 * you return to the tab). Opening it loads the latest notifications; clicking
 * one marks it read and opens the ticket.
 */
export function NotificationBell() {
  const { token } = useAuth();
  const navigate = useNavigate();
  const panelId = useId();
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);

  const [unread, setUnread] = useState(0);
  const [panel, setPanel] = useState<Panel>({ state: "closed" });
  const open = panel.state !== "closed";

  const refreshCount = useCallback(() => {
    if (!token) return;
    getUnreadCount(token)
      .then(setUnread)
      .catch(() => {
        // A failed check is not worth interrupting anyone; try again later.
      });
  }, [token]);

  usePolling(refreshCount, CHECK_EVERY_MS, Boolean(token));

  function load() {
    if (!token) return;
    listNotifications(token)
      .then((list) => {
        setPanel({ state: "ready", items: list.notifications });
        setUnread(list.unread);
      })
      .catch(() => setPanel({ state: "error" }));
  }

  function toggle() {
    if (open) {
      setPanel({ state: "closed" });
      return;
    }
    setPanel({ state: "loading" });
    load();
  }

  // Close with Escape (and give focus back to the bell) or by clicking away.
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setPanel({ state: "closed" });
        button.current?.focus();
      }
    };
    const onClick = (event: MouseEvent) => {
      if (root.current && !root.current.contains(event.target as Node)) {
        setPanel({ state: "closed" });
      }
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onClick);
    };
  }, [open]);

  function openNotification(item: AppNotification) {
    setPanel({ state: "closed" });
    if (!item.read && token) {
      setUnread((count) => Math.max(0, count - 1)); // update right away
      markRead(token, { ids: [item.id] })
        .then(setUnread)
        .catch(refreshCount);
    }
    navigate(`/tickets/${item.ticket_id}`);
  }

  function markAllRead() {
    if (!token) return;
    markRead(token, { all: true })
      .then((left) => {
        setUnread(left);
        setPanel((current) =>
          current.state === "ready"
            ? {
                state: "ready",
                items: current.items.map((i) => ({ ...i, read: true })),
              }
            : current,
        );
      })
      .catch(refreshCount);
  }

  const badge = unread > 99 ? "99+" : String(unread);

  return (
    <div className="bell" ref={root}>
      <button
        ref={button}
        type="button"
        className="bell__button"
        onClick={toggle}
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={
          unread > 0 ? `Notifications, ${unread} unread` : "Notifications"
        }
      >
        <svg
          className="bell__icon"
          viewBox="0 0 24 24"
          aria-hidden="true"
          focusable="false"
        >
          <path
            d="M12 3a6 6 0 0 0-6 6v3.2c0 .5-.2 1-.5 1.4L4 15.5V17h16v-1.5l-1.5-1.9c-.3-.4-.5-.9-.5-1.4V9a6 6 0 0 0-6-6Zm0 18a2.5 2.5 0 0 0 2.4-2h-4.8A2.5 2.5 0 0 0 12 21Z"
            fill="currentColor"
          />
        </svg>
        {unread > 0 && (
          <span className="bell__badge" aria-hidden="true">
            {badge}
          </span>
        )}
      </button>

      {open && (
        <section
          id={panelId}
          className="bell__panel"
          aria-label="Notifications"
        >
          <header className="bell__header">
            <h2 className="bell__title">Notifications</h2>
            {unread > 0 && (
              <button
                type="button"
                className="bell__link"
                onClick={markAllRead}
              >
                Mark all read
              </button>
            )}
          </header>

          {panel.state === "loading" && (
            <p className="bell__empty" role="status">
              Loading…
            </p>
          )}
          {panel.state === "error" && (
            <p className="bell__empty" role="alert">
              We couldn't load your notifications.{" "}
              <button type="button" className="bell__link" onClick={load}>
                Try again
              </button>
            </p>
          )}
          {panel.state === "ready" && panel.items.length === 0 && (
            <p className="bell__empty">You're all caught up.</p>
          )}
          {panel.state === "ready" && panel.items.length > 0 && (
            <ul className="bell__list">
              {panel.items.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    className={`bell__item${item.read ? "" : " bell__item--unread"}`}
                    onClick={() => openNotification(item)}
                  >
                    <span className="bell__dot" aria-hidden="true" />
                    <span className="bell__text">
                      {!item.read && <span className="sr-only">Unread: </span>}
                      {item.message}
                      <span className="bell__time">
                        {timeAgo(item.created_at)}
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {/* Read out by screen readers when the count changes. */}
      <span className="sr-only" role="status">
        {unread > 0 ? `${unread} unread notifications` : ""}
      </span>
    </div>
  );
}
