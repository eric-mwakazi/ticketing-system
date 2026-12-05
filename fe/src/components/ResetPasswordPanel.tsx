import { useRef, useState, type FormEvent } from "react";
import { resetPassword } from "../api/admin";
import { ApiError } from "../api/client";
import type { DirectoryUser } from "../api/directory";
import { useAuth } from "../auth/AuthContext";
import { generatePassword } from "../lib/password";
import { validateNewPassword } from "../lib/validation";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { TextField } from "./TextField";

interface ResetPasswordPanelProps {
  user: DirectoryUser;
  /** Called after the password was changed. */
  onDone: () => void;
  onCancel: () => void;
}

/** Set a new password for someone, typed in or generated. */
export function ResetPasswordPanel({
  user,
  onDone,
  onCancel,
}: ResetPasswordPanelProps) {
  const { token } = useAuth();
  const [password, setPassword] = useState("");
  const [generated, setGenerated] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const passwordRef = useRef<HTMLInputElement>(null);

  function makePassword() {
    const next = generatePassword();
    setPassword(next);
    setGenerated(next);
    setCopied(false);
    setFieldError(undefined);
  }

  async function copyPassword() {
    if (!generated) return;
    try {
      await navigator.clipboard.writeText(generated);
      setCopied(true);
    } catch {
      setCopied(false); // still on screen, so it can be copied by hand
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    const problem = validateNewPassword(password);
    setFieldError(problem);
    if (problem) {
      passwordRef.current?.focus();
      return;
    }
    if (!token) return;
    setSaving(true);
    try {
      await resetPassword(token, user.id, password);
      setSaved(true);
    } catch (e) {
      if (e instanceof ApiError && e.fieldErrors["password"]) {
        setFieldError(e.fieldErrors["password"]);
      } else {
        setFormError(
          e instanceof ApiError
            ? e.message
            : "Something went wrong. Please try again.",
        );
      }
    } finally {
      setSaving(false);
    }
  }

  if (saved) {
    return (
      <div className="admin-box">
        <Alert kind="success">
          {user.name}'s password was changed and they were logged out
          everywhere. Pass the new password on securely.
        </Alert>
        {generated && (
          <p className="generated" role="status">
            Password: <code className="generated__code">{generated}</code>
            <button type="button" className="linkbutton" onClick={copyPassword}>
              {copied ? "Copied" : "Copy"}
            </button>
          </p>
        )}
        <div className="actions__row">
          <Button variant="outline" onClick={onDone}>
            Done
          </Button>
        </div>
      </div>
    );
  }

  return (
    <form className="admin-box" onSubmit={handleSubmit} noValidate>
      {formError && <Alert kind="error">{formError}</Alert>}
      <div className="add-form__password">
        <TextField
          ref={passwordRef}
          label={`New password for ${user.name}`}
          name="new-password"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(event) => {
            setPassword(event.target.value);
            setGenerated(null);
          }}
          hint="8 to 72 characters. They will be logged out and need this to log in again."
          error={fieldError}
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
      <div className="actions__row">
        <Button type="submit" loading={saving} loadingLabel="Saving…">
          Set password
        </Button>
        <Button variant="outline" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
