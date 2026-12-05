import { useRef, useState, type FormEvent, type RefObject } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { signup } from "../api/auth";
import { Alert } from "../components/Alert";
import { AuthLayout } from "../components/AuthLayout";
import { Button } from "../components/Button";
import { TextField } from "../components/TextField";
import {
  PASSWORD_MAX_BYTES,
  PASSWORD_MIN_LENGTH,
  compact,
  validateConfirmPassword,
  validateEmail,
  validateName,
  validateNewPassword,
  type Errors,
} from "../lib/validation";

type Field = "name" | "email" | "password" | "confirm";

export function SignupPage() {
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<Errors<Field>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const nameRef = useRef<HTMLInputElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const confirmRef = useRef<HTMLInputElement>(null);

  /** Moves focus to the first field (top to bottom) that has an error. */
  function focusFirst(found: Errors<Field>) {
    const order: [Field, RefObject<HTMLInputElement | null>][] = [
      ["name", nameRef],
      ["email", emailRef],
      ["password", passwordRef],
      ["confirm", confirmRef],
    ];
    order.find(([field]) => found[field])?.[1].current?.focus();
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const found = compact<Field>({
      name: validateName(name),
      email: validateEmail(email),
      password: validateNewPassword(password),
      confirm: validateConfirmPassword(password, confirm),
    });
    setErrors(found);
    if (Object.keys(found).length > 0) return focusFirst(found);

    setSubmitting(true);
    try {
      await signup({
        name: name.trim(),
        email: email.trim(),
        password,
      });
      navigate("/login", {
        replace: true,
        state: {
          notice: "Your account is ready. Log in to continue.",
          email: email.trim(),
        },
      });
    } catch (error) {
      setSubmitting(false);
      if (error instanceof ApiError && error.status === 409) {
        const taken: Errors<Field> = {
          email: "An account with this email already exists. Log in instead.",
        };
        setErrors(taken);
        focusFirst(taken);
      } else if (
        error instanceof ApiError &&
        Object.keys(error.fieldErrors).length > 0
      ) {
        // The server found problems the page did not: show them on the fields.
        const fromServer = compact<Field>({
          name: error.fieldErrors["name"],
          email: error.fieldErrors["email"],
          password: error.fieldErrors["password"],
        });
        setErrors(fromServer);
        if (Object.keys(fromServer).length > 0) focusFirst(fromServer);
        else setFormError(error.message);
      } else {
        setFormError(
          error instanceof ApiError
            ? error.message
            : "Something went wrong. Please try again.",
        );
      }
    }
  }

  return (
    <AuthLayout
      eyebrow="Get started"
      title="Create your account"
      subtitle="It only takes a minute. Then you can raise and track tickets."
      footer={
        <>
          Already have an account?{" "}
          <Link className="link" to="/login">
            Log in
          </Link>
        </>
      }
    >
      <form className="auth__form" onSubmit={handleSubmit} noValidate>
        {formError && <Alert kind="error">{formError}</Alert>}

        <TextField
          ref={nameRef}
          label="Full name"
          name="name"
          autoComplete="name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          error={errors.name}
        />
        <TextField
          ref={emailRef}
          label="Email address"
          name="email"
          type="email"
          autoComplete="email"
          inputMode="email"
          autoCapitalize="none"
          spellCheck={false}
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={errors.email}
        />
        <TextField
          ref={passwordRef}
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          hint={`${PASSWORD_MIN_LENGTH} to ${PASSWORD_MAX_BYTES} characters.`}
          error={errors.password}
        />
        <TextField
          ref={confirmRef}
          label="Confirm password"
          name="confirm"
          type="password"
          autoComplete="new-password"
          value={confirm}
          onChange={(event) => setConfirm(event.target.value)}
          error={errors.confirm}
        />

        <Button
          type="submit"
          block
          loading={submitting}
          loadingLabel="Creating account…"
        >
          Create account
        </Button>
      </form>
    </AuthLayout>
  );
}
