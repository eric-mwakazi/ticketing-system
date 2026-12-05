/**
 * Reads the user id (the token's `sub`) so the tickets page can tell "created
 * by me" from "assigned to me". The signature is not checked here, and does
 * not need to be: the server checks it on every request, and this value is
 * only used to sort what the server already allowed us to see.
 */
export function userIdFromToken(token: string | null): number | null {
  if (!token) return null;
  try {
    const payload = token.split(".")[1];
    if (!payload) return null;
    const json = atob(payload.replace(/-/g, "+").replace(/_/g, "/"));
    const sub = (JSON.parse(json) as { sub?: unknown }).sub;
    const id = Number(sub);
    return Number.isInteger(id) ? id : null;
  } catch {
    return null;
  }
}
