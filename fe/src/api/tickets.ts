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

export interface HistoryItem {
  from_status: TicketStatus | null;
  to_status: TicketStatus;
  changed_by_id: number;
  changed_at: string;
}

/** One ticket with its status history. */
export interface TicketDetail extends Ticket {
  history: HistoryItem[];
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
  /** Hand the ticket straight to this person. Leave out to let an admin choose. */
  assigned_to_id?: number;
}

/**
 * The tickets this person created or is assigned (admins get every ticket).
 * 200 is the most the backend returns in one go.
 */
export function listTickets(
  token: string,
  options: {
    status?: TicketStatus;
    limit?: number;
    teamId?: number;
    assignedToId?: number;
    createdById?: number;
  } = {},
): Promise<TicketList> {
  const params = new URLSearchParams({ limit: String(options.limit ?? 200) });
  if (options.status) params.set("status", options.status);
  if (options.teamId) params.set("team_id", String(options.teamId));
  if (options.assignedToId) {
    params.set("assigned_to_id", String(options.assignedToId));
  }
  if (options.createdById) {
    params.set("created_by_id", String(options.createdById));
  }
  return request<TicketList>(`/api/tickets?${params}`, { token });
}

/** How many tickets are waiting to be assigned (an admin sees all of them). */
export async function countPending(token: string): Promise<number> {
  const list = await listTickets(token, { status: "pending", limit: 1 });
  return list.total;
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

export function getTicket(token: string, id: number): Promise<TicketDetail> {
  return request<TicketDetail>(`/api/tickets/${id}`, { token });
}

export function assignTicket(
  token: string,
  id: number,
  teamId: number,
  assignedToId: number,
): Promise<TicketDetail> {
  return request<TicketDetail>(`/api/tickets/${id}/assignment`, {
    method: "PATCH",
    body: { team_id: teamId, assigned_to_id: assignedToId },
    token,
  });
}

export function setTicketStatus(
  token: string,
  id: number,
  status: TicketStatus,
): Promise<TicketDetail> {
  return request<TicketDetail>(`/api/tickets/${id}/status`, {
    method: "PATCH",
    body: { status },
    token,
  });
}

/**
 * Replace a ticket's files. Send the whole list you want to end up with:
 * leave one out to remove it. New files must be the creator's own uploads.
 */
export function setTicketAttachments(
  token: string,
  id: number,
  attachments: string[],
): Promise<TicketDetail> {
  return request<TicketDetail>(`/api/tickets/${id}`, {
    method: "PATCH",
    body: { attachments },
    token,
  });
}
