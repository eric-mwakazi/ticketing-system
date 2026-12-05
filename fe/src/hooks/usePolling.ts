import { useEffect, useRef } from "react";

/**
 * Runs `callback` now, then every `intervalMs` while the tab is visible, and
 * once more whenever the tab comes back into view. Pauses when hidden so a
 * forgotten background tab does not keep asking the server.
 */
export function usePolling(
  callback: () => void,
  intervalMs: number,
  enabled = true,
) {
  const latest = useRef(callback);
  useEffect(() => {
    latest.current = callback;
  });

  useEffect(() => {
    if (!enabled) return;
    const run = () => {
      if (document.visibilityState === "visible") latest.current();
    };
    run();
    const id = window.setInterval(run, intervalMs);
    document.addEventListener("visibilitychange", run);
    return () => {
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", run);
    };
  }, [intervalMs, enabled]);
}
