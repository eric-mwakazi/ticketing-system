import { useRef, useState, type FormEvent } from "react";
import { createPerson, type RoleOption } from "../api/admin";
import { ApiError } from "../api/client";
import type { DirectoryTeam, DirectoryUser } from "../api/directory";
import { useAuth } from "../auth/AuthContext";
import { generatePassword } from "../lib/password";
import {
  compact,
  validateEmail,
  validateName,
  validateNewPassword,
  type Errors,
} from "../lib/validation";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { SelectField } from "./SelectField";
import { TextField } from "./TextField";

const MAX_TEAMS = 4;

type Field = "name" | "email" | "password";

interface AddPersonFormProps {
  roles: RoleOption[];
  /** Only active teams can be given to someone. */
  teams: DirectoryTeam[];
  onCreated: (person: DirectoryUser) => void;
  onCancel: () => void;
}

/** Admin: add a person with a password, a role and (optionally) teams. */
export function AddPersonForm({
  roles,
  teams,
  onCreated,
  onCancel,
}: AddPersonFormProps) {
  const { token } = useAuth();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [generated, setGenerated] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [role, setRole] = useState(
    roles.some((r) => r.name === "customer")
      ? "customer"
      : (roles[0]?.name ?? ""),
  );
  const [teamIds, setTeamIds] = useState<number[]>([]);
  const [errors, setErrors] = useState<Errors<Field>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const nameRef = useRef<HTMLInputElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);

  function makePassword() {
    const next = generatePassword();
    setPassword(next);
    setGenerated(next);
    setCopied(false);
  }

  async function copyPassword() {
    if (!generated) return;
    try {
      await navigator.clipboard.writeText(generated);
      setCopied(true);
    } catch {
      setCopied(false); // the password is still shown, so it can be copied by hand
    }
  }

  function toggleTeam(id: number) {
    setTeamIds((current) =>
      current.includes(id) ? current.filter((t) => t !== id) : [...current, id],
    );
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    const found = compact<Field>({
      name: validateName(name),
      email: validateEmail(email),
      password: validateNewPassword(password),
    });
    setErrors(found);
    if (found.name) return nameRef.current?.focus();
    if (found.email) return emailRef.current?.focus();
    if (found.password) return passwordRef.current?.focus();
    if (!token) return;

    setSubmitting(true);
    try {
      const person = await createPerson(token, {
        name: name.trim(),
        email: email.trim(),
        password,
        role,
        team_ids: teamIds,
      });
      onCreated(person);
    } catch (error) {
      setSubmitting(false);
      if (
        error instanceof ApiError &&
        error.status === 409 &&
        /email/i.test(error.message)
      ) {
        setErrors({ email: "Someone already has an account with this email." });
        emailRef.current?.focus();
        return;
      }
      if (
        error instanceof ApiError &&
        Object.keys(error.fieldErrors).length > 0
      ) {
        setErrors(
          compact<Field>({
            name: error.fieldErrors["name"],
            email: error.fieldErrors["email"],
            password: error.fieldErrors["password"],
          }),
        );
        return;
      }
      setFormError(
        error instanceof ApiError
          ? error.message
          : "Something went wrong. Please try again.",
      );
    }
  }

  return (
    <form className="panel add-form" onSubmit={handleSubmit} noValidate>
      <h2 className="panel__title">Add a person</h2>
      {formError && <Alert kind="error">{formError}</Alert>}

      <div className="add-form__grid">
        <TextField
          ref={nameRef}
          label="Full name"
          name="name"
          autoComplete="off"
          value={name}
          onChange={(event) => setName(event.target.value)}
          error={errors.name}
        />
        <TextField
          ref={emailRef}
          label="Email address"
          name="email"
          type="email"
          autoComplete="off"
          inputMode="email"
          autoCapitalize="none"
          spellCheck={false}
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={errors.email}
        />
      </div>

      <div className="add-form__password">
        <TextField
          ref={passwordRef}
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(event) => {
            setPassword(event.target.value);
            setGenerated(null);
          }}
          hint="8 to 72 characters. They can log in with it straight away, so pass it on securely."
          error={errors.password}
        />
        <Button variant="outline" onClick={makePassword}>
          Generate one
        </Button>
      </div>
      {generated && (
        <p className="generated" role="status">
          Password: <code className="generated__code">{generated}</code>
          <button type="button" className="linkbutton" onClick={copyPassword}>
            {copied ? "Copied" : "Copy"}
          </button>
        </p>
      )}

      <SelectField
        label="Role"
        value={role}
        options={roles.map((r) => ({
          value: r.name,
          label: r.description ? `${r.name}: ${r.description}` : r.name,
        }))}
        onChange={(event) => setRole(event.target.value)}
        hint="Only admins, support and the roles you add can do more than raise tickets."
      />

      <fieldset className="checks">
        <legend className="field__label">
          Teams (optional, up to {MAX_TEAMS})
        </legend>
        {teams.length === 0 ? (
          <p className="field__hint">There are no active teams yet.</p>
        ) : (
          <div className="checks__list">
            {teams.map((team) => {
              const checked = teamIds.includes(team.id);
              return (
                <label key={team.id} className="check">
                  <input
                    type="checkbox"
                    checked={checked}
                    disabled={!checked && teamIds.length >= MAX_TEAMS}
                    onChange={() => toggleTeam(team.id)}
                  />
                  <span className="ticket__team">{team.name}</span>
                </label>
              );
            })}
          </div>
        )}
      </fieldset>

      <div className="wizard__actions">
        <Button variant="outline" onClick={onCancel} disabled={submitting}>
          Cancel
        </Button>
        <Button type="submit" loading={submitting} loadingLabel="Adding…">
          Add person
        </Button>
      </div>
    </form>
  );
}
