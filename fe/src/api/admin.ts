import { request } from "./client";
import {
  clearDirectoryCache,
  type DirectoryTeam,
  type DirectoryUser,
} from "./directory";

/** Admin-only calls for managing people, teams and who is in which team. */

export interface RoleOption {
  id: number;
  name: string;
  description: string | null;
  is_system: boolean;
  status: string;
}

export interface NewPerson {
  name: string;
  email: string;
  password: string;
  role: string;
  team_ids: number[];
}

export interface TeamChanges {
  name?: string;
  description?: string | null;
  status?: "active" | "inactive";
}

/** The roles an admin can give someone (the active ones). */
export function listRoles(token: string): Promise<RoleOption[]> {
  return request<RoleOption[]>("/api/roles", { token });
}

/** Every team, including inactive ones. */
export function listAllTeams(token: string): Promise<DirectoryTeam[]> {
  return request<DirectoryTeam[]>("/api/teams", { token });
}

/** Up to 200 people, oldest first, with the teams each one is in. */
export async function listAllUsers(
  token: string,
): Promise<{ users: DirectoryUser[]; total: number }> {
  const data = await request<{ users: DirectoryUser[]; total: number }>(
    "/api/users?limit=200",
    { token },
  );
  return { users: data.users, total: data.total };
}

// Anything that changes teams or who is in them also drops the saved copy the
// Assign form uses, so it shows the change straight away.

export async function createTeam(
  token: string,
  team: { name: string; description?: string },
): Promise<DirectoryTeam> {
  const created = await request<DirectoryTeam>("/api/teams", {
    method: "POST",
    body: team,
    token,
  });
  clearDirectoryCache();
  return created;
}

export async function updateTeam(
  token: string,
  id: number,
  changes: TeamChanges,
): Promise<DirectoryTeam> {
  const updated = await request<DirectoryTeam>(`/api/teams/${id}`, {
    method: "PATCH",
    body: changes,
    token,
  });
  clearDirectoryCache();
  return updated;
}

export async function createPerson(
  token: string,
  person: NewPerson,
): Promise<DirectoryUser> {
  const created = await request<DirectoryUser>("/api/users", {
    method: "POST",
    body: person,
    token,
  });
  clearDirectoryCache();
  return created;
}

export async function addToTeam(
  token: string,
  userId: number,
  teamId: number,
): Promise<void> {
  await request<unknown>(`/api/users/${userId}/teams`, {
    method: "POST",
    body: { team_ids: [teamId] },
    token,
  });
  clearDirectoryCache();
}

export async function removeFromTeam(
  token: string,
  userId: number,
  teamId: number,
): Promise<void> {
  await request<unknown>(`/api/users/${userId}/teams/${teamId}`, {
    method: "DELETE",
    token,
  });
  clearDirectoryCache();
}
