/**
 * Form checks that mirror the backend's rules, so people get instant
 * feedback. The backend still validates everything itself.
 */

export const PASSWORD_MIN_LENGTH = 8;
export const PASSWORD_MAX_BYTES = 72; // bcrypt ignores anything longer
export const NAME_MAX_LENGTH = 100;

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function validateName(value: string): string | undefined {
  const name = value.trim();
  if (!name) return "Enter your full name.";
  if (name.length > NAME_MAX_LENGTH) {
    return `Use ${NAME_MAX_LENGTH} characters or fewer.`;
  }
  return undefined;
}

export function validateEmail(value: string): string | undefined {
  const email = value.trim();
  if (!email) return "Enter your email address.";
  if (!EMAIL_PATTERN.test(email)) return "Enter a valid email address.";
  return undefined;
}

/** For signup: the new password must meet the backend's rules. */
export function validateNewPassword(value: string): string | undefined {
  if (!value) return "Create a password.";
  if (value.length < PASSWORD_MIN_LENGTH) {
    return `Use at least ${PASSWORD_MIN_LENGTH} characters.`;
  }
  if (new TextEncoder().encode(value).length > PASSWORD_MAX_BYTES) {
    return `Use ${PASSWORD_MAX_BYTES} bytes or fewer (long passwords with emoji or accents count extra).`;
  }
  return undefined;
}

/** For login: only check something was typed; the server decides the rest. */
export function validateExistingPassword(value: string): string | undefined {
  return value ? undefined : "Enter your password.";
}

export function validateConfirmPassword(
  password: string,
  confirm: string,
): string | undefined {
  if (!confirm) return "Re-enter your password.";
  if (confirm !== password) return "The passwords don't match.";
  return undefined;
}

export type Errors<K extends string> = Partial<Record<K, string>>;

/** Drops the entries that have no error. */
export function compact<K extends string>(errors: Errors<K>): Errors<K> {
  return Object.fromEntries(
    Object.entries(errors).filter(([, message]) => Boolean(message)),
  ) as Errors<K>;
}
