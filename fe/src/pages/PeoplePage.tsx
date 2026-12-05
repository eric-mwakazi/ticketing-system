import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { setUserStatus } from "../api/admin";
import { ApiError } from "../api/client";
import type { DirectoryUser } from "../api/directory";
import { useAuth } from "../auth/AuthContext";
import { AddPersonForm } from "../components/AddPersonForm";
import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { ResetPasswordPanel } from "../components/ResetPasswordPanel";
import { TextField } from "../components/TextField";
import { UserRolePanel } from "../components/UserRolePanel";
import { UserTeamsPanel } from "../components/UserTeamsPanel";
import { useAdminData } from "../hooks/useAdminData";

type PanelKind = "teams" | "role" | "password" | "disable";

/** Admin only: everyone in the system, their role and teams, and who to add. */
export function PeoplePage() {
  const { data, reload, retry } = useAdminData();
  const { me, token } = useAuth();
  const [adding, setAdding] = useState(false);
  // Which person's panel is open, and which panel.
  const [open, setOpen] = useState<{ id: number; panel: PanelKind } | null>(
    null,
  );
  const [busyId, setBusyId] = useState<number | null>(null);
  const [search, setSearch] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const users = useMemo(
    () => (data.state === "ready" ? data.users : []),
    [data],
  );
  const activeTeams = useMemo(
    () =>
      data.state === "ready"
        ? data.teams.filter((t) => t.status === "active")
        : [],
    [data],
  );
  const shown = useMemo(() => {
    const needle = search.trim().toLowerCase();
    if (!needle) return users;
    return users.filter(
      (u) =>
        u.name.toLowerCase().includes(needle) ||
        u.email.toLowerCase().includes(needle),
    );
  }, [users, search]);

  function toggle(id: number, panel: PanelKind) {
    setError(null);
    setOpen((current) =>
      current?.id === id && current.panel === panel ? null : { id, panel },
    );
  }

  function created(person: DirectoryUser) {
    setAdding(false);
    setNotice(
      `${person.name} was added. They can log in now with ${person.email} and the password you set.`,
    );
    reload();
  }

  async function changeStatus(
    user: DirectoryUser,
    status: "active" | "disabled",
  ) {
    if (!token) return;
    setError(null);
    setBusyId(user.id);
    try {
      await setUserStatus(token, user.id, status);
      setNotice(
        status === "disabled"
          ? `${user.name} was disabled and logged out. They can't log in until you enable them.`
          : `${user.name} was enabled and can log in again.`,
      );
      setOpen(null);
      reload();
    } catch (e) {
      setError(
        e instanceof ApiError
          ? e.message
          : "Something went wrong. Please try again.",
      );
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <h1 className="page__title">People</h1>
          <p className="page__lede">
            Add people, and choose which teams they belong to. Only people in a
            team can be assigned that team's tickets.
          </p>
        </div>
        {data.state === "ready" && !adding && (
          <Button
            onClick={() => {
              setAdding(true);
              setNotice(null);
            }}
          >
            Add person
          </Button>
        )}
      </div>

      {notice && <Alert kind="success">{notice}</Alert>}
      {error && <Alert kind="error">{error}</Alert>}

      {data.state === "loading" && (
        <p className="state" role="status">
          <span className="spinner spinner--dark" aria-hidden="true" />
          Loading people…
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

      {data.state === "ready" && adding && (
        <AddPersonForm
          roles={data.roles}
          teams={activeTeams}
          onCreated={created}
          onCancel={() => setAdding(false)}
        />
      )}

      {data.state === "ready" && (
        <>
          {activeTeams.length === 0 && (
            <Alert kind="error">
              There are no active teams yet.{" "}
              <Link to="/admin/teams" className="link">
                Create a team
              </Link>{" "}
              first, then add people to it.
            </Alert>
          )}

          <div className="toolbar">
            <TextField
              label="Search people"
              name="search"
              type="text"
              autoComplete="off"
              placeholder="Name or email"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
            <p className="field__hint" role="status">
              {shown.length} of {data.totalUsers}{" "}
              {data.totalUsers === 1 ? "person" : "people"}
              {data.totalUsers > users.length &&
                ` (showing the first ${users.length})`}
            </p>
          </div>

          {shown.length === 0 ? (
            <div className="state state--box">
              <p>Nobody matches “{search}”.</p>
            </div>
          ) : (
            <ul className="tickets tickets--single">
              {shown.map((user) => {
                const panel = open?.id === user.id ? open.panel : null;
                const isMe = me?.id === user.id;
                const disabled = user.status === "disabled";
                const busy = busyId === user.id;
                return (
                  <li key={user.id} className="ticket ticket--static">
                    <div className="ticket__top">
                      <div>
                        <h2 className="ticket__title">{user.name}</h2>
                        <p className="ticket__excerpt">{user.email}</p>
                      </div>
                      <span className="chips">
                        {disabled && (
                          <span className="badge badge--inactive">
                            Disabled
                          </span>
                        )}
                        <span className="badge badge--role">{user.role}</span>
                      </span>
                    </div>

                    <p className="chips">
                      {user.teams.length === 0 ? (
                        <span className="field__hint">No teams</span>
                      ) : (
                        user.teams.map((team) => (
                          <span
                            key={team.id}
                            className={`chip${team.status === "active" ? "" : " chip--off"}`}
                          >
                            {team.name}
                          </span>
                        ))
                      )}
                    </p>

                    <div className="ticket__actions">
                      <Button
                        variant="outline"
                        aria-expanded={panel === "teams"}
                        onClick={() => toggle(user.id, "teams")}
                      >
                        {panel === "teams" ? "Done" : "Manage teams"}
                        <span className="sr-only"> for {user.name}</span>
                      </Button>
                      {isMe ? (
                        <span className="field__hint">
                          This is you: another admin has to change your role,
                          password or access.
                        </span>
                      ) : (
                        <>
                          <Button
                            variant="outline"
                            aria-expanded={panel === "role"}
                            onClick={() => toggle(user.id, "role")}
                          >
                            {panel === "role" ? "Cancel" : "Change role"}
                            <span className="sr-only"> for {user.name}</span>
                          </Button>
                          <Button
                            variant="outline"
                            aria-expanded={panel === "password"}
                            onClick={() => toggle(user.id, "password")}
                          >
                            Reset password
                            <span className="sr-only"> for {user.name}</span>
                          </Button>
                          {disabled ? (
                            <Button
                              variant="outline"
                              loading={busy}
                              loadingLabel="Enabling…"
                              onClick={() => changeStatus(user, "active")}
                            >
                              Enable
                              <span className="sr-only"> {user.name}</span>
                            </Button>
                          ) : (
                            <Button
                              variant="outline"
                              aria-expanded={panel === "disable"}
                              onClick={() => toggle(user.id, "disable")}
                            >
                              Disable
                              <span className="sr-only"> {user.name}</span>
                            </Button>
                          )}
                        </>
                      )}
                    </div>

                    {panel === "teams" && (
                      <UserTeamsPanel
                        user={user}
                        activeTeams={activeTeams}
                        onChanged={reload}
                      />
                    )}
                    {panel === "role" && (
                      <UserRolePanel
                        user={user}
                        roles={data.roles}
                        onChanged={(role) => {
                          setOpen(null);
                          setNotice(`${user.name} is now ${role}.`);
                          reload();
                        }}
                      />
                    )}
                    {panel === "password" && (
                      <ResetPasswordPanel
                        user={user}
                        onDone={() => setOpen(null)}
                        onCancel={() => setOpen(null)}
                      />
                    )}
                    {panel === "disable" && (
                      <div
                        className="confirm"
                        role="group"
                        aria-label="Confirm disable"
                      >
                        <p>
                          Disable {user.name}? They are logged out now and can't
                          log in or be assigned tickets until you enable them
                          again. Their tickets and teams stay as they are.
                        </p>
                        <div className="actions__row">
                          <Button
                            onClick={() => changeStatus(user, "disabled")}
                            loading={busy}
                            loadingLabel="Disabling…"
                          >
                            Yes, disable
                          </Button>
                          <Button
                            variant="outline"
                            onClick={() => setOpen(null)}
                            disabled={busy}
                          >
                            Keep access
                          </Button>
                        </div>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
