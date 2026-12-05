import type { TicketStatus } from "../api/tickets";

/** How each ticket status is written for people. */
export const STATUS_LABELS: Record<TicketStatus, string> = {
  pending: "Pending",
  todo: "To do",
  in_progress: "In progress",
  in_review: "In review",
  closed: "Closed",
};
