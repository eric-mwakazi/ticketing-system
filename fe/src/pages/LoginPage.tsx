import { useRef, useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router-dom";
import { ApiError } from "../api/client";
import { login } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { AuthLayout } from "../components/AuthLayout";
import { Button } from "../components/Button";
import { TextField } from "../components/TextField";
import {
  compact,
  validateEmail,
  validateExistingPassword,
  type Errors,
} from "../lib/validation";

/** What the signup page passes along after an account is created. */
interface LoginLocationState {
  notice?: string;
  email?: string;
}

type Field = "email" | "password";

export function LoginPage() {
  const { signIn } = useAuth();
  const state = useLocation().state as LoginLocationState | null;

  const [email, setEmail] = useState(state?.email ?? "");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Errors<Field>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const found = compact<Field>({
      email: validateEmail(email),
      password: validateExistingPassword(password),
    });
    setErrors(found);
    if (found.email) return emailRef.current?.focus();
    if (found.password) return passwordRef.current?.focus();

    setSubmitting(true);
    try {
      const token = await login(email.trim(), password);
      signIn(token); // the route guard then sends you to the app
    } catch (error) {
      setFormError(
        error instanceof ApiError
          ? error.message
          : "Something went wrong. Please try again.",
      );
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout
      eyebrow="Welcome back"
      title="Log in to your account"
      subtitle="Pick up where you left off and see where your tickets stand."
      footer={
        <>
          New here?{" "}
          <Link className="link" to="/signup">
            Create an account
          </Link>
        </>
      }
    >
      <form className="auth__form" onSubmit={handleSubmit} noValidate>
        {state?.notice && <Alert kind="success">{state.notice}</Alert>}
        {formError && <Alert kind="error">{formError}</Alert>}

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
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={errors.password}
        />

        <Button
          type="submit"
          block
          loading={submitting}
          loadingLabel="Logging in…"
        >
          Log in
        </Button>
      </form>
    </AuthLayout>
  );
}
