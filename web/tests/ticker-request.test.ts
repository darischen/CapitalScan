import { randomBytes, scryptSync } from "node:crypto";

import { afterEach, describe, expect, it, vi } from "vitest";

import { Window, clientKey, verifyPassword } from "@/lib/tickerRequest";
import { normalizeSymbol } from "@/lib/tickerSymbol";

/**
 * ADR 212: the site's one write path. The tests that matter are the ways it
 * could open up: a hash that fails open, a limiter that forgets, a symbol
 * that slips past the database's CHECK, and a route that writes before it
 * checks.
 */

const PASSWORD = "correct-horse-battery-staple";

function hashOf(password: string, N = 1024): string {
  const salt = randomBytes(16);
  const hash = scryptSync(password, salt, 32, { N, r: 8, p: 1 });
  return `scrypt$${N}$8$1$${salt.toString("base64")}$${hash.toString("base64")}`;
}

describe("verifyPassword", () => {
  const stored = hashOf(PASSWORD);

  it("accepts the password the hash was made from", () => {
    expect(verifyPassword(stored, PASSWORD)).toBe(true);
  });

  it("is case sensitive and exact", () => {
    expect(verifyPassword(stored, PASSWORD.toUpperCase())).toBe(false);
    expect(verifyPassword(stored, `${PASSWORD} `)).toBe(false);
    expect(verifyPassword(stored, "")).toBe(false);
  });

  it.each([
    ["unset", undefined],
    ["empty", ""],
    ["the plain password instead of a hash", PASSWORD],
    ["a wrong scheme", stored.replace("scrypt", "md5")],
    ["a truncated hash", stored.split("$").slice(0, 5).join("$")],
    ["a zero cost", stored.replace(/^scrypt\$\d+/, "scrypt$0")],
  ])("fails closed on %s", (_label, value) => {
    expect(verifyPassword(value as string | undefined, PASSWORD)).toBe(false);
  });
});

describe("Window", () => {
  it("fills at its limit and empties after its span", () => {
    const w = new Window(2, 1000);
    w.add("a", 0);
    expect(w.full("a", 10)).toBe(false);
    w.add("a", 20);
    expect(w.full("a", 30)).toBe(true);
    expect(w.full("b", 30)).toBe(false);
    expect(w.full("a", 1021)).toBe(false);
  });
});

describe("clientKey", () => {
  it("takes the first forwarded hop and buckets the anonymous together", () => {
    expect(clientKey("203.0.113.7, 100.64.0.1")).toBe("203.0.113.7");
    expect(clientKey(null)).toBe("unknown");
    expect(clientKey("")).toBe("unknown");
  });
});

describe("normalizeSymbol", () => {
  it.each([
    ["crsr", "CRSR"],
    [" brk-b ", "BRK-B"],
    ["^rut", "^RUT"],
    ["BF.B", "BF.B"],
  ])("accepts %s as %s", (raw, want) => {
    expect(normalizeSymbol(raw)).toBe(want);
  });

  it.each(["", "1ABC", "TOOLONGSYMBOL", "AB CD", "DROP;--", "A'B"])(
    "rejects %s",
    (raw) => {
      expect(normalizeSymbol(raw)).toBeNull();
    },
  );
});

describe("POST /api/ticker-requests", () => {
  afterEach(() => {
    vi.resetModules();
    vi.unstubAllEnvs();
    vi.doUnmock("pg");
  });

  async function route(inserts: unknown[][]) {
    // The file imports `@/lib/tickerRequest` at the top for the unit tests,
    // so the cached copy holds the real `pg`. Drop it before mocking.
    vi.resetModules();
    vi.doMock("pg", () => ({
      Pool: class {
        on() {}
        async query(_sql: string, values: unknown[]) {
          inserts.push(values);
          return { rows: [] };
        }
      },
    }));
    vi.stubEnv("DATABASE_URL_REQUESTS", "postgresql://requests@localhost/x");
    vi.stubEnv("TICKER_REQUEST_PASSWORD_HASH", hashOf(PASSWORD));
    return import("@/app/api/ticker-requests/route");
  }

  const post = (body: unknown, ip = "198.51.100.1") =>
    new Request("http://x/api/ticker-requests", {
      method: "POST",
      headers: { "content-type": "application/json", "x-forwarded-for": ip },
      body: JSON.stringify(body),
    });

  it("queues a symbol with the right password", async () => {
    const inserts: unknown[][] = [];
    const { POST } = await route(inserts);
    const res = await POST(post({ symbol: "crsr", password: PASSWORD }));
    expect(res.status).toBe(202);
    expect(inserts).toEqual([["CRSR"]]);
  });

  it("writes nothing with a wrong password", async () => {
    const inserts: unknown[][] = [];
    const { POST } = await route(inserts);
    const res = await POST(post({ symbol: "CRSR", password: "nope" }));
    expect(res.status).toBe(401);
    expect(inserts).toEqual([]);
  });

  it("blocks a client after five wrong passwords, even when the sixth is right", async () => {
    const inserts: unknown[][] = [];
    const { POST } = await route(inserts);
    for (let i = 0; i < 5; i += 1) {
      expect((await POST(post({ symbol: "CRSR", password: "nope" }))).status).toBe(401);
    }
    const res = await POST(post({ symbol: "CRSR", password: PASSWORD }));
    expect(res.status).toBe(429);
    expect(inserts).toEqual([]);
  });

  it("refuses a malformed symbol before checking the password", async () => {
    const inserts: unknown[][] = [];
    const { POST } = await route(inserts);
    const res = await POST(post({ symbol: "DROP;--", password: PASSWORD }));
    expect(res.status).toBe(400);
    expect(inserts).toEqual([]);
  });

  it("is off when the server has no hash", async () => {
    const inserts: unknown[][] = [];
    const { POST } = await route(inserts);
    vi.stubEnv("TICKER_REQUEST_PASSWORD_HASH", "");
    const res = await POST(post({ symbol: "CRSR", password: PASSWORD }));
    expect(res.status).toBe(503);
    expect(inserts).toEqual([]);
  });
});
