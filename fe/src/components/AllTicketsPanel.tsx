import { useEffect, useState } from "react";
import { listAllTeams } from "../api/admin";
import { ApiError } from "../api/client";
import {
  loadDirectory,
  type DirectoryTeam,
  type DirectoryUser,
} from "../api/directory";
import { listTickets, type Ticket, type TicketStatus } from "../api/tickets";
import { useAuth } from "../auth/AuthContext";
import { STATUS_LABELS } from "../lib/statuses";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { SelectField } from "./SelectField";
import { TicketCard } from "./TicketCard";

interface Filters {
  teamId: number | "";
  /** A person's id, or "" for anyone. */
  assignedToId: number | "";
  createdById: number | "";
  status: TicketStatus | "";
}

const NO_FILTERS: Filters = {
  teamId: "",
  assignedToId: "",
  createdById: "",
  status: "",
};

type Load =
  | { state: "loading" }
  | { state: "error"; message: string }
  | { state: "ready"; tickets: Ticket[]; total: number };

function messageOf(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Something went wrong. Please try again.";
}

function asId(value: string): number | "" {
  return value === "" ? "" : Number(value);
}

/** Admin only: every ticket, narrowed by team, assignee, raiser and status. */
export function AllTicketsPanel({ myId }: { myId: number | null }) {
  const { token } = useAuth();
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [teams, setTeams] = useState<DirectoryTeam[]>([]);
  const [people, setPeople] = useState<DirectoryUser[]>([]);
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);

  // The choices for the filters. If they fail, the list still works.
  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    Promise.all([listAllTeams(token), loadDirectory(token)])
      .then(([allTeams, directory]) => {
        if (cancelled) return;
        setTeams(allTeams);
        setPeople(
          [...directory.users].sort((a, b) => a.name.localeCompare(b.name)),
        );
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [token]);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    listTickets(token, {
      teamId: filters.teamId || undefined,
      assignedToId: filters.assignedToId || undefined,
      createdById: filters.createdById || undefined,
      status: filters.status || undefined,
    })
      .then((list) => {
        if (!cancelled) {
          setLoad({ state: "ready", tickets: list.tickets, total: list.total });
        }
      })
      .catch((e: unknown) => {
        if (!cancelled) setLoad({ state: "error", message: messageOf(e) });
      });
    return () => {
      cancelled = true;
    };
  }, [token, filters, attempt]);

  function change(next: Partial<Filters>) {
    setLoad({ state: "loading" });
    setFilters((current) => ({ ...current, ...next }));
  }

  const others = people.filter((p) => p.id !== myId);
  const personOptions = [
    ...(myId !== null ? [{ value: myId, label: "Me" }] : []),
    ...others.map((p) => ({ value: p.id, label: `${p.name} (${p.email})` })),
  ];
  const filtered =
    filters.teamId !== "" ||
    filters.assignedToId !== "" ||
    filters.createdById !== "" ||
    filters.status !== "";

  return (
    <>
      <div className="filters" role="group" aria-label="Filter tickets">
        <SelectField
          label="Assigned to"
          name="assigned-to"
          placeholder="Anyone"
          value={filters.assignedToId}
          options={personOptions}
          onChange={(event) =>
            change({ assignedToId: asId(event.target.value) })
          }
        />
        <SelectField
          label="Raised by"
          name="raised-by"
          placeholder="Anyone"
          value={filters.createdById}
          options={personOptions}
          onChange={(event) =>
            change({ createdById: asId(event.target.value) })
          }
        />
        <SelectField
          label="Team"
          name="team"
          placeholder="Any team"
          value={filters.teamId}
          options={teams.map((t) => ({
            value: t.id,
            label: t.status === "active" ? t.name : `${t.name} (inactive)`,
          }))}
          onChange={(event) => change({ teamId: asId(event.target.value) })}
        />
        <SelectField
          label="Status"
          name="status"
          placeholder="Any status"
          value={filters.status}
          options={(Object.keys(STATUS_LABELS) as TicketStatus[]).map((s) => ({
            value: s,
            label: STATUS_LABELS[s],
          }))}
          onChange={(event) =>
            change({ status: event.target.value as TicketStatus | "" })
          }
        />
        {filtered && (
          <button
            type="button"
            className="linkbutton filters__clear"
            onClick={() => change(NO_FILTERS)}
          >
            Clear filters
          </button>
        )}
      </div>

      {load.state === "loading" && (
        <p className="state" role="status">
          <span className="spinner spinner--dark" aria-hidden="true" />
          Loading tickets…
        </p>
      )}

      {load.state === "error" && (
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
      )}

      {load.state === "ready" && load.tickets.length === 0 && (
        <div className="state state--box">
          <h2 className="state__title">
            {filtered ? "No tickets match these filters" : "No tickets yet"}
          </h2>
          {filtered && <p>Try fewer filters, or clear them.</p>}
        </div>
      )}

      {load.state === "ready" && load.tickets.length > 0 && (
        <>
          <p className="field__hint" role="status">
            {load.total} {load.total === 1 ? "ticket" : "tickets"}
            {filtered ? " match" : ""}
          </p>
          <ul className="tickets">
            {load.tickets.map((ticket) => (
              <TicketCard key={ticket.id} ticket={ticket} view="all" />
            ))}
          </ul>
          {load.total > load.tickets.length && (
            <p className="field__hint page__note">
              Showing the newest {load.tickets.length} of {load.total}. Use the
              filters to find older ones.
            </p>
          )}
        </>
      )}
    </>
  );
}
