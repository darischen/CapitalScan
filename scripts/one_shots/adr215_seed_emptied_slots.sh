#!/usr/bin/env bash
# ADR 215 backfill: record the deletes that happened before `events_deleted`.
#
# The trigger only records deletes from the migration on. Serving already
# held 36,621 live-generation events research does not (2026-12-06), 36,300
# in slots research emptied, mostly the 2026-12-02 rebuilds of APH, MNST,
# RUSHA, RUSHB, CTVA and SOXX. This finds them once, slot by slot, and
# writes each missing key into research's `events_deleted`. The next
# `cscan sync` prunes them through `PRUNE_EVENTS_SQL`, with its guards: a
# poller row or a referenced row stays.
#
# This is the one place a delete is decided by absence (ADR 137's amended
# paragraph forbids that in the sync). It runs once, by hand, after the
# owner reads the dry run. Poller rows (`poll_` run_id) are never seeded.
#
# Run on wivie, after `cscan db migrate`, with no job running:
#   bash scripts/one_shots/adr215_seed_emptied_slots.sh            # dry run
#   bash scripts/one_shots/adr215_seed_emptied_slots.sh --write
set -euo pipefail

cd "$(dirname "$0")/../.."
set -a; . ./.env.local; set +a
RESEARCH=${DATABASE_URL_RESEARCH/+psycopg/}
SERVING=${DATABASE_URL_SERVING/+psycopg/}
HASH=$(psql "$RESEARCH" -Atc "SELECT current_setting('capitalscan.default_config_hash')")
[ -n "$HASH" ] || { echo "research has no default_config_hash" >&2; exit 1; }

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
Q="COPY (SELECT ticker, signal_date, side, entry_kind, signal_type, run_id FROM events
  WHERE config_hash = '$HASH' AND entry_kind IN ('next_open', 'touch')) TO STDOUT"

psql "$RESEARCH" -c "$Q" | cut -f1-5 | LC_ALL=C sort -u > "$WORK/research" &
psql "$SERVING" -c "$Q" | awk -F'\t' 'split($6, p, "_") && p[1] != "poll"' \
  | cut -f1-5 | LC_ALL=C sort -u > "$WORK/serving" &
wait

LC_ALL=C comm -13 "$WORK/research" "$WORK/serving" > "$WORK/missing"
echo "generation $HASH: research $(wc -l < "$WORK/research") keys, serving $(wc -l < "$WORK/serving") non-poller keys"
echo "serving-only keys to record: $(wc -l < "$WORK/missing")"
cut -f1 "$WORK/missing" | sort | uniq -c | sort -rn | head -10

if [ "${1:-}" != "--write" ]; then
  echo "dry run: nothing written. Re-run with --write."
  exit 0
fi

{
  echo "COPY events_deleted (ticker, signal_date, side, entry_kind, signal_type, config_hash) FROM STDIN;"
  awk -F'\t' -v h="$HASH" 'BEGIN{OFS="\t"} {print $1, $2, $3, $4, $5, h}' "$WORK/missing"
  echo '\.'
} | psql "$RESEARCH" -v ON_ERROR_STOP=1
echo "recorded. The next cscan sync prunes them; its runs row reads 'pruned ... events=N'."
