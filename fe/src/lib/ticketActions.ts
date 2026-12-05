import type { TicketStatus } from "../api/tickets";

/**
 * What a person may do with a ticket's status. This mirrors the backend's
 * rules (the server still enforces them) so the page only offers buttons that
 * will work.
 *
 *   pending --(admin assigns)--> todo --> in_progress --> in_review
 *   in_review --> in_progress (changes needed)
 *   any open status --> closed, by the person who created the ticket only
 */
export interface Move {
  to: TicketStatus;
  label: string;
  hint: string;
}

interface Who {
  isCreator: boolean;
  isAssignee: boolean;
  isAdmin: boolean;
}

export function availableMoves(status: TicketStatus, who: Who): Move[] {
  const moves: Move[] = [];
  const staff = who.isAssignee || who.isAdmin;

  if (status === "todo" && staff) {
    moves.push({
      to: "in_progress",
      label: "Start work",
      hint: "Let the person who raised it know you're on it.",
    });
  }
  if (status === "in_progress" && staff) {
    moves.push({
      to: "in_review",
      label: "Send for review",
      hint: "The person who raised it checks the result.",
    });
  }
  if (status === "in_review" && (staff || who.isCreator)) {
    moves.push({
      to: "in_progress",
      label: "Request changes",
      hint: "Send it back for more work.",
    });
  }
  return moves;
}

/** Only the creator can close, at any stage before it is closed. */
export function canClose(status: TicketStatus, who: Who): boolean {
  return status !== "closed" && who.isCreator;
}

export const STATUS_LABELS: Record<TicketStatus, string> = {
  pending: "Pending",
  todo: "To do",
  in_progress: "In progress",
  in_review: "In review",
  closed: "Closed",
};
