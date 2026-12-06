import { ApiError, NETWORK_ERROR_MESSAGE, request } from "./client";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export interface AlertEvent {
  id: number;
  fingerprint: string;
  status: "firing" | "resolved";
  name: string;
  severity: string;
  summary: string;
  description: string;
  labels: Record<string, string>;
  starts_at: string | null;
  ends_at: string | null;
  received_at: string;
}

export type KeyState = "active" | "expired" | "revoked";

export interface AlertApiKey {
  id: number;
  name: string;
  prefix: string;
  state: KeyState;
  created_at: string;
  expires_at: string;
  last_used_at: string | null;
}

export type KeyLifetime = "day" | "week" | "month" | "custom";

export async function listAlerts(
  token: string,
  limit = 50,
): Promise<AlertEvent[]> {
  const data = await request<{ alerts: AlertEvent[] }>(
    `/api/alerts?limit=${limit}`,
    { token },
  );
  return data.alerts;
}

export async function listApiKeys(token: string): Promise<AlertApiKey[]> {
  const data = await request<{ keys: AlertApiKey[] }>("/api/alerts/keys", {
    token,
  });
  return data.keys;
}

/** The returned `key` is shown once; the server keeps only a hash. */
export function createApiKey(
  token: string,
  body: { name: string; expires_in: KeyLifetime; expires_at?: string },
): Promise<AlertApiKey & { key: string }> {
  return request("/api/alerts/keys", { method: "POST", body, token });
}

export function revokeApiKey(token: string, id: number): Promise<AlertApiKey> {
  return request(`/api/alerts/keys/${id}`, { method: "DELETE", token });
}

/**
 * Splits a Server-Sent Events text stream into events. Needs `fetch` rather
 * than EventSource because the login token travels in a header.
 */
export function parseSse(buffer: string): {
  events: { event: string; data: string }[];
  rest: string;
} {
  const events: { event: string; data: string }[] = [];
  const blocks = buffer.split("\n\n");
  const rest = blocks.pop() ?? "";
  for (const block of blocks) {
    let event = "message";
    const data: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
    }
    if (data.length > 0) events.push({ event, data: data.join("\n") });
  }
  return { events, rest };
}

/**
 * Streams new alerts (ids above `after`) until `signal` aborts or the
 * connection ends. Throws when it cannot connect or the server says no.
 */
export async function streamAlerts(
  token: string,
  after: number,
  onAlert: (alert: AlertEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  let response: Response;
  try {
    response = await fetch(`${BASE_URL}/api/alerts/stream?after=${after}`, {
      headers: { Accept: "text/event-stream", skey: token },
      signal,
    });
  } catch {
    if (signal.aborted) return;
    throw new ApiError(0, NETWORK_ERROR_MESSAGE, {});
  }
  if (!response.ok || !response.body) {
    throw new ApiError(response.status, "Could not open the live alert feed.");
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
      const parsed = parseSse(buffer);
      buffer = parsed.rest;
      for (const item of parsed.events) {
        if (item.event === "alert")
          onAlert(JSON.parse(item.data) as AlertEvent);
      }
    }
  } catch {
    if (!signal.aborted) throw new ApiError(0, NETWORK_ERROR_MESSAGE, {});
  }
}
