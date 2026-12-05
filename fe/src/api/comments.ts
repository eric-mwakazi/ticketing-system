import { request } from "./client";

export interface Comment {
  id: number;
  ticket_id: number;
  author: { id: number; name: string };
  body: string;
  created_at: string;
  updated_at: string;
}

const base = (ticketId: number) => `/api/tickets/${ticketId}/comments`;

export async function listComments(
  token: string,
  ticketId: number,
): Promise<Comment[]> {
  const data = await request<{ comments: Comment[] }>(
    `${base(ticketId)}?limit=200`,
    { token },
  );
  return data.comments;
}

export function addComment(
  token: string,
  ticketId: number,
  body: string,
): Promise<Comment> {
  return request<Comment>(base(ticketId), {
    method: "POST",
    body: { body },
    token,
  });
}

export function updateComment(
  token: string,
  ticketId: number,
  commentId: number,
  body: string,
): Promise<Comment> {
  return request<Comment>(`${base(ticketId)}/${commentId}`, {
    method: "PATCH",
    body: { body },
    token,
  });
}

export function deleteComment(
  token: string,
  ticketId: number,
  commentId: number,
): Promise<void> {
  return request<void>(`${base(ticketId)}/${commentId}`, {
    method: "DELETE",
    token,
  });
}
