import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { loadDirectory, type Directory } from "../api/directory";
import { ApiError } from "../api/client";
import { assignTicket, type TicketDetail } from "../api/tickets";
import { useAuth } from "../auth/AuthContext";
import { announceTicketsChanged } from "../lib/events";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { SelectField } from "./SelectField";

interface AssignFormProps {
  ticket: {
    id: number;
    team: { id: number } | null;
    assigned_to: { id: number } | null;
  };
  onAssigned: (ticket: TicketDetail) => void;
}

type Load =
  | { state: "loading" }
  | { state: "error"; message: string }
  | { state: "ready"; directory: Directory };

/**
 * Admin only. Pick a team, then one of its members. The server insists the
 * person belongs to the team, so the second list only shows members.
 */
export function AssignForm({ ticket, onAssigned }: AssignFormProps) {
  const { token } = useAuth();
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [teamId, setTeamId] = useState<number | "">(ticket.team?.id ?? "");
  const [userId, setUserId] = useState<number | "">(
    ticket.assigned_to?.id ?? "",
  );
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    loadDirectory(token)
      .then((directory) => {
        if (!cancelled) setLoad({ state: "ready", directory });
      })
      .catch((e: unknown) => {
        if (!cancelled) {
          setLoad({
            state: "error",
            message:
              e instanceof ApiError
                ? e.message
                : "Something went wrong. Please try again.",
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token, attempt]);

  if (load.state === "loading") {
    return (
      <p className="state" role="status">
        <span className="spinner spinner--dark" aria-hidden="true" />
        Loading teams…
      </p>
    );
  }
  if (load.state === "error") {
    return (
      <div className="state state--box">
        <Alert kind="error">{load.message}</Alert>
        <Button
          variant="outline"
          onClick={() => {
            setLoad({ state: "loading" });
            setAttempt((n) => n + 1);
          }}
        >
          Try again
        </Button>
      </div>
    );
  }

  const { teams, users } = load.directory;
  const members = users.filter(
    (u) => u.status !== "disabled" && u.teams.some((t) => t.id === teamId),
  );
  const reassigning = ticket.assigned_to !== null;

  function chooseTeam(value: string) {
    const next = value === "" ? "" : Number(value);
    setTeamId(next);
    // Keep the chosen person only if they are in the new team too.
    const stillMember = users.some(
      (u) => u.id === userId && u.teams.some((t) => t.id === next),
    );
    if (!stillMember) setUserId("");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || teamId === "" || userId === "") {
      setError("Choose a team and a person first.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const updated = await assignTicket(token, ticket.id, teamId, userId);
      announceTicketsChanged();
      onAssigned(updated);
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : "Something went wrong. Try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="assign" onSubmit={handleSubmit} noValidate>
      {error && <Alert kind="error">{error}</Alert>}
      <div className="assign__fields">
        <SelectField
          label="Team"
          placeholder="Choose a team"
          value={teamId}
          options={teams.map((t) => ({ value: t.id, label: t.name }))}
          onChange={(event) => chooseTeam(event.target.value)}
        />
        <SelectField
          label="Person"
          placeholder={
            teamId === "" ? "Choose a team first" : "Choose a person"
          }
          value={userId}
          disabled={teamId === ""}
          options={members.map((u) => ({
            value: u.id,
            label: `${u.name} (${u.email})`,
          }))}
          hint={
            teamId !== "" && members.length === 0 ? (
              <>
                Nobody is in this team yet.{" "}
                <Link to="/admin/teams" className="link">
                  Add people to it
                </Link>{" "}
                first.
              </>
            ) : undefined
          }
          onChange={(event) =>
            setUserId(
              event.target.value === "" ? "" : Number(event.target.value),
            )
          }
        />
      </div>
      <Button type="submit" loading={submitting} loadingLabel="Assigning…">
        {reassigning ? "Reassign ticket" : "Assign ticket"}
      </Button>
    </form>
  );
}
