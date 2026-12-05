import { describe, expect, it } from "vitest";
import { apiResponse, mockFetch, sentBody, sentHeaders } from "../test/utils";
import { login, logout, signup } from "./auth";
import { ApiError, NETWORK_ERROR_MESSAGE, request } from "./client";

describe("request", () => {
  it("returns the data from a successful response", async () => {
    mockFetch(apiResponse(200, "ok", { hello: "world" }));

    await expect(request("/api/thing")).resolves.toEqual({ hello: "world" });
  });

  it("sends a JSON body and the skey header", async () => {
    const fetchMock = mockFetch(apiResponse(200, "ok"));

    await request("/api/thing", {
      method: "POST",
      body: { a: 1 },
      token: "abc",
    });

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/thing");
    expect(init.method).toBe("POST");
    expect(sentBody(fetchMock)).toEqual({ a: 1 });
    expect(sentHeaders(fetchMock)).toMatchObject({
      "Content-Type": "application/json",
      skey: "abc",
    });
  });

  it("sends no skey header and no content type when there is nothing to send", async () => {
    const fetchMock = mockFetch(apiResponse(200, "ok"));

    await request("/api/thing");

    expect(sentHeaders(fetchMock)).not.toHaveProperty("skey");
    expect(sentHeaders(fetchMock)).not.toHaveProperty("Content-Type");
  });

  it("turns an error response into an ApiError with the server's message", async () => {
    mockFetch(apiResponse(409, "Email already in use"));

    const error = await request("/api/thing").catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 409,
      message: "Email already in use",
      fieldErrors: {},
    });
  });

  it("collects one message per field from validation errors", async () => {
    mockFetch(
      apiResponse(422, "validation failed", [
        { field: "email", message: "not valid" },
        { field: "email", message: "second message is ignored" },
        { field: "password", message: "too short" },
        { nonsense: true },
      ]),
    );

    const error = (await request("/api/thing").catch(
      (e: unknown) => e,
    )) as ApiError;

    expect(error.fieldErrors).toEqual({
      email: "not valid",
      password: "too short",
    });
  });

  it("explains a network failure", async () => {
    mockFetch(new TypeError("Failed to fetch"));

    const error = (await request("/api/thing").catch(
      (e: unknown) => e,
    )) as ApiError;

    expect(error.status).toBe(0);
    expect(error.message).toBe(NETWORK_ERROR_MESSAGE);
  });

  it("copes with a reply that is not JSON", async () => {
    mockFetch(new Response("<html>Bad gateway</html>", { status: 502 }));

    const error = (await request("/api/thing").catch(
      (e: unknown) => e,
    )) as ApiError;

    expect(error.status).toBe(502);
    expect(error.message).toMatch(/something went wrong \(error 502\)/i);
  });
});

describe("auth api", () => {
  it("signup posts the new user's details", async () => {
    const fetchMock = mockFetch(
      apiResponse(201, "user created", { id: 1, name: "Ann", email: "a@b.co" }),
    );

    const user = await signup({
      name: "Ann",
      email: "a@b.co",
      password: "password123",
    });

    expect(user.id).toBe(1);
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/auth/signup");
    expect(sentBody(fetchMock)).toEqual({
      name: "Ann",
      email: "a@b.co",
      password: "password123",
    });
  });

  it("login returns just the idToken", async () => {
    const fetchMock = mockFetch(
      apiResponse(200, "login successful", { idToken: "tok-123" }),
    );

    await expect(login("a@b.co", "password123")).resolves.toBe("tok-123");
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/auth/login");
    expect(sentBody(fetchMock)).toEqual({
      email: "a@b.co",
      password: "password123",
    });
  });

  it("logout sends the token in the skey header", async () => {
    const fetchMock = mockFetch(apiResponse(200, "logged out"));

    await logout("tok-123");

    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/auth/logout");
    expect(sentHeaders(fetchMock)).toMatchObject({ skey: "tok-123" });
  });
});
