import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import {
  apiResponse,
  mockFetch,
  mockPendingFetch,
  renderApp,
  sentBody,
} from "../test/utils";

const nameField = () => screen.getByLabelText(/full name/i);
const emailField = () => screen.getByLabelText(/email address/i);
const passwordField = () => screen.getByLabelText(/^password$/i);
const confirmField = () => screen.getByLabelText(/confirm password/i);
const submit = () => screen.getByRole("button", { name: /create account/i });

interface Details {
  name: string;
  email: string;
  password: string;
  confirm: string;
}

const VALID: Details = {
  name: "Ann Mwangi",
  email: "ann@example.com",
  password: "secret123",
  confirm: "secret123",
};

async function fill(overrides: Partial<Details> = {}) {
  const values = { ...VALID, ...overrides };
  const user = userEvent.setup();
  if (values.name) await user.type(nameField(), values.name);
  if (values.email) await user.type(emailField(), values.email);
  if (values.password) await user.type(passwordField(), values.password);
  if (values.confirm) await user.type(confirmField(), values.confirm);
  return user;
}

async function fillAndSubmit(overrides: Partial<Details> = {}) {
  const user = await fill(overrides);
  await user.click(submit());
}

describe("SignupPage", () => {
  it("shows the form with a link to log in", () => {
    renderApp("/signup");

    expect(
      screen.getByRole("heading", { name: /create your account/i }),
    ).toBeInTheDocument();
    expect(nameField()).toHaveAttribute("autocomplete", "name");
    expect(emailField()).toHaveAttribute("type", "email");
    expect(passwordField()).toHaveAttribute("autocomplete", "new-password");
    expect(screen.getByText(/8 to 72 characters/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /^log in$/i })).toHaveAttribute(
      "href",
      "/login",
    );
  });

  it("asks for every field and focuses the first one", async () => {
    const fetchMock = mockFetch();
    renderApp("/signup");

    await userEvent.setup().click(submit());

    expect(screen.getByText(/enter your full name/i)).toBeInTheDocument();
    expect(screen.getByText(/enter your email address/i)).toBeInTheDocument();
    expect(screen.getByText(/create a password/i)).toBeInTheDocument();
    expect(screen.getByText(/re-enter your password/i)).toBeInTheDocument();
    expect(nameField()).toHaveFocus();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("focuses the first field that is wrong, not always the first field", async () => {
    mockFetch();
    renderApp("/signup");

    await fillAndSubmit({ email: "nope" });

    expect(screen.getByText(/enter a valid email/i)).toBeInTheDocument();
    expect(emailField()).toHaveFocus();
  });

  it("rejects a short password", async () => {
    const fetchMock = mockFetch();
    renderApp("/signup");

    await fillAndSubmit({ password: "short", confirm: "short" });

    expect(screen.getByText(/at least 8 characters/i)).toBeInTheDocument();
    expect(passwordField()).toHaveFocus();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects passwords that do not match", async () => {
    const fetchMock = mockFetch();
    renderApp("/signup");

    await fillAndSubmit({ confirm: "secret124" });

    expect(screen.getByText(/passwords don't match/i)).toBeInTheDocument();
    expect(confirmField()).toHaveFocus();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("creates the account and sends you to log in with a welcome note", async () => {
    const fetchMock = mockFetch(
      apiResponse(201, "user created", {
        id: 1,
        name: "Ann Mwangi",
        email: "ann@example.com",
      }),
    );
    renderApp("/signup");

    await fillAndSubmit({ name: "  Ann Mwangi ", email: " ann@example.com " });

    expect(
      await screen.findByRole("heading", { name: /log in to your account/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/account is ready/i);
    expect(screen.getByLabelText(/email address/i)).toHaveValue(
      "ann@example.com",
    );
    // trimmed, and the confirmation is never sent
    expect(sentBody(fetchMock)).toEqual({
      name: "Ann Mwangi",
      email: "ann@example.com",
      password: "secret123",
    });
  });

  it("says so when the email is already registered", async () => {
    mockFetch(apiResponse(409, "Email already in use"));
    renderApp("/signup");

    await fillAndSubmit();

    expect(
      await screen.findByText(/an account with this email already exists/i),
    ).toBeInTheDocument();
    expect(emailField()).toHaveFocus();
    expect(emailField()).toHaveAttribute("aria-invalid", "true");
  });

  it("shows the server's field errors next to the fields", async () => {
    mockFetch(
      apiResponse(422, "validation failed", [
        { field: "email", message: "value is not a valid email address" },
        {
          field: "password",
          message: "String should have at least 8 characters",
        },
      ]),
    );
    renderApp("/signup");

    await fillAndSubmit();

    expect(
      await screen.findByText(/value is not a valid email address/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/at least 8 characters/i)).toBeInTheDocument();
    expect(emailField()).toHaveFocus();
  });

  it("shows other server errors in an alert", async () => {
    mockFetch(apiResponse(500, "Internal Server Error"));
    renderApp("/signup");

    await fillAndSubmit();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Internal Server Error",
    );
    expect(submit()).toBeEnabled();
  });

  it("explains when the server cannot be reached", async () => {
    mockFetch(new TypeError("Failed to fetch"));
    renderApp("/signup");

    await fillAndSubmit();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /couldn't reach the server/i,
    );
  });

  it("shows progress and blocks a second click while creating the account", async () => {
    const fetchMock = mockPendingFetch();
    renderApp("/signup");

    await fillAndSubmit();

    const busy = await screen.findByRole("button", {
      name: /creating account/i,
    });
    expect(busy).toBeDisabled();
    await userEvent.setup().click(busy);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("can show each password field separately", async () => {
    const user = userEvent.setup();
    renderApp("/signup");

    const [showPassword] = screen.getAllByRole("button", {
      name: /show password/i,
    });
    await user.click(showPassword as HTMLElement);

    expect(passwordField()).toHaveAttribute("type", "text");
    expect(confirmField()).toHaveAttribute("type", "password");
  });
});
