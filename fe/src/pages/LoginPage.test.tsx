import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { TOKEN_STORAGE_KEY } from "../auth/AuthContext";
import {
  apiResponse,
  emptyTicketList,
  mockFetch,
  mockPendingFetch,
  renderApp,
  sentBody,
} from "../test/utils";

const emailField = () => screen.getByLabelText(/email address/i);
const passwordField = () => screen.getByLabelText(/^password$/i);
const submit = () => screen.getByRole("button", { name: /^log in$/i });

async function fillAndSubmit(email: string, password: string) {
  const user = userEvent.setup();
  await user.type(emailField(), email);
  await user.type(passwordField(), password);
  await user.click(submit());
}

describe("LoginPage", () => {
  it("shows the form with a link to sign up", () => {
    renderApp("/login");

    expect(
      screen.getByRole("heading", { name: /log in to your account/i }),
    ).toBeInTheDocument();
    expect(emailField()).toHaveAttribute("type", "email");
    expect(emailField()).toHaveAttribute("autocomplete", "email");
    expect(passwordField()).toHaveAttribute("autocomplete", "current-password");
    expect(
      screen.getByRole("link", { name: /create an account/i }),
    ).toHaveAttribute("href", "/signup");
  });

  it("asks for both fields and focuses the first problem", async () => {
    const fetchMock = mockFetch();
    renderApp("/login");

    await userEvent.setup().click(submit());

    expect(screen.getByText(/enter your email address/i)).toBeInTheDocument();
    expect(screen.getByText(/enter your password/i)).toBeInTheDocument();
    expect(emailField()).toHaveFocus();
    expect(emailField()).toHaveAttribute("aria-invalid", "true");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("links each error to its field for screen readers", async () => {
    renderApp("/login");

    await userEvent.setup().click(submit());

    const message = screen.getByText(/enter your email address/i);
    expect(emailField()).toHaveAttribute("aria-describedby", message.id);
  });

  it("rejects an email that is not an email without calling the server", async () => {
    const fetchMock = mockFetch();
    renderApp("/login");

    await fillAndSubmit("not-an-email", "secret123");

    expect(screen.getByText(/enter a valid email/i)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("logs in, keeps the token and lands on the signed-in page", async () => {
    const fetchMock = mockFetch(
      apiResponse(200, "login successful", { idToken: "tok-abc" }),
      emptyTicketList(),
    );
    renderApp("/login");

    await fillAndSubmit("  ann@example.com ", "secret123");

    expect(
      await screen.findByRole("heading", { name: /my tickets/i }),
    ).toBeInTheDocument();
    expect(sessionStorage.getItem(TOKEN_STORAGE_KEY)).toBe("tok-abc");
    expect(sentBody(fetchMock)).toEqual({
      email: "ann@example.com",
      password: "secret123",
    });
  });

  it("shows the server's message when the details are wrong", async () => {
    mockFetch(apiResponse(401, "Invalid email or password"));
    renderApp("/login");

    await fillAndSubmit("ann@example.com", "wrong-password");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid email or password",
    );
    expect(sessionStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
    expect(submit()).toBeEnabled(); // can try again
  });

  it("explains when the server cannot be reached", async () => {
    mockFetch(new TypeError("Failed to fetch"));
    renderApp("/login");

    await fillAndSubmit("ann@example.com", "secret123");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /couldn't reach the server/i,
    );
  });

  it("shows progress and blocks a second click while logging in", async () => {
    const fetchMock = mockPendingFetch();
    renderApp("/login");

    await fillAndSubmit("ann@example.com", "secret123");

    const busy = await screen.findByRole("button", { name: /logging in/i });
    expect(busy).toBeDisabled();
    expect(busy).toHaveAttribute("aria-busy", "true");
    await userEvent.setup().click(busy);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("can show and hide the password", async () => {
    const user = userEvent.setup();
    renderApp("/login");
    expect(passwordField()).toHaveAttribute("type", "password");

    await user.click(screen.getByRole("button", { name: /show password/i }));
    expect(passwordField()).toHaveAttribute("type", "text");

    await user.click(screen.getByRole("button", { name: /hide password/i }));
    expect(passwordField()).toHaveAttribute("type", "password");
  });

  it("greets a new user coming from signup and fills in their email", () => {
    renderApp("/login", {
      notice: "Your account is ready. Log in to continue.",
      email: "new@example.com",
    });

    expect(screen.getByRole("status")).toHaveTextContent(/account is ready/i);
    expect(emailField()).toHaveValue("new@example.com");
  });

  it("sends people who are already logged in to the app", async () => {
    sessionStorage.setItem(TOKEN_STORAGE_KEY, "tok");
    mockFetch(emptyTicketList());
    renderApp("/login");

    await waitFor(() =>
      expect(
        screen.getByRole("heading", { name: /my tickets/i }),
      ).toBeInTheDocument(),
    );
  });
});
