import { useState } from "react";
import { addToTeam, removeFromTeam } from "../api/admin";
import { ApiError } from "../api/client";
import type { DirectoryTeam, DirectoryUser } from "../api/directory";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { SelectField } from "./SelectField";

const MAX_TEAMS = 4;

interface TeamMembersPanelProps {
  team: DirectoryTeam;
  /** Everyone, so the panel can pick out the members and the others. */
  users: DirectoryUser[];
  onChanged: () => void;
}

/** One team's members: remove someone, or add a person who is not in it yet. */
export function TeamMembersPanel({
  team,
  users,
  onChanged,
}: TeamMembersPanelProps) {
  const { token } = useAuth();
  const [choice, setChoice] = useState<number | "">("");
  const [busy, setBusy] = useState<number | "add" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isMember = (u: DirectoryUser) => u.teams.some((t) => t.id === team.id);
  const members = users.filter(isMember);
  const others = users.filter((u) => !isMember(u));
  const active = team.status === "active";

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

      {members.length === 0 ? (
        <p>Nobody is in this team yet.</p>
      ) : (
        <ul className="members">
          {members.map((user) => (
            <li key={user.id} className="member">
              <span>
                {user.name} <span className="field__hint">({user.email})</span>
              </span>
              <Button
                variant="outline"
                loading={busy === user.id}
                loadingLabel="Removing…"
                disabled={busy !== null}
                onClick={() =>
                  token &&
                  run(user.id, () => removeFromTeam(token, user.id, team.id))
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

      {!active ? (
        <p className="field__hint">
          This team is inactive, so nobody new can be added. Reactivate it
          first.
        </p>
      ) : others.length === 0 ? (
        <p className="field__hint">Everyone is already in this team.</p>
      ) : (
        <div className="member-add">
          <SelectField
            label="Add a person to this team"
            placeholder="Choose a person"
            value={choice}
            options={others.map((u) => {
              const full = u.teams.length >= MAX_TEAMS;
              return {
                value: u.id,
                label: `${u.name} (${u.email})${full ? ", already in 4 teams" : ""}`,
                disabled: full,
              };
            })}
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
                await addToTeam(token, choice, team.id);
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
