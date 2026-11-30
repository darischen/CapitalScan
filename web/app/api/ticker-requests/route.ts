import { NextResponse } from "next/server";

import {
  clientKey,
  enqueue,
  latest,
  limits,
  requestsConfigured,
  verifyPassword,
} from "@/lib/tickerRequest";
import { normalizeSymbol } from "@/lib/tickerSymbol";

/**
 * `POST /api/ticker-requests` queues a ticker for `wivie` to build;
 * `GET /api/ticker-requests?symbol=CRSR` reports the newest request for one
 * (ADR 212).
 *
 * **Every rejection says what to do next and nothing about the secret.** A
 * wrong password and a missing one get the same answer, and a rate-limited
 * client is told so before its password is even checked, so a blocked
 * guesser learns nothing from timing.
 */

export const dynamic = "force-dynamic";

const NO_STORE = { "cache-control": "no-store" };

function reply(status: number, body: Record<string, unknown>) {
  return NextResponse.json(body, { status, headers: NO_STORE });
}

export async function POST(request: Request) {
  if (!requestsConfigured()) {
    return reply(503, { error: "Ticker requests are not set up on this server." });
  }

  let body: { symbol?: unknown; password?: unknown };
  try {
    body = await request.json();
  } catch {
    return reply(400, { error: "Send a JSON body with symbol and password." });
  }

  const symbol = typeof body.symbol === "string" ? normalizeSymbol(body.symbol) : null;
  if (!symbol) {
    return reply(400, { error: "Enter a ticker symbol, like CRSR or BRK-B." });
  }

  const client = clientKey(request.headers.get("x-forwarded-for"));
  if (limits.clientFails.full(client) || limits.globalFails.full("all")) {
    return reply(429, { error: "Too many wrong passwords. Try again in an hour." });
  }

  const password = typeof body.password === "string" ? body.password : "";
  if (!verifyPassword(process.env.TICKER_REQUEST_PASSWORD_HASH, password)) {
    limits.clientFails.add(client);
    limits.globalFails.add("all");
    return reply(401, { error: "Wrong password." });
  }

  if (limits.accepted.full("all")) {
    return reply(429, { error: "Twenty tickers were requested this hour. Try again later." });
  }

  try {
    const queued = await enqueue(symbol);
    if (!queued) {
      return reply(409, { symbol, status: "pending", message: `${symbol} is already queued.` });
    }
    limits.accepted.add("all");
    return reply(202, {
      symbol,
      status: "pending",
      message: `${symbol} is queued. It usually appears within ten minutes.`,
    });
  } catch {
    return reply(500, { error: "The request could not be saved. Try again." });
  }
}

export async function GET(request: Request) {
  if (!requestsConfigured()) return reply(503, { error: "Ticker requests are not set up." });
  const symbol = normalizeSymbol(new URL(request.url).searchParams.get("symbol") ?? "");
  if (!symbol) return reply(400, { error: "Pass ?symbol=" });
  try {
    return reply(200, { request: await latest(symbol) });
  } catch {
    return reply(500, { error: "Could not read the request." });
  }
}
