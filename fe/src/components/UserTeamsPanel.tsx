import { useState } from "react";
import { addToTeam, removeFromTeam } from "../api/admin";
import { ApiError } from "../api/client";
import type { DirectoryTeam, DirectoryUser } from "../api/directory";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { SelectField } from "./SelectField";

const MAX_TEAMS = 4;

interface UserTeamsPanelProps {
  user: DirectoryUser;
  /** The active teams someone can be added to. */
  activeTeams: DirectoryTeam[];
  /** Called after a change, so the page can reload its data. */
  onChanged: () => void;
}

/** One person's teams: remove one, or add another (at most four). */
export function UserTeamsPanel({
  user,
  activeTeams,
  onChanged,
}: UserTeamsPanelProps) {
  const { token } = useAuth();
  const [choice, setChoice] = useState<number | "">("");
  const [busy, setBusy] = useState<number | "add" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const addable = activeTeams.filter(
    (team) => !user.teams.some((t) => t.id === team.id),
  );
  const full = user.teams.length >= MAX_TEAMS;

  async function run(key: number | "add", action: () => Promise<void>) {
    setError(null);
    setBusy(key);
    try {
      await action();
      onChanged();
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : "Something went wrong. Try again.",
      );
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="admin-box">
      {error && <Alert kind="error">{error}</Alert>}

      {user.teams.length === 0 ? (
        <p>{user.name} isn't in any team yet.</p>
      ) : (
        <ul className="members">
          {user.teams.map((team) => (
            <li key={team.id} className="member">
              <span>
                <span className="ticket__team">{team.name}</span>
                {team.status !== "active" && (
                  <span className="field__hint"> (inactive team)</span>
                )}
              </span>
              <Button
                variant="outline"
                loading={busy === team.id}
                loadingLabel="Removing…"
                disabled={busy !== null}
                onClick={() =>
                  token &&
                  run(team.id, () => removeFromTeam(token, user.id, team.id))
                }
              >
                Remove
                <span className="sr-only">
                  {" "}
                  {user.name} from {team.name}
                </span>
              </Button>
            </li>
          ))}
        </ul>
      )}

      {full ? (
        <p className="field__hint">
          {user.name} is in {MAX_TEAMS} teams, the most allowed. Remove one to
          add another.
        </p>
      ) : addable.length === 0 ? (
        <p className="field__hint">There are no other active teams to add.</p>
      ) : (
        <div className="member-add">
          <SelectField
            label={`Add ${user.name} to a team`}
            placeholder="Choose a team"
            value={choice}
            options={addable.map((t) => ({ value: t.id, label: t.name }))}
            onChange={(event) =>
              setChoice(
                event.target.value === "" ? "" : Number(event.target.value),
              )
            }
          />
          <Button
            loading={busy === "add"}
            loadingLabel="Adding…"
            disabled={choice === "" || busy !== null}
            onClick={() =>
              token &&
              choice !== "" &&
              run("add", async () => {
                await addToTeam(token, user.id, choice);
                setChoice("");
              })
            }
          >
            Add to team
          </Button>
        </div>
      )}
    </div>
  );
}
