"use client";

import { useEffect, useRef, useState } from "react";

/**
 * The popup behind "Request" in the search menu (ADR 212).
 *
 * A password and one button. The password is checked on the server; this
 * component only carries it there and then follows the request until
 * `wivie` has built the ticker, so the person who asked sees it arrive
 * rather than being told to come back later.
 */

type Phase =
  | { kind: "form" }
  | { kind: "sending" }
  | { kind: "error"; message: string }
  | { kind: "tracking"; status: string; detail: string | null };

/** How often the popup asks how the build is going. A build takes ~5 minutes. */
const POLL_MS = 10_000;
/** When to stop asking. The request keeps going; only the popup stops watching. */
const POLL_LIMIT_MS = 30 * 60_000;

const STATUS_TEXT: Record<string, string> = {
  pending: "Queued. Waiting for the research machine.",
  running: "Building its history. This takes about five minutes.",
  done: "Ready.",
  failed: "The build failed.",
  rejected: "Not added.",
};

export default function TickerRequest({
  symbol,
  onClose,
}: {
  symbol: string;
  onClose: () => void;
}) {
  const [password, setPassword] = useState("");
  const [phase, setPhase] = useState<Phase>({ kind: "form" });
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => input.current?.focus(), []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  const tracking = phase.kind === "tracking";
  const terminal =
    tracking && ["done", "failed", "rejected"].includes(phase.status);

  useEffect(() => {
    if (!tracking || terminal) return;
    const started = Date.now();
    const timer = setInterval(async () => {
      if (Date.now() - started > POLL_LIMIT_MS) {
        clearInterval(timer);
        return;
      }
      try {
        const response = await fetch(
          `/api/ticker-requests?symbol=${encodeURIComponent(symbol)}`,
        );
        if (!response.ok) return;
        const { request } = (await response.json()) as {
          request: { status: string; detail: string | null } | null;
        };
        if (request) {
          setPhase({ kind: "tracking", status: request.status, detail: request.detail });
        }
      } catch {
        // A missed poll is retried by the next one.
      }
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [tracking, terminal, symbol]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setPhase({ kind: "sending" });
    try {
      const response = await fetch("/api/ticker-requests", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ symbol, password }),
      });
      const body = (await response.json()) as { error?: string; status?: string };
      if (response.status === 202 || response.status === 409) {
        setPassword("");
        setPhase({ kind: "tracking", status: body.status ?? "pending", detail: null });
      } else {
        setPhase({ kind: "error", message: body.error ?? "The request was not accepted." });
      }
    } catch {
      setPhase({ kind: "error", message: "The server did not answer. Try again." });
    }
  };

  const lastLine = (detail: string | null) =>
    (detail ?? "").trim().split("\n").filter(Boolean).at(-1) ?? "";

  /** A fund request's detail ends with its approval PR; show that as a link. */
  const withLink = (line: string) => {
    const match = /^(.*?)(https:\/\/github\.com\/\S+\/pull\/(\d+))$/.exec(line);
    if (!match) return line;
    return (
      <>
        {match[1]}
        <a href={match[2]} target="_blank" rel="noreferrer">
          PR #{match[3]}
        </a>
      </>
    );
  };

  return (
    <div className="request" role="dialog" aria-label={`Request ${symbol}`}>
      <p className="request-head">
        <span className="num">{symbol}</span> is not tracked yet.
      </p>

      {tracking ? (
        <div className={`request-status s-${phase.status}`} aria-live="polite">
          <p>{STATUS_TEXT[phase.status] ?? phase.status}</p>
          {phase.status === "done" && (
            <a href={`/ticker/${symbol}`}>Open {symbol}</a>
          )}
          {(phase.status === "failed" ||
            phase.status === "rejected" ||
            (phase.status === "pending" && phase.detail)) && (
            <p className="request-detail">{withLink(lastLine(phase.detail))}</p>
          )}
          {terminal && (
            <button type="button" className="request-quiet" onClick={onClose}>
              Close
            </button>
          )}
        </div>
      ) : (
        <form onSubmit={submit}>
          <p className="request-note">
            Adding it fetches its full price history and makes it searchable.
          </p>
          <input
            ref={input}
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="password"
            aria-label="Password"
            autoComplete="current-password"
            required
          />
          {phase.kind === "error" && (
            <p className="request-error" role="alert">
              {phase.message}
            </p>
          )}
          <div className="request-actions">
            <button type="submit" disabled={phase.kind === "sending" || !password}>
              {phase.kind === "sending" ? "Requesting…" : `Request ${symbol}`}
            </button>
            <button type="button" className="request-quiet" onClick={onClose}>
              Cancel
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
