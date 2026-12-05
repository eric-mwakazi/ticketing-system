import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type { DirectoryUser } from "../api/directory";
import { AddPersonForm } from "../components/AddPersonForm";
import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { TextField } from "../components/TextField";
import { UserTeamsPanel } from "../components/UserTeamsPanel";
import { useAdminData } from "../hooks/useAdminData";

/** Admin only: everyone in the system, their role and teams, and who to add. */
export function PeoplePage() {
  const { data, reload, retry } = useAdminData();
  const [adding, setAdding] = useState(false);
  const [openId, setOpenId] = useState<number | null>(null);
  const [search, setSearch] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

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

  function created(person: DirectoryUser) {
    setAdding(false);
    setNotice(
      `${person.name} was added. They can log in now with ${person.email} and the password you set.`,
    );
    reload();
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
                const open = openId === user.id;
                return (
                  <li key={user.id} className="ticket ticket--static">
                    <div className="ticket__top">
                      <div>
                        <h2 className="ticket__title">{user.name}</h2>
                        <p className="ticket__excerpt">{user.email}</p>
                      </div>
                      <span className="badge badge--role">{user.role}</span>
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
                        aria-expanded={open}
                        onClick={() => setOpenId(open ? null : user.id)}
                      >
                        {open ? "Done" : "Manage teams"}
                        <span className="sr-only"> for {user.name}</span>
                      </Button>
                    </div>

                    {open && (
                      <UserTeamsPanel
                        user={user}
                        activeTeams={activeTeams}
                        onChanged={reload}
                      />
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
