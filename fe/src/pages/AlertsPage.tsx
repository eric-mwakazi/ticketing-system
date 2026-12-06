import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  createApiKey,
  listApiKeys,
  revokeApiKey,
  type AlertApiKey,
  type KeyLifetime,
} from "../api/alerts";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { SelectField } from "../components/SelectField";
import { TextField } from "../components/TextField";
import { useAlertStream } from "../hooks/useAlertStream";
import { formatDateTime, timeAgo } from "../lib/dates";

function messageOf(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Something went wrong. Please try again.";
}

const LIFETIMES: { value: KeyLifetime; label: string }[] = [
  { value: "day", label: "1 day" },
  { value: "week", label: "1 week" },
  { value: "month", label: "1 month (30 days)" },
  { value: "custom", label: "Custom date…" },
];

const STATE_TEXT = {
  connecting: "Connecting…",
  live: "Live",
  reconnecting: "Reconnecting…",
  error: "Disconnected, retrying",
} as const;

/** Admin only: alerts from monitoring, live, and the keys that let it send them. */
export function AlertsPage() {
  const { token } = useAuth();
  const { alerts, state, error: streamError } = useAlertStream(token);

  const [keys, setKeys] = useState<AlertApiKey[]>([]);
  const [keysError, setKeysError] = useState<string | null>(null);
  const [name, setName] = useState("alertmanager");
  const [lifetime, setLifetime] = useState<KeyLifetime>("week");
  const [customDate, setCustomDate] = useState("");
  const [formError, setFormError] = useState<string | undefined>();
  const [creating, setCreating] = useState(false);
  const [newKey, setNewKey] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [minDate] = useState(() =>
    new Date(Date.now() + 60_000).toISOString().slice(0, 16),
  );

  const loadKeys = useCallback(() => {
    if (!token) return;
    listApiKeys(token)
      .then((list) => {
        setKeys(list);
        setKeysError(null);
      })
      .catch((e: unknown) => setKeysError(messageOf(e)));
  }, [token]);

  useEffect(() => {
    loadKeys();
  }, [loadKeys]);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    if (!name.trim()) {
      setFormError("Give the key a name.");
      return;
    }
    let expiresAt: string | undefined;
    if (lifetime === "custom") {
      const date = new Date(customDate);
      if (!customDate || Number.isNaN(date.getTime())) {
        setFormError("Choose when the key should expire.");
        return;
      }
      expiresAt = date.toISOString();
    }
    setFormError(undefined);
    setCreating(true);
    try {
      const created = await createApiKey(token, {
        name: name.trim(),
        expires_in: lifetime,
        expires_at: expiresAt,
      });
      setNewKey(created.key);
      setCopied(false);
      loadKeys();
    } catch (e) {
      setFormError(messageOf(e));
    } finally {
      setCreating(false);
    }
  }

  async function copy() {
    if (!newKey) return;
    try {
      await navigator.clipboard.writeText(newKey);
      setCopied(true);
    } catch {
      setCopied(false); // the key is on screen to select by hand
    }
  }

  async function revoke(key: AlertApiKey) {
    if (!token) return;
    setBusyId(key.id);
    try {
      await revokeApiKey(token, key.id);
      loadKeys();
    } catch (e) {
      setKeysError(messageOf(e));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="page">
      <div className="page__header">
        <div>
          <h1 className="page__title">Alerts</h1>
          <p className="page__lede">
            Alerts from monitoring (CPU, memory, disk, requests), shown as they
            arrive.
          </p>
        </div>
        <span
          className={`badge badge--${state === "live" ? "active" : "inactive"}`}
          role="status"
        >
          {STATE_TEXT[state]}
        </span>
      </div>

      {state === "error" && streamError && (
        <Alert kind="error">{streamError}</Alert>
      )}

      {alerts.length === 0 ? (
        <p className="panel__empty">No alerts yet.</p>
      ) : (
        <ul className="tickets tickets--single" aria-live="polite">
          {alerts.map((alert) => (
            <li key={alert.id} className="ticket ticket--static">
              <div className="ticket__top">
                <div>
                  <h2 className="ticket__title">{alert.name}</h2>
                  {alert.summary && (
                    <p className="ticket__excerpt">{alert.summary}</p>
                  )}
                  {alert.description && (
                    <p className="ticket__excerpt">{alert.description}</p>
                  )}
                </div>
                <span className="alert-badges">
                  <span className={`badge badge--sev-${alert.severity}`}>
                    {alert.severity}
                  </span>
                  <span className={`badge badge--${alert.status}`}>
                    {alert.status === "firing" ? "Firing" : "Resolved"}
                  </span>
                </span>
              </div>
              <p className="ticket__meta">
                <time dateTime={alert.received_at}>
                  {timeAgo(alert.received_at)}
                </time>
                {alert.labels["instance_name"] &&
                  ` · ${alert.labels["instance_name"]}`}
              </p>
            </li>
          ))}
        </ul>
      )}

      <form className="panel add-form" onSubmit={create} noValidate>
        <h2 className="panel__title">API keys</h2>
        <p className="panel__text">
          Monitoring uses a key to send alerts here. Put it in{" "}
          <code>ALERT_WEBHOOK_API_KEY</code> in the Ansible secrets. Expired
          keys stop working, so make a new one before then.
        </p>
        <div className="add-form__grid">
          <TextField
            label="Key name"
            name="key-name"
            autoComplete="off"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          <SelectField
            label="Expires after"
            name="key-lifetime"
            value={lifetime}
            options={LIFETIMES}
            onChange={(event) => setLifetime(event.target.value as KeyLifetime)}
          />
          {lifetime === "custom" && (
            <div className="field">
              <label className="field__label" htmlFor="key-expires">
                Expires on
              </label>
              <input
                id="key-expires"
                type="datetime-local"
                className="field__input"
                min={minDate}
                value={customDate}
                onChange={(event) => setCustomDate(event.target.value)}
              />
              <p className="field__hint">At most one year from now.</p>
            </div>
          )}
        </div>
        {formError && <Alert kind="error">{formError}</Alert>}
        <div>
          <Button type="submit" loading={creating} loadingLabel="Creating…">
            Create key
          </Button>
        </div>
      </form>

      {newKey && (
        <div className="admin-box" role="group" aria-label="New API key">
          <p className="field__hint">
            Copy this key now. It is not shown again.
          </p>
          <code className="key-value">{newKey}</code>
          <div className="actions__row">
            <Button variant="outline" onClick={copy}>
              {copied ? "Copied" : "Copy key"}
            </Button>
            <Button variant="outline" onClick={() => setNewKey(null)}>
              Done
            </Button>
          </div>
        </div>
      )}

      {keysError && <Alert kind="error">{keysError}</Alert>}
      {keys.length > 0 && (
        <ul className="tickets tickets--single">
          {keys.map((key) => (
            <li key={key.id} className="ticket ticket--static">
              <div className="ticket__top">
                <div>
                  <h3 className="ticket__title">{key.name}</h3>
                  <p className="ticket__excerpt">
                    <code>{key.prefix}…</code>
                  </p>
                </div>
                <span
                  className={`badge badge--${key.state === "active" ? "active" : "inactive"}`}
                >
                  {key.state === "active"
                    ? "Active"
                    : key.state === "expired"
                      ? "Expired"
                      : "Revoked"}
                </span>
              </div>
              <p className="ticket__meta">
                Expires {formatDateTime(key.expires_at)} ·{" "}
                {key.last_used_at
                  ? `last used ${timeAgo(key.last_used_at)}`
                  : "never used"}
              </p>
              {key.state === "active" && (
                <div className="ticket__actions">
                  <Button
                    variant="outline"
                    loading={busyId === key.id}
                    loadingLabel="Revoking…"
                    onClick={() => revoke(key)}
                  >
                    Revoke
                    <span className="sr-only"> {key.name}</span>
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
