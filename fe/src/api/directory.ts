import { request } from "./client";

/** Teams and people an admin can pick from when assigning a ticket. */

export interface DirectoryTeam {
  id: number;
  name: string;
  description: string | null;
  status: string;
}

export interface DirectoryUser {
  id: number;
  name: string;
  email: string;
  role: string;
  /** "disabled" accounts cannot log in or be assigned tickets. */
  status?: "active" | "disabled";
  teams: DirectoryTeam[];
}

export interface Directory {
  teams: DirectoryTeam[];
  users: DirectoryUser[];
}

let cached: { token: string; at: number; value: Promise<Directory> } | null =
  null;

/** Forget the saved teams and people, after an admin changes either. */
export function clearDirectoryCache(): void {
  cached = null;
}
const CACHE_MS = 60_000;

/**
 * Loads the active teams and all users once a minute, so several assign forms
 * on one page share a single request. Admin only.
 */
export function loadDirectory(token: string): Promise<Directory> {
  const now = Date.now();
  if (cached && cached.token === token && now - cached.at < CACHE_MS) {
    return cached.value;
  }
  const value = Promise.all([
    request<DirectoryTeam[]>("/api/teams?status=active", { token }),
    request<{ users: DirectoryUser[] }>("/api/users?limit=200", { token }),
  ]).then(([teams, list]) => ({ teams, users: list.users }));
  cached = { token, at: now, value };
  // Do not keep a failed request around; the next try should ask again.
  value.catch(() => {
    if (cached?.value === value) cached = null;
  });
  return value;
}

/** Someone a new ticket can be handed to. No email: anyone may ask for this list. */
export interface Assignable {
  id: number;
  name: string;
  role: string;
}

/** Active people except you, admins first. Any signed-in user. */
export async function listAssignable(token: string): Promise<Assignable[]> {
  const data = await request<{ users: Assignable[] }>("/api/users/assignable", {
    token,
  });
  return data.users;
}
