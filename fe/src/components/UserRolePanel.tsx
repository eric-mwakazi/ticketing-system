import { useState, type FormEvent } from "react";
import { updateRole, type RoleOption } from "../api/admin";
import { ApiError } from "../api/client";
import type { DirectoryUser } from "../api/directory";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { SelectField } from "./SelectField";

interface UserRolePanelProps {
  user: DirectoryUser;
  /** The active roles someone can be given. */
  roles: RoleOption[];
  /** Called after the role changed, so the page can reload its data. */
  onChanged: (role: string) => void;
}

/** Pick a new role for one person and save it. */
export function UserRolePanel({ user, roles, onChanged }: UserRolePanelProps) {
  const { token } = useAuth();
  const [role, setRole] = useState(user.role);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // The current role may have been deactivated since; still show it.
  const options = roles.some((r) => r.name === user.role)
    ? roles
    : [
        ...roles,
        {
          id: -1,
          name: user.role,
          description: null,
          is_system: false,
          status: "inactive",
        },
      ];

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || role === user.role) return;
    setError(null);
    setSaving(true);
    try {
      await updateRole(token, user.id, role);
      onChanged(role);
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : "Something went wrong. Try again.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="admin-box" onSubmit={handleSubmit} noValidate>
      {error && <Alert kind="error">{error}</Alert>}
      <div className="member-add">
        <SelectField
          label={`Role for ${user.name}`}
          name="role"
          value={role}
          options={options.map((r) => ({
            value: r.name,
            label: r.status === "active" ? r.name : `${r.name} (inactive)`,
            disabled: r.status !== "active",
          }))}
          hint={options.find((r) => r.name === role)?.description ?? undefined}
          onChange={(event) => setRole(event.target.value)}
        />
        <Button
          type="submit"
          loading={saving}
          loadingLabel="Saving…"
          disabled={role === user.role}
        >
          Save role
        </Button>
      </div>
    </form>
  );
}
