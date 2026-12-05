import { request } from "./client";

export type NotificationType =
  | "new_ticket"
  | "assigned"
  | "assigned_to_you"
  | "status_changed"
  | "comment"
  | "closed";

export interface AppNotification {
  id: number;
  type: NotificationType;
  message: string;
  ticket_id: number;
  actor: { id: number; name: string } | null;
  created_at: string;
  read: boolean;
}

export interface NotificationList {
  total: number;
  unread: number;
  notifications: AppNotification[];
}

/** Cheap enough to ask every half minute, for the bell's badge. */
export async function getUnreadCount(token: string): Promise<number> {
  const data = await request<{ unread: number }>(
    "/api/notifications/unread-count",
    { token },
  );
  return data.unread;
}

export function listNotifications(
  token: string,
  limit = 15,
): Promise<NotificationList> {
  return request<NotificationList>(`/api/notifications?limit=${limit}`, {
    token,
  });
}

/** Marks some (`ids`) or all notifications read; returns what is still unread. */
export async function markRead(
  token: string,
  which: { ids: number[] } | { all: true },
): Promise<number> {
  const data = await request<{ unread: number }>("/api/notifications/read", {
    method: "POST",
    body: which,
    token,
  });
  return data.unread;
}
