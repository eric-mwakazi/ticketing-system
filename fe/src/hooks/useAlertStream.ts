import { useEffect, useState } from "react";
import { listAlerts, streamAlerts, type AlertEvent } from "../api/alerts";

export type StreamState = "connecting" | "live" | "reconnecting" | "error";

const MAX_KEPT = 200;
const RETRY_MS = 5_000;

/**
 * The newest alerts, newest first, kept up to date from the server's live
 * stream. Loads what is stored, then follows from the last id seen, and
 * reconnects (without losing events) if the connection drops.
 */
export function useAlertStream(token: string | null) {
  const [alerts, setAlerts] = useState<AlertEvent[]>([]);
  const [state, setState] = useState<StreamState>("connecting");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    let lastId = 0;
    let timer: number | undefined;

    const add = (alert: AlertEvent) => {
      if (alert.id <= lastId) return;
      lastId = alert.id;
      setAlerts((current) => [alert, ...current].slice(0, MAX_KEPT));
    };

    async function run() {
      try {
        const stored = await listAlerts(token as string);
        if (controller.signal.aborted) return;
        setAlerts(stored);
        lastId = stored[0]?.id ?? 0;
        setError(null);
        setState("live");
        await streamAlerts(token as string, lastId, add, controller.signal);
        if (controller.signal.aborted) return;
        setState("reconnecting");
      } catch (e) {
        if (controller.signal.aborted) return;
        setError(e instanceof Error ? e.message : "Live feed stopped.");
        setState("error");
      }
      timer = window.setTimeout(() => {
        void run();
      }, RETRY_MS);
    }
    void run();

    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [token]);

  return { alerts, state, error };
}
