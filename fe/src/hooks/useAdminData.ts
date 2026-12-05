import { useCallback, useEffect, useState } from "react";
import {
  listAllTeams,
  listAllUsers,
  listRoles,
  type RoleOption,
} from "../api/admin";
import { ApiError } from "../api/client";
import type { DirectoryTeam, DirectoryUser } from "../api/directory";
import { useAuth } from "../auth/AuthContext";

export type AdminData =
  | { state: "loading" }
  | { state: "error"; message: string }
  | {
      state: "ready";
      teams: DirectoryTeam[];
      users: DirectoryUser[];
      /** How many people exist in total (the page shows at most 200). */
      totalUsers: number;
      roles: RoleOption[];
    };

/**
 * Loads the teams, people and roles the admin pages need. `reload` fetches
 * them again in the background (the page keeps showing what it has), and
 * `retry` is for the error screen.
 */
export function useAdminData() {
  const { token } = useAuth();
  const [data, setData] = useState<AdminData>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    Promise.all([listAllTeams(token), listAllUsers(token), listRoles(token)])
      .then(([teams, people, roles]) => {
        if (!cancelled) {
          setData({
            state: "ready",
            teams,
            users: people.users,
            totalUsers: people.total,
            roles,
          });
        }
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        // A failed refresh should not wipe a page that is already showing.
        setData((current) =>
          current.state === "ready"
            ? current
            : {
                state: "error",
                message:
                  error instanceof ApiError
                    ? error.message
                    : "Something went wrong. Please try again.",
              },
        );
      });
    return () => {
      cancelled = true;
    };
  }, [token, attempt]);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  const retry = useCallback(() => {
    setData({ state: "loading" });
    setAttempt((n) => n + 1);
  }, []);

  return { data, reload, retry };
}
