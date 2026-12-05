import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi, type Mock } from "vitest";
import { App } from "../App";
import { AuthProvider, TOKEN_STORAGE_KEY } from "../auth/AuthContext";

/** Renders the whole app (router + auth) starting at `path`. */
export function renderApp(path = "/login", state?: Record<string, unknown>) {
  return render(
    <MemoryRouter initialEntries={[{ pathname: path, state }]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
}

/** What the backend returns: {code, status, message, data?}. */
export function apiResponse(
  httpStatus: number,
  message: string,
  data?: unknown,
): Response {
  const ok = httpStatus < 400;
  return new Response(
    JSON.stringify({
      code: httpStatus,
      status: ok ? "success" : "error",
      message,
      ...(data === undefined ? {} : { data }),
    }),
    { status: httpStatus, headers: { "Content-Type": "application/json" } },
  );
}

/** The ticket list the signed-in page loads first. */
export function emptyTicketList(): Response {
  return apiResponse(200, "tickets", {
    total: 0,
    limit: 200,
    offset: 0,
    tickets: [],
  });
}

/**
 * Requests the app makes on its own once someone is logged in. They get a
 * fixed answer, so a test's queued responses go to the calls it cares about.
 */
function backgroundResponse(url: string): Response | null {
  if (url.endsWith("/api/auth/me")) {
    return apiResponse(200, "current user", {
      id: 1,
      name: "Test",
      email: "user@example.com",
      role: "customer",
    });
  }
  if (url.endsWith("/api/notifications/unread-count")) {
    return apiResponse(200, "unread count", { unread: 0 });
  }
  return null;
}

/** The calls made to one address, in order, as [url, init]. */
export function callsTo(fetchMock: Mock, url: string): [string, RequestInit][] {
  return (fetchMock.mock.calls as [string, RequestInit][]).filter(
    ([called]) => called === url,
  );
}

/** Replaces fetch with a mock that returns the given responses in order. */
export function mockFetch(...responses: (Response | Error)[]): Mock {
  const queue = [...responses];
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const background = backgroundResponse(String(input));
    if (background) return background;
    const next = queue.shift();
    if (next === undefined) throw new Error("Unexpected extra fetch call");
    if (next instanceof Error) throw next;
    return next;
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** A fetch that never answers, to look at the "loading" state. */
export function mockPendingFetch(): Mock {
  const fetchMock = vi.fn(() => new Promise<Response>(() => {}));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export function signedIn(token = "test-token") {
  sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
}

/** Parses the JSON body of the nth fetch call. */
export function sentBody(fetchMock: Mock, call = 0): unknown {
  const init = fetchMock.mock.calls[call]?.[1] as RequestInit | undefined;
  return JSON.parse(String(init?.body));
}

export function sentHeaders(fetchMock: Mock, call = 0): Record<string, string> {
  const init = fetchMock.mock.calls[call]?.[1] as RequestInit | undefined;
  return (init?.headers ?? {}) as Record<string, string>;
}
