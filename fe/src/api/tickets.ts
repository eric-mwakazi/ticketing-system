import { request } from "./client";

export type TicketStatus =
  "pending" | "todo" | "in_progress" | "in_review" | "closed";

export interface Person {
  id: number;
  name: string;
}

export interface Ticket {
  id: number;
  title: string;
  description: string;
  status: TicketStatus;
  created_by: Person | null;
  assigned_to: Person | null;
  team: { id: number; name: string; status: string } | null;
  attachments: string[];
  created_at: string;
  updated_at: string;
  closed_at: string | null;
}

export interface TicketList {
  total: number;
  limit: number;
  offset: number;
  tickets: Ticket[];
}

export interface NewTicket {
  title: string;
  description: string;
  /** Object URLs returned by the file upload. */
  attachments: string[];
}

/**
 * The tickets this person created or is assigned (admins get every ticket).
 * 200 is the most the backend returns in one go.
 */
export function listTickets(token: string, limit = 200): Promise<TicketList> {
  return request<TicketList>(`/api/tickets?limit=${limit}`, { token });
}

export function createTicket(
  token: string,
  ticket: NewTicket,
): Promise<Ticket> {
  return request<Ticket>("/api/tickets", {
    method: "POST",
    body: ticket,
    token,
  });
}
