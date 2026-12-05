import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { TOKEN_STORAGE_KEY } from "./auth/AuthContext";
import {
  apiResponse,
  emptyTicketList,
  mockFetch,
  renderApp,
  sentHeaders,
  signedIn,
} from "./test/utils";

describe("routing", () => {
  it("sends logged-out visitors from the app to the login page", () => {
    renderApp("/");

    expect(
      screen.getByRole("heading", { name: /log in to your account/i }),
    ).toBeInTheDocument();
  });

  it("sends unknown addresses to the login page when logged out", () => {
    renderApp("/no/such/page");

    expect(
      screen.getByRole("heading", { name: /log in to your account/i }),
    ).toBeInTheDocument();
  });

  it("lets a logged-in user see the app, not the signup page", async () => {
    signedIn();
    mockFetch(emptyTicketList());
    renderApp("/signup");

    expect(
      await screen.findByRole("heading", { name: /my tickets/i }),
    ).toBeInTheDocument();
  });

  it("moves between login and signup with the footer links", async () => {
    const user = userEvent.setup();
    renderApp("/login");

    await user.click(screen.getByRole("link", { name: /create an account/i }));
    expect(
      screen.getByRole("heading", { name: /create your account/i }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: /^log in$/i }));
    expect(
      screen.getByRole("heading", { name: /log in to your account/i }),
    ).toBeInTheDocument();
  });
});

describe("logging out", () => {
  it("revokes the token on the server and returns to the login page", async () => {
    signedIn("tok-xyz");
    const fetchMock = mockFetch(
      emptyTicketList(),
      apiResponse(200, "logged out"),
    );
    renderApp("/");

    await userEvent
      .setup()
      .click(await screen.findByRole("button", { name: /log out/i }));

    expect(
      await screen.findByRole("heading", { name: /log in to your account/i }),
    ).toBeInTheDocument();
    // call 0 is the ticket list the page loaded; call 1 is the logout
    expect(fetchMock.mock.calls[1]?.[0]).toBe("/api/auth/logout");
    expect(sentHeaders(fetchMock, 1)).toMatchObject({ skey: "tok-xyz" });
    expect(sessionStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
  });

  it("still logs out locally when the server cannot be reached", async () => {
    signedIn();
    mockFetch(emptyTicketList(), new TypeError("Failed to fetch"));
    renderApp("/");

    await userEvent
      .setup()
      .click(await screen.findByRole("button", { name: /log out/i }));

    await waitFor(() =>
      expect(
        screen.getByRole("heading", { name: /log in to your account/i }),
      ).toBeInTheDocument(),
    );
    expect(sessionStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
  });
});
