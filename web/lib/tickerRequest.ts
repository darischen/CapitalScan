import { scryptSync, timingSafeEqual } from "node:crypto";

import { Pool } from "pg";

/**
 * Requesting a ticker from the site (ADR 212). The web app's one write.
 *
 * **Three layers, all on the server.** The popup's password box is only a
 * form; nothing in the browser decides anything.
 *
 * 1. The password is checked against a scrypt hash in
 *    `TICKER_REQUEST_PASSWORD_HASH`. The plain text is in no file and no
 *    repository; the Pi's `.env.local` holds only the hash.
 * 2. Failed attempts are rate-limited per client and globally, so the
 *    public Funnel cannot be used to guess it.
 * 3. The write goes through its own role, `DATABASE_URL_REQUESTS`, which
 *    holds `SELECT, INSERT` on `ticker_requests` and nothing else. The
 *    site's read-only role stays read-only.
 *
 * A request only queues a symbol. `wivie` builds it (`cscan
 * ticker-requests`), and that path keeps every guard `add-ticker` has.
 */

// ---------------------------------------------------------------------------
// Password
// ---------------------------------------------------------------------------

/**
 * `scrypt$N$r$p$<salt b64>$<hash b64>`, the shape
 * `web/scripts/hash-request-password.mjs` prints. Anything else verifies
 * nothing: a malformed or missing hash fails closed.
 */
export function verifyPassword(stored: string | undefined, attempt: string): boolean {
  if (!stored) return false;
  const parts = stored.split("$");
  if (parts.length !== 6 || parts[0] !== "scrypt") return false;
  const [, n, r, p, saltB64, hashB64] = parts;
  const N = Number(n);
  const R = Number(r);
  const P = Number(p);
  if (![N, R, P].every((v) => Number.isInteger(v) && v > 0)) return false;
  const expected = Buffer.from(hashB64, "base64");
  if (expected.length < 16) return false;
  const got = scryptSync(attempt, Buffer.from(saltB64, "base64"), expected.length, {
    N,
    r: R,
    p: P,
    maxmem: 256 * N * R,
  });
  return timingSafeEqual(got, expected);
}

// ---------------------------------------------------------------------------
// Rate limits
// ---------------------------------------------------------------------------

/** Wrong passwords one client may send per window. */
export const FAILS_PER_CLIENT = 5;
/** Wrong passwords from everyone per window, which caps a spread-out guess. */
export const FAILS_GLOBAL = 20;
/** Accepted requests per window, a ceiling on how much work one password can queue. */
export const ACCEPTED_GLOBAL = 20;
export const WINDOW_MS = 60 * 60 * 1000;

/**
 * Timestamps in a sliding window, in memory.
 *
 * One process serves the site (`capitalscan-web` on the Pi), so memory is
 * the whole truth; a restart clears it, which costs an attacker a restart
 * they cannot cause.
 */
export class Window {
  private readonly hits = new Map<string, number[]>();

  constructor(private readonly limit: number, private readonly spanMs: number) {}

  private live(key: string, now: number): number[] {
    const kept = (this.hits.get(key) ?? []).filter((t) => now - t < this.spanMs);
    this.hits.set(key, kept);
    return kept;
  }

  full(key: string, now = Date.now()): boolean {
    return this.live(key, now).length >= this.limit;
  }

  add(key: string, now = Date.now()): void {
    this.live(key, now).push(now);
  }
}

export const limits = {
  clientFails: new Window(FAILS_PER_CLIENT, WINDOW_MS),
  globalFails: new Window(FAILS_GLOBAL, WINDOW_MS),
  accepted: new Window(ACCEPTED_GLOBAL, WINDOW_MS),
};

/**
 * Who is asking, for the per-client limit. Tailscale Funnel forwards the
 * caller in `x-forwarded-for`; the first hop is the client. A request with
 * no header shares one bucket, which only makes it stricter.
 */
export function clientKey(forwardedFor: string | null): string {
  return (forwardedFor ?? "").split(",")[0].trim() || "unknown";
}

// ---------------------------------------------------------------------------
// The queue
// ---------------------------------------------------------------------------

export type RequestStatus = "pending" | "running" | "done" | "failed" | "rejected";

export interface TickerRequest {
  symbol: string;
  status: RequestStatus;
  detail: string | null;
  requestedAt: string;
  finishedAt: string | null;
}

let pool: Pool | null = null;

function requestsPool(): Pool {
  const url = process.env.DATABASE_URL_REQUESTS;
  if (!url) throw new Error("DATABASE_URL_REQUESTS is not set");
  if (!pool) {
    pool = new Pool({ connectionString: url, max: 1, connectionTimeoutMillis: 5_000 });
    pool.on("error", (err) => console.warn(`[requests] idle connection closed: ${err.message}`));
  }
  return pool;
}

/** Whether this deployment can take requests at all. */
export function requestsConfigured(): boolean {
  return Boolean(process.env.DATABASE_URL_REQUESTS && process.env.TICKER_REQUEST_PASSWORD_HASH);
}

/**
 * Queue one symbol. `false` when it is already pending or running: the
 * partial unique index refuses the insert, and that is the answer.
 */
export async function enqueue(symbol: string): Promise<boolean> {
  try {
    await requestsPool().query("INSERT INTO ticker_requests (symbol) VALUES ($1)", [symbol]);
    return true;
  } catch (error) {
    if ((error as { code?: string }).code === "23505") return false;
    throw error;
  }
}

/** The newest request for a symbol, or `null` if it was never requested. */
export async function latest(symbol: string): Promise<TickerRequest | null> {
  const { rows } = await requestsPool().query(
    "SELECT symbol, status, detail, requested_at, finished_at FROM ticker_requests " +
      "WHERE symbol = $1 ORDER BY requested_at DESC, id DESC LIMIT 1",
    [symbol],
  );
  if (rows.length === 0) return null;
  const r = rows[0];
  return {
    symbol: r.symbol,
    status: r.status,
    detail: r.detail,
    requestedAt: new Date(r.requested_at).toISOString(),
    finishedAt: r.finished_at ? new Date(r.finished_at).toISOString() : null,
  };
}
