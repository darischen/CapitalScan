#!/usr/bin/env node
// Prints the TICKER_REQUEST_PASSWORD_HASH value for the password on stdin
// (ADR 212). Read from stdin so the password never lands in shell history
// or a process list:
//
//   node web/scripts/hash-request-password.mjs < /dev/tty   # type it, then Ctrl-D
//
// The output goes into the Pi's .env.local. The password itself goes nowhere.
import { randomBytes, scryptSync } from "node:crypto";
import { readFileSync } from "node:fs";

const password = readFileSync(0, "utf8").replace(/\r?\n$/, "");
if (!password) {
  console.error("no password on stdin");
  process.exit(1);
}
const N = 16384;
const r = 8;
const p = 1;
const salt = randomBytes(16);
const hash = scryptSync(password, salt, 32, { N, r, p });
console.log(`scrypt$${N}$${r}$${p}$${salt.toString("base64")}$${hash.toString("base64")}`);
