/**
 * Small wrapper around fetch for the backend's JSON API.
 *
 * Every backend response looks like {code, status, message, data?}. Errors
 * are turned into an ApiError carrying a readable message and, for
 * validation failures, a message per field.
 */

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export type FieldErrors = Record<string, string>;

export class ApiError extends Error {
  readonly status: number;
  readonly fieldErrors: FieldErrors;

  constructor(status: number, message: string, fieldErrors: FieldErrors = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

interface Envelope<T> {
  code?: number;
  status?: string;
  message?: string;
  data?: T;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  /** Sent as JSON, or as multipart when it is a FormData (file uploads). */
  body?: unknown;
  /** The idToken from login, sent in the `skey` header. */
  token?: string | null;
}

export const NETWORK_ERROR_MESSAGE =
  "We couldn't reach the server. Check your connection and try again.";

/**
 * Called when the server rejects a logged-in request with 401 (the token
 * expired or was revoked). The auth provider uses it to end the session.
 */
let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler;
}

/** The backend lists validation problems as [{field, message}, ...]. */
function fieldErrorsFrom(data: unknown): FieldErrors {
  const errors: FieldErrors = {};
  if (!Array.isArray(data)) return errors;
  for (const item of data) {
    if (
      item &&
      typeof item === "object" &&
      "field" in item &&
      "message" in item &&
      typeof item.field === "string" &&
      typeof item.message === "string" &&
      !(item.field in errors)
    ) {
      errors[item.field] = item.message;
    }
  }
  return errors;
}

export async function request<T>(
  path: string,
  { method = "GET", body, token }: RequestOptions = {},
): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  const isForm = typeof FormData !== "undefined" && body instanceof FormData;
  // For FormData the browser sets the multipart Content-Type itself.
  if (body !== undefined && !isForm)
    headers["Content-Type"] = "application/json";
  if (token) headers["skey"] = token;

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method,
      headers,
      body:
        body === undefined
          ? undefined
          : isForm
            ? (body as FormData)
            : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, NETWORK_ERROR_MESSAGE);
  }

  let envelope: Envelope<T> | null = null;
  try {
    envelope = (await response.json()) as Envelope<T>;
  } catch {
    envelope = null; // not JSON, for example a proxy error page
  }

  if (!response.ok) {
    if (response.status === 401 && token) unauthorizedHandler?.();
    throw new ApiError(
      response.status,
      envelope?.message ??
        `Something went wrong (error ${response.status}). Please try again.`,
      fieldErrorsFrom(envelope?.data),
    );
  }
  return (envelope?.data ?? (undefined as T)) as T;
}
