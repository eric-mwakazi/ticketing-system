import { useState, type FormEvent } from "react";
import { createTeam, updateTeam } from "../api/admin";
import { ApiError } from "../api/client";
import type { DirectoryTeam } from "../api/directory";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { TeamMembersPanel } from "../components/TeamMembersPanel";
import { TextField } from "../components/TextField";
import { useAdminData } from "../hooks/useAdminData";

function messageOf(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Something went wrong. Please try again.";
}

type Panel = { id: number; kind: "members" | "edit" | "deactivate" } | null;

/** Admin only: add teams, rename or switch them off, and manage who is in them. */
export function TeamsPage() {
  const { token } = useAuth();
  const { data, reload, retry } = useAdminData();

  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [panel, setPanel] = useState<Panel>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  // add-team form
  const [newName, setNewName] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newError, setNewError] = useState<string | undefined>();
  const [creating, setCreating] = useState(false);

  // edit form
  const [editName, setEditName] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [editError, setEditError] = useState<string | undefined>();

  const teams = data.state === "ready" ? data.teams : [];
  const users = data.state === "ready" ? data.users : [];

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    const name = newName.trim();
    if (name.length < 2) {
      setNewError("Give the team a name of at least 2 characters.");
      return;
    }
    setNewError(undefined);
    setError(null);
    setCreating(true);
    try {
      const team = await createTeam(token, {
        name,
        description: newDescription.trim() || undefined,
      });
      setNewName("");
      setNewDescription("");
      setNotice(`Team “${team.name}” was created. Now add people to it.`);
      reload();
      setPanel({ id: team.id, kind: "members" });
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        setNewError("A team with this name already exists.");
      } else if (e instanceof ApiError && e.fieldErrors["name"]) {
        setNewError(e.fieldErrors["name"]);
      } else {
        setError(messageOf(e));
      }
    } finally {
      setCreating(false);
    }
  }

  function startEdit(team: DirectoryTeam) {
    setEditName(team.name);
    setEditDescription(team.description ?? "");
    setEditError(undefined);
    setPanel({ id: team.id, kind: "edit" });
  }

  async function saveEdit(
    event: FormEvent<HTMLFormElement>,
    team: DirectoryTeam,
  ) {
    event.preventDefault();
    if (!token) return;
    const name = editName.trim();
    if (name.length < 2) {
      setEditError("Give the team a name of at least 2 characters.");
      return;
    }
    setEditError(undefined);
    setBusyId(team.id);
    try {
      await updateTeam(token, team.id, {
        name,
        description: editDescription.trim() || null,
      });
      setNotice(`Team “${name.toLowerCase()}” was updated.`);
      setPanel(null);
      reload();
    } catch (e) {
      setEditError(
        e instanceof ApiError && e.status === 409
          ? "A team with this name already exists."
          : messageOf(e),
      );
    } finally {
      setBusyId(null);
    }
  }

  async function setStatus(team: DirectoryTeam, status: "active" | "inactive") {
    if (!token) return;
    setError(null);
    setBusyId(team.id);
    try {
      await updateTeam(token, team.id, { status });
      setNotice(
        status === "active"
          ? `Team “${team.name}” is active again.`
          : `Team “${team.name}” was deactivated.`,
      );
      setPanel(null);
      reload();
    } catch (e) {
      setError(messageOf(e));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <h1 className="page__title">Teams</h1>
          <p className="page__lede">
            Create teams and choose who is in them. A ticket can only go to a
            member of the team you pick.
          </p>
        </div>
      </div>

      {notice && <Alert kind="success">{notice}</Alert>}
      {error && <Alert kind="error">{error}</Alert>}

      <form className="panel add-form" onSubmit={add} noValidate>
        <h2 className="panel__title">Add a team</h2>
        <div className="add-form__grid">
          <TextField
            label="Team name"
            name="team-name"
            autoComplete="off"
            value={newName}
            onChange={(event) => setNewName(event.target.value)}
            error={newError}
          />
          <TextField
            label="Description (optional)"
            name="team-description"
            autoComplete="off"
            value={newDescription}
            onChange={(event) => setNewDescription(event.target.value)}
          />
        </div>
        <div>
          <Button type="submit" loading={creating} loadingLabel="Adding…">
            Add team
          </Button>
        </div>
      </form>

      {data.state === "loading" && (
        <p className="state" role="status">
          <span className="spinner spinner--dark" aria-hidden="true" />
          Loading teams…
        </p>
      )}
      {data.state === "error" && (
        <div className="state state--box">
          <Alert kind="error">{data.message}</Alert>
          <Button variant="outline" onClick={retry}>
            Try again
          </Button>
        </div>
      )}

      {data.state === "ready" && teams.length === 0 && (
        <div className="state state--box">
          <h2 className="state__title">No teams yet</h2>
          <p>Add one above to get started.</p>
        </div>
      )}

      {teams.length > 0 && (
        <ul className="tickets tickets--single">
          {teams.map((team) => {
            const memberCount = users.filter((u) =>
              u.teams.some((t) => t.id === team.id),
            ).length;
            const active = team.status === "active";
            const open = panel?.id === team.id ? panel.kind : null;
            const busy = busyId === team.id;
            return (
              <li key={team.id} className="ticket ticket--static">
                <div className="ticket__top">
                  <div>
                    <h2 className="ticket__title ticket__team">{team.name}</h2>
                    {team.description && (
                      <p className="ticket__excerpt">{team.description}</p>
                    )}
                  </div>
                  <span
                    className={`badge badge--${active ? "active" : "inactive"}`}
                  >
                    {active ? "Active" : "Inactive"}
                  </span>
                </div>
                <p className="ticket__meta">
                  {memberCount} {memberCount === 1 ? "member" : "members"}
                </p>

                <div className="ticket__actions">
                  <Button
                    variant={open === "members" ? "outline" : "primary"}
                    aria-expanded={open === "members"}
                    onClick={() =>
                      setPanel(
                        open === "members"
                          ? null
                          : { id: team.id, kind: "members" },
                      )
                    }
                  >
                    {open === "members" ? "Done" : "Members"}
                    <span className="sr-only"> of {team.name}</span>
                  </Button>
                  <Button
                    variant="outline"
                    aria-expanded={open === "edit"}
                    onClick={() =>
                      open === "edit" ? setPanel(null) : startEdit(team)
                    }
                  >
                    Edit
                    <span className="sr-only"> {team.name}</span>
                  </Button>
                  {active ? (
                    <Button
                      variant="outline"
                      aria-expanded={open === "deactivate"}
                      onClick={() =>
                        setPanel(
                          open === "deactivate"
                            ? null
                            : { id: team.id, kind: "deactivate" },
                        )
                      }
                    >
                      Deactivate
                      <span className="sr-only"> {team.name}</span>
                    </Button>
                  ) : (
                    <Button
                      variant="outline"
                      loading={busy}
                      loadingLabel="Updating…"
                      onClick={() => setStatus(team, "active")}
                    >
                      Reactivate
                      <span className="sr-only"> {team.name}</span>
                    </Button>
                  )}
                </div>

                {open === "members" && (
                  <TeamMembersPanel
                    team={team}
                    users={users}
                    onChanged={reload}
                  />
                )}

                {open === "edit" && (
                  <form
                    className="admin-box"
                    onSubmit={(event) => saveEdit(event, team)}
                    noValidate
                  >
                    <TextField
                      label="Team name"
                      name="edit-name"
                      autoComplete="off"
                      value={editName}
                      onChange={(event) => setEditName(event.target.value)}
                      error={editError}
                    />
                    <TextField
                      label="Description (optional)"
                      name="edit-description"
                      autoComplete="off"
                      value={editDescription}
                      onChange={(event) =>
                        setEditDescription(event.target.value)
                      }
                    />
                    <div className="actions__row">
                      <Button
                        type="submit"
                        loading={busy}
                        loadingLabel="Saving…"
                      >
                        Save
                      </Button>
                      <Button
                        variant="outline"
                        onClick={() => setPanel(null)}
                        disabled={busy}
                      >
                        Cancel
                      </Button>
                    </div>
                  </form>
                )}

                {open === "deactivate" && (
                  <div
                    className="confirm"
                    role="group"
                    aria-label="Confirm deactivate"
                  >
                    <p>
                      Deactivate “{team.name}”? Nobody new can be added to it
                      and no new tickets can go to it. Its members and past
                      tickets stay as they are, and you can reactivate it any
                      time.
                    </p>
                    <div className="actions__row">
                      <Button
                        onClick={() => setStatus(team, "inactive")}
                        loading={busy}
                        loadingLabel="Deactivating…"
                      >
                        Yes, deactivate
                      </Button>
                      <Button
                        variant="outline"
                        onClick={() => setPanel(null)}
                        disabled={busy}
                      >
                        Keep it active
                      </Button>
                    </div>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
