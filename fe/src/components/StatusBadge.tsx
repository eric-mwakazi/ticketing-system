import type { TicketStatus } from "../api/tickets";

const LABELS: Record<TicketStatus, string> = {
  pending: "Pending",
  todo: "To do",
  in_progress: "In progress",
  in_review: "In review",
  closed: "Closed",
};

/** The status as a coloured pill. The words carry the meaning, not the colour. */
export function StatusBadge({ status }: { status: TicketStatus }) {
  return (
    <span className={`badge badge--${status}`}>{LABELS[status] ?? status}</span>
  );
}
