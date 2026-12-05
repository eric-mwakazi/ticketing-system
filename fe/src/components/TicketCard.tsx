import { Link } from "react-router-dom";
import type { Ticket } from "../api/tickets";
import { formatDate } from "../lib/dates";
import { StatusBadge } from "./StatusBadge";

interface TicketCardProps {
  ticket: Ticket;
  /**
   * "created": show who it is assigned to. "assigned": show who raised it.
   * "all": show both.
   */
  view: "created" | "assigned" | "all";
}

function excerpt(text: string, max = 140): string {
  const flat = text.replace(/\s+/g, " ").trim();
  return flat.length > max ? `${flat.slice(0, max).trimEnd()}…` : flat;
}

export function TicketCard({ ticket, view }: TicketCardProps) {
  const assignment = ticket.assigned_to
    ? `Assigned to ${ticket.assigned_to.name}`
    : ticket.status === "closed"
      ? "Closed before it was assigned"
      : "Waiting to be assigned";
  const raisedBy = `Raised by ${ticket.created_by?.name ?? "someone"}`;
  const people =
    view === "created"
      ? assignment
      : view === "assigned"
        ? raisedBy
        : `${raisedBy} · ${assignment}`;
  const files = ticket.attachments.length;

  return (
    <li className="ticket">
      <div className="ticket__top">
        <h3 className="ticket__title">
          <Link to={`/tickets/${ticket.id}`} className="ticket__link">
            {ticket.title}
          </Link>
        </h3>
        <StatusBadge status={ticket.status} />
      </div>
      <p className="ticket__excerpt">{excerpt(ticket.description)}</p>
      <dl className="ticket__meta">
        <div>
          <dt className="sr-only">Ticket number</dt>
          <dd>#{ticket.id}</dd>
        </div>
        <div>
          <dt className="sr-only">Created</dt>
          <dd>{formatDate(ticket.created_at)}</dd>
        </div>
        {ticket.team && (
          <div>
            <dt className="sr-only">Team</dt>
            <dd className="ticket__team">{ticket.team.name}</dd>
          </div>
        )}
        {files > 0 && (
          <div>
            <dt className="sr-only">Attachments</dt>
            <dd>
              {files} {files === 1 ? "file" : "files"}
            </dd>
          </div>
        )}
        <div>
          <dt className="sr-only">People</dt>
          <dd>{people}</dd>
        </div>
      </dl>
    </li>
  );
}
