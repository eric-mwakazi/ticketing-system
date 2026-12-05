/**
 * A tiny "something about tickets changed" signal, so the top bar can refresh
 * its Pending count right after an admin assigns a ticket instead of waiting
 * for the next check.
 */
const EVENT = "tickets:changed";

export function announceTicketsChanged(): void {
  window.dispatchEvent(new Event(EVENT));
}

export function onTicketsChanged(listener: () => void): () => void {
  window.addEventListener(EVENT, listener);
  return () => window.removeEventListener(EVENT, listener);
}
