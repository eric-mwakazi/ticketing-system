import { describe, expect, it } from "vitest";
import {
  compact,
  validateConfirmPassword,
  validateEmail,
  validateExistingPassword,
  validateName,
  validateNewPassword,
} from "./validation";

describe("validateName", () => {
  it("needs a name", () => {
    expect(validateName("")).toMatch(/enter your full name/i);
    expect(validateName("   ")).toMatch(/enter your full name/i);
  });

  it("accepts a normal name and rejects one over 100 characters", () => {
    expect(validateName("Ann Mwangi")).toBeUndefined();
    expect(validateName("a".repeat(100))).toBeUndefined();
    expect(validateName("a".repeat(101))).toMatch(/100 characters/);
  });
});

describe("validateEmail", () => {
  it("needs an email", () => {
    expect(validateEmail("")).toMatch(/enter your email/i);
  });

  it.each(["plain", "a@b", "a b@c.com", "@c.com", "a@.com"])(
    "rejects %s",
    (value) => {
      expect(validateEmail(value)).toMatch(/valid email/i);
    },
  );

  it.each(["ann@example.com", "  ann@example.com  ", "a.b+c@mail.co.ke"])(
    "accepts %s",
    (value) => {
      expect(validateEmail(value)).toBeUndefined();
    },
  );
});

describe("validateNewPassword", () => {
  it("follows the backend rules", () => {
    expect(validateNewPassword("")).toMatch(/create a password/i);
    expect(validateNewPassword("short")).toMatch(/at least 8/i);
    expect(validateNewPassword("12345678")).toBeUndefined();
    expect(validateNewPassword("a".repeat(72))).toBeUndefined();
    expect(validateNewPassword("a".repeat(73))).toMatch(/72 bytes/i);
  });

  it("counts bytes, not characters, like the server does", () => {
    // 37 two-byte characters = 74 bytes, but only 37 characters
    expect(validateNewPassword("é".repeat(37))).toMatch(/72 bytes/i);
    expect(validateNewPassword("é".repeat(36))).toBeUndefined();
  });
});

describe("validateExistingPassword", () => {
  it("only checks that something was typed", () => {
    expect(validateExistingPassword("")).toMatch(/enter your password/i);
    expect(validateExistingPassword("x")).toBeUndefined();
  });
});

describe("validateConfirmPassword", () => {
  it("must be present and match", () => {
    expect(validateConfirmPassword("secret123", "")).toMatch(/re-enter/i);
    expect(validateConfirmPassword("secret123", "secret124")).toMatch(
      /don't match/i,
    );
    expect(validateConfirmPassword("secret123", "secret123")).toBeUndefined();
  });
});

describe("compact", () => {
  it("drops fields without an error", () => {
    expect(compact({ a: "bad", b: undefined, c: "" })).toEqual({ a: "bad" });
  });
});
