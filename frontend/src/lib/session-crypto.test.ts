import { beforeEach, describe, expect, it } from "vitest";

import { decryptApiKey, encryptApiKey } from "./session-crypto";

describe("encrypted API-key sessions", () => {
  beforeEach(() => {
    process.env.SESSION_SECRET = "a-development-test-secret-with-32-characters";
  });

  it("round trips without exposing plaintext", () => {
    const encrypted = encryptApiKey("rr_example-management-key");
    expect(encrypted).not.toContain("rr_example-management-key");
    expect(decryptApiKey(encrypted)).toBe("rr_example-management-key");
  });

  it("rejects a tampered authentication tag", () => {
    const encrypted = encryptApiKey("rr_example-management-key");
    const parts = encrypted.split(".");
    parts[1] = `${parts[1][0] === "A" ? "B" : "A"}${parts[1].slice(1)}`;
    expect(decryptApiKey(parts.join("."))).toBeNull();
  });

  it("rejects weak session secrets", () => {
    process.env.SESSION_SECRET = "too-short";
    expect(() => encryptApiKey("rr_example-management-key")).toThrow(/32/);
  });
});
