import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  createRole,
  deleteRole,
  listAllRoles,
  listAllUsers,
  updateRoleDetails,
  type RoleOption,
} from "../api/admin";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { TextField } from "../components/TextField";

function messageOf(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Something went wrong. Please try again.";
}

// Same rule as the server: a letter, then letters, numbers, - or _.
const ROLE_NAME = /^[a-z][a-z0-9_-]+$/;

function nameProblem(raw: string): string | undefined {
  const name = raw.trim().toLowerCase();
  if (!ROLE_NAME.test(name)) {
    return "Start with a letter and use only letters, numbers, - and _ (at least 2 characters).";
  }
  return undefined;
}

type Data =
  | { state: "loading" }
  | { state: "error"; message: string }
  | { state: "ready"; roles: RoleOption[]; holders: Record<string, number> };

type Panel = { id: number; kind: "edit" | "deactivate" | "delete" } | null;

/** Admin only: add roles, edit them, switch them off or delete them. */
export function RolesPage() {
  const { token } = useAuth();
  const [data, setData] = useState<Data>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);

  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [panel, setPanel] = useState<Panel>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const [newName, setNewName] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newError, setNewError] = useState<string | undefined>();
  const [creating, setCreating] = useState(false);

  const [editName, setEditName] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [editError, setEditError] = useState<string | undefined>();

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    Promise.all([listAllRoles(token), listAllUsers(token)])
      .then(([roles, people]) => {
        if (cancelled) return;
        const holders: Record<string, number> = {};
        for (const user of people.users) {
          holders[user.role] = (holders[user.role] ?? 0) + 1;
        }
        setData({ state: "ready", roles, holders });
      })
      .catch((e: unknown) => {
        if (cancelled) return;
        setData((current) =>
          current.state === "ready"
            ? current
            : { state: "error", message: messageOf(e) },
        );
      });
    return () => {
      cancelled = true;
    };
  }, [token, attempt]);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    const problem = nameProblem(newName);
    if (problem) {
      setNewError(problem);
      return;
    }
    setNewError(undefined);
    setError(null);
    setCreating(true);
    try {
      const role = await createRole(token, {
        name: newName.trim().toLowerCase(),
        description: newDescription.trim() || undefined,
      });
      setNewName("");
      setNewDescription("");
      setNotice(
        `Role “${role.name}” was added. You can give it to people now.`,
      );
      reload();
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        setNewError("A role with this name already exists.");
      } else if (e instanceof ApiError && e.fieldErrors["name"]) {
        setNewError(e.fieldErrors["name"]);
      } else {
        setError(messageOf(e));
      }
    } finally {
      setCreating(false);
    }
  }

  function startEdit(role: RoleOption) {
    setEditName(role.name);
    setEditDescription(role.description ?? "");
    setEditError(undefined);
    setPanel({ id: role.id, kind: "edit" });
  }

  async function saveEdit(event: FormEvent<HTMLFormElement>, role: RoleOption) {
    event.preventDefault();
    if (!token) return;
    const name = editName.trim().toLowerCase();
    if (!role.is_system) {
      const problem = nameProblem(name);
      if (problem) {
        setEditError(problem);
        return;
      }
    }
    setEditError(undefined);
    setBusyId(role.id);
    try {
      await updateRoleDetails(token, role.id, {
        ...(role.is_system ? {} : { name }),
        description: editDescription.trim() || null,
      });
      setNotice(`Role “${role.is_system ? role.name : name}” was updated.`);
      setPanel(null);
      reload();
    } catch (e) {
      setEditError(
        e instanceof ApiError && e.status === 409
          ? e.message === "Role name already in use"
            ? "A role with this name already exists."
            : e.message
          : messageOf(e),
      );
    } finally {
      setBusyId(null);
    }
  }

  async function setStatus(role: RoleOption, status: "active" | "inactive") {
    if (!token) return;
    setError(null);
    setBusyId(role.id);
    try {
      await updateRoleDetails(token, role.id, { status });
      setNotice(
        status === "active"
          ? `Role “${role.name}” is active again.`
          : `Role “${role.name}” was deactivated.`,
      );
      setPanel(null);
      reload();
    } catch (e) {
      setError(messageOf(e));
    } finally {
      setBusyId(null);
    }
  }

  async function remove(role: RoleOption) {
    if (!token) return;
    setError(null);
    setBusyId(role.id);
    try {
      await deleteRole(token, role.id);
      setNotice(`Role “${role.name}” was deleted.`);
      setPanel(null);
      reload();
    } catch (e) {
      setError(messageOf(e));
      setPanel(null);
    } finally {
      setBusyId(null);
    }
  }

  const roles = data.state === "ready" ? data.roles : [];

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <h1 className="page__title">Roles</h1>
          <p className="page__lede">
            Built-in roles (customer, support, admin) decide what people can do.
            Roles you add work like customer, and help you label people.
          </p>
        </div>
      </div>

      {notice && <Alert kind="success">{notice}</Alert>}
      {error && <Alert kind="error">{error}</Alert>}

      <form className="panel add-form" onSubmit={add} noValidate>
        <h2 className="panel__title">Add a role</h2>
        <div className="add-form__grid">
          <TextField
            label="Role name"
            name="role-name"
            autoComplete="off"
            hint="Lowercase letters, numbers, - and _"
            value={newName}
            onChange={(event) => setNewName(event.target.value)}
            error={newError}
          />
          <TextField
            label="Description (optional)"
            name="role-description"
            autoComplete="off"
            value={newDescription}
            onChange={(event) => setNewDescription(event.target.value)}
          />
        </div>
        <div>
          <Button type="submit" loading={creating} loadingLabel="Adding…">
            Add role
          </Button>
        </div>
      </form>

      {data.state === "loading" && (
        <p className="state" role="status">
          <span className="spinner spinner--dark" aria-hidden="true" />
          Loading roles…
        </p>
      )}
      {data.state === "error" && (
        <div className="state state--box">
          <Alert kind="error">{data.message}</Alert>
          <Button
            variant="outline"
            onClick={() => {
              setData({ state: "loading" });
              reload();
            }}
          >
            Try again
          </Button>
        </div>
      )}

      {roles.length > 0 && data.state === "ready" && (
        <ul className="tickets tickets--single">
          {roles.map((role) => {
            const count = data.holders[role.name] ?? 0;
            const active = role.status === "active";
            const open = panel?.id === role.id ? panel.kind : null;
            const busy = busyId === role.id;
            return (
              <li key={role.id} className="ticket ticket--static">
                <div className="ticket__top">
                  <div>
                    <h2 className="ticket__title ticket__team">{role.name}</h2>
                    {role.description && (
                      <p className="ticket__excerpt">{role.description}</p>
                    )}
                  </div>
                  <span
                    className={`badge badge--${active ? "active" : "inactive"}`}
                  >
                    {active ? "Active" : "Inactive"}
                  </span>
                </div>
                <p className="ticket__meta">
                  {count} {count === 1 ? "person" : "people"}
                  {role.is_system && " · Built-in"}
                </p>

                <div className="ticket__actions">
                  <Button
                    variant="outline"
                    aria-expanded={open === "edit"}
                    onClick={() =>
                      open === "edit" ? setPanel(null) : startEdit(role)
                    }
                  >
                    Edit
                    <span className="sr-only"> {role.name}</span>
                  </Button>
                  {!role.is_system &&
                    (active ? (
                      <Button
                        variant="outline"
                        aria-expanded={open === "deactivate"}
                        onClick={() =>
                          setPanel(
                            open === "deactivate"
                              ? null
                              : { id: role.id, kind: "deactivate" },
                          )
                        }
                      >
                        Deactivate
                        <span className="sr-only"> {role.name}</span>
                      </Button>
                    ) : (
                      <Button
                        variant="outline"
                        loading={busy}
                        loadingLabel="Updating…"
                        onClick={() => setStatus(role, "active")}
                      >
                        Reactivate
                        <span className="sr-only"> {role.name}</span>
                      </Button>
                    ))}
                  {!role.is_system && (
                    <Button
                      variant="outline"
                      aria-expanded={open === "delete"}
                      onClick={() =>
                        setPanel(
                          open === "delete"
                            ? null
                            : { id: role.id, kind: "delete" },
                        )
                      }
                    >
                      Delete
                      <span className="sr-only"> {role.name}</span>
                    </Button>
                  )}
                </div>

                {open === "edit" && (
                  <form
                    className="admin-box"
                    onSubmit={(event) => saveEdit(event, role)}
                    noValidate
                  >
                    {role.is_system ? (
                      <p className="field__hint">
                        Built-in roles can't be renamed. You can change the
                        description.
                      </p>
                    ) : (
                      <TextField
                        label="Role name"
                        name="edit-role-name"
                        autoComplete="off"
                        hint={
                          count > 0
                            ? `The ${count} ${count === 1 ? "person" : "people"} with this role will keep it under the new name.`
                            : undefined
                        }
                        value={editName}
                        onChange={(event) => setEditName(event.target.value)}
                        error={editError}
                      />
                    )}
                    <TextField
                      label="Description (optional)"
                      name="edit-role-description"
                      autoComplete="off"
                      value={editDescription}
                      onChange={(event) =>
                        setEditDescription(event.target.value)
                      }
                      error={role.is_system ? editError : undefined}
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
                      Deactivate “{role.name}”? It can't be given to anyone new.
                      People who have it keep it, and you can reactivate it any
                      time.
                    </p>
                    <div className="actions__row">
                      <Button
                        onClick={() => setStatus(role, "inactive")}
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

                {open === "delete" && (
                  <div
                    className="confirm"
                    role="group"
                    aria-label="Confirm delete"
                  >
                    {count > 0 ? (
                      <>
                        <p>
                          {count} {count === 1 ? "person has" : "people have"} “
                          {role.name}”. Give them another role on the People
                          page first, or deactivate this role instead.
                        </p>
                        <div className="actions__row">
                          <Button
                            variant="outline"
                            onClick={() => setPanel(null)}
                          >
                            OK
                          </Button>
                        </div>
                      </>
                    ) : (
                      <>
                        <p>
                          Delete “{role.name}” for good? This can't be undone.
                        </p>
                        <div className="actions__row">
                          <Button
                            onClick={() => remove(role)}
                            loading={busy}
                            loadingLabel="Deleting…"
                          >
                            Yes, delete
                          </Button>
                          <Button
                            variant="outline"
                            onClick={() => setPanel(null)}
                            disabled={busy}
                          >
                            Keep it
                          </Button>
                        </div>
                      </>
                    )}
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
