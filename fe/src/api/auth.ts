import { request } from "./client";

export interface SignupPayload {
  name: string;
  email: string;
  password: string;
}

export interface SignedUpUser {
  id: number;
  name: string;
  email: string;
}

export function signup(payload: SignupPayload): Promise<SignedUpUser> {
  return request<SignedUpUser>("/api/auth/signup", {
    method: "POST",
    body: payload,
  });
}

/** Logs in and returns the idToken to send as `skey` on later requests. */
export async function login(email: string, password: string): Promise<string> {
  const data = await request<{ idToken: string }>("/api/auth/login", {
    method: "POST",
    body: { email, password },
  });
  return data.idToken;
}

export function logout(token: string): Promise<void> {
  return request<void>("/api/auth/logout", { method: "POST", token });
}

export interface Me {
  id: number;
  name: string;
  email: string;
  /** "customer", "support", "admin", or a custom role. */
  role: string;
}

/** Who the token belongs to. */
export function fetchMe(token: string): Promise<Me> {
  return request<Me>("/api/auth/me", { token });
}
