import type { TicketStatus } from "../api/tickets";
import { STATUS_LABELS } from "../lib/statuses";

/** The status as a coloured pill. The words carry the meaning, not the colour. */
export function StatusBadge({ status }: { status: TicketStatus }) {
  return (
    <span className={`badge badge--${status}`}>
      {STATUS_LABELS[status] ?? status}
    </span>
  );
}
