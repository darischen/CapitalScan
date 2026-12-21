import type { Band, Prediction } from "./screen";

/**
 * Formatting shared by the screener and the ticker page.
 *
 * Extracted when the second route needed the same seven helpers. A second
 * copy of `vol()` would eventually disagree with the first about where the
 * M/B boundary sits, and two columns of share counts on two pages would
 * round differently for no reason anyone could find.
 */

/**
 * Product-facing names for every model output.
 *
 * **The page is read by someone who knows markets, not this codebase.**
 * `p_touch_3` and `q05` are column names in a database; a reader wants
 * "Reaches +3%" and "Worst case". The screener already works this way --
 * `bb_lower` rather than `bb_lower_touch`, "oversold" rather than
 * `stoch_oversold` -- and the inference modal has to match, or the app
 * speaks two languages depending on which panel you open.
 *
 * Kept in one map so a renamed field cannot leave a raw identifier on
 * screen. An unmapped key falls back to the identifier, which is ugly on
 * purpose: it is how a gap gets noticed.
 */
/**
 * Split so the modal can collapse it. `_SUMMARY` is what a reader gets
 * without opening anything, so it carries the actionable half rather than
 * a label like "About this number" — a disclosure whose closed state says
 * nothing is a disclosure nobody opens.
 *
 * The ranking-versus-level claim leads because it is the one measured
 * against live results, twice: low under the fixed 2022-23 calibration
 * (2026-09-08, 4,020 predictions) and ~6.7 points high under ADR 193's
 * rolling six-month window (2026-09-27, 2,314). The ordering held both
 * times. Since ADR 220 (2026-12-21) the rate counts every signal once,
 * which removes the part of the high reading that came from weighting
 * each run once. See `core.calibration.MODEL_CAVEAT` and BACKLOG.
 */
export const PREDICTION_CAVEAT_SUMMARY =
  "Use these to rank signals, not as exact odds.";

/** The rest, shown only when the reader opens the disclosure. */
export const PREDICTION_CAVEAT_DETAIL =
  "The model recalibrates weekly on the last six months. From the " +
  "2026-12-26 refit each chance counts every past signal once; earlier " +
  "refits counted each run of repeat signals on one ticker once and " +
  "stated longs about 8 to 10 points high. The level still leans with the " +
  "market: when it cools the stated chance runs high, and when it heats up " +
  "it runs low. How often any signal reaches +3% has ranged from 37% to " +
  "65% month to month over the past year, more than the model's whole " +
  "edge, so the interval is a lower bound on the true uncertainty, and " +
  "coverage decays with distance from the training window. Advisory only: " +
  "this is what historically followed signals like this one, not what " +
  "will happen.";

/**
 * Shown instead of the normal caveat when the row is cosmetic (ADR 183).
 *
 * **It leads with the limitation rather than appending it.** The normal
 * caveat says "rank, do not read the level", which still assumes the
 * number means something. This one does not: the model was never fitted on
 * this population, so there is no ranking claim either. Burying that under
 * the usual text would let it read as a footnote on a working number.
 */
export const COSMETIC_CAVEAT_SUMMARY =
  "Reference only. The model was never fitted on names like this one.";

/**
 * The rest of the cosmetic caveat, shown when the disclosure is opened.
 *
 * Names both causes (ADR 183 and ADR 208) rather than branching on one:
 * no column records which applies, and the consequence for the reader is
 * the same either way.
 */
export const COSMETIC_CAVEAT_DETAIL =
  "The model is fitted only on companies inside the trade universe. This " +
  "name is outside that universe, or it is a fund or index, which never " +
  "trains the model because it has no sector. So the model has never seen " +
  "signals like this one and these figures are an " +
  "extrapolation. They are shown so every ticker has something to look " +
  "at, not because they have been checked. Nothing here has been measured " +
  "against what actually happened to names in this state. Treat it as a " +
  "rough reference point and not as evidence.";

/**
 * The whole thing, for any surface that cannot collapse it. Composed from
 * the two above rather than restated, so the halves cannot drift apart.
 */
export const PREDICTION_CAVEAT = `${PREDICTION_CAVEAT_SUMMARY} ${PREDICTION_CAVEAT_DETAIL}`;

/**
 * **The window lives in the label, not in a column header.** A single
 * "within 5 days" header would be wrong for one row in six: `p_touch_10`
 * reads the ten-day head (`TARGETS` in `research/predict.py`), every other
 * field the five-day one. A header states one thing about a column, so a
 * column whose rows disagree cannot have one.
 *
 * "days" rather than "sessions" because that is how a reader thinks about
 * a holding period; the tooltip says trading sessions, which is what they
 * actually are.
 */
export const MODEL_FIELD_LABELS: Record<string, string> = {
  // **These say "in favour", never "+".**
  //
  // `p_touch_*` is side-adjusted at the source: `path.favorable` is
  // `(high - entry)/entry` for a long and `(entry - low)/entry` for a
  // short (`research/peak_labels.py`), so on a short signal the number is
  // the probability of a *fall*.
  //
  // These labels said "Reaches +3%" until 2026-09-09, and a reader looking
  // at VOD — `bear_close_above_upper`, side short, 47.8% — read it as the
  // model expecting a 3% rise, which is the exact opposite of what it
  // means. On a short setup that is the worst available direction to be
  // wrong in, and the tooltip had said "in the signal's own direction"
  // correctly the whole time. The accurate wording was one hover away from
  // a label that contradicted it.
  //
  // `p_adverse_*` was already careful for the same reason — the comment
  // below is the original, and it is why "against" never became "falls".
  // The touch labels simply never got the same treatment.
  //
  // Prefer `modelFieldLabel(field, side)`, which names the actual
  // direction when the side is known. This map is the side-less fallback
  // and must stay direction-neutral.
  p_touch_2: "Moves 2% in favour in 5 days",
  p_touch_3: "Moves 3% in favour in 5 days",
  p_touch_5: "Moves 5% in favour in 5 days",
  p_touch_10: "Moves 10% in favour in 10 days",
  // Side-adjusted: "against" is down for a long and up for a short, which
  // is why it does not say "falls".
  p_adverse_3: "Moves 3% against in 5 days",
  p_adverse_5: "Moves 5% against in 5 days",
  // The percentile is in the label, not only in the help text. "Worst
  // case" alone is opaque -- worst of what, and how bad is worst? Naming
  // the level makes the number self-describing in a cell the reader may
  // never hover over.
  q05: "Worst case (5th pct)",
  q25: "Weak case (25th pct)",
  q50: "Midpoint (50th pct)",
  q75: "Strong case (75th pct)",
  q95: "Best case (95th pct)",
  calib_n_eff: "Comparable past signals",
  ci_low: "Range low",
  ci_high: "Range high",
  model_version: "Model version",
};

/**
 * The label for a field, naming the real direction when the side is known.
 *
 * **"In favour" is correct and still makes the reader do the translation.**
 * A short-side reader seeing "Moves 3% in favour" has to remember that
 * favour means down before the number means anything, and the failure this
 * fixes was exactly a reader not making that translation. Where the row
 * knows its side, say "Falls" or "Rises" and remove the step.
 *
 * Falls back to the direction-neutral map when the side is absent, which
 * is honest rather than guessing — an unlabelled direction is recoverable,
 * a wrong one is not.
 */
export function modelFieldLabel(field: string, side?: string | null): string {
  const base = MODEL_FIELD_LABELS[field] ?? field;
  if (side !== "long" && side !== "short") return base;

  const touch = /^p_touch_(\d+)$/.exec(field);
  if (touch) {
    const days = field === "p_touch_10" ? 10 : 5;
    const verb = side === "short" ? "Falls" : "Rises";
    return `${verb} ${touch[1]}% in ${days} days`;
  }

  const adverse = /^p_adverse_(\d+)$/.exec(field);
  if (adverse) {
    // The adverse move is the other direction by definition.
    //
    // **No "against you" once the direction is named** (user, 2026-09-09).
    // "Rises 3% against you" says the same thing twice on a short, and the
    // modal already groups these rows under "Against the position". The
    // qualifier only earns its place in the side-less fallback below,
    // where there is no direction to state.
    const verb = side === "short" ? "Rises" : "Falls";
    return `${verb} ${adverse[1]}% in 5 days`;
  }

  return base;
}

/**
 * How each model output should be read, in one sentence.
 *
 * Shown beside the number in the modal. A probability with no statement of
 * what it is a probability *of* invites the reader to supply their own
 * meaning, and the most natural wrong guess -- "chance this trade makes
 * money" -- is the one the system must never imply (ADR 001, advisory
 * only).
 */
/**
 * Row help, generated rather than written six times. The threshold and the
 * window are the only things that vary, and hand-writing each invites the
 * drift that left four rows with no tooltip at all.
 */
function touchHelp(threshold: string, sessions: string): string {
  return (
    `How often price has reached ${threshold} in the signal's own ` +
    `direction within ${sessions} sessions, for past signals that looked ` +
    "like this one. Not a forecast that the trade is profitable."
  );
}

function adverseHelp(threshold: string): string {
  return (
    `How often price has moved ${threshold} against the position within ` +
    "five sessions — down for a long, up for a short."
  );
}

export const MODEL_FIELD_HELP: Record<string, string> = {
  // **Every row gets its own help, not just the headline.** Only
  // `p_touch_3` and `p_adverse_3` had text, so four of the six rows
  // offered a tooltip that never appeared -- worse than none, because the
  // reader learns hovering does nothing and stops trying.
  p_touch_2: touchHelp("2%", "five"),
  p_touch_3: touchHelp("3%", "five"),
  p_touch_5: touchHelp("5%", "five"),
  p_touch_10: touchHelp("10%", "ten"),
  // The one row on a different horizon, called out because the label's
  // "10 days" is easy to read as a typo beside five rows saying 5.
  p_adverse_3: adverseHelp("3%"),
  p_adverse_5: adverseHelp("5%"),
  q05: "5 of every 100 comparable signals did worse than this.",
  q25: "25 of every 100 comparable signals did worse than this.",
  q50:
    "Half of comparable signals did better, half worse. Historically " +
    "negative out of sample, so read it as context and not as a direction " +
    "call.",
  q75: "75 of every 100 comparable signals did worse than this.",
  q95: "95 of every 100 comparable signals did worse than this.",
  calib_n_eff:
    "How many independent past signals stand behind this number, after " +
    "correcting for signals that fired together on the same day.",
};

/**
 * The column headers, and the help behind each. A reader asked what
 * "Range" and "Signals" meant, which is the answer: they did not say.
 * "Range" now says what it is a range of, and both carry hover text.
 */
export const MODEL_COLUMN_HELP: Record<string, string> = {
  outcome:
    "What has to happen, and the window it has to happen in. Measured in " +
    "trading sessions from the signal, not calendar days.",
  chance:
    "The share of comparable past signals that did this. A frequency " +
    "already observed, not a forecast.",
  error:
    "The 95% margin of error on that chance. A bigger number means less " +
    "certainty. It is set by how many independent past signals stand " +
    "behind the estimate, so it already tells you how thin the evidence " +
    "is.",
};

export const SIGNAL_LABELS: Record<string, string> = {
  bb_lower_touch: "bb lower",
  bb_upper_touch: "bb upper",
  stoch_oversold: "oversold",
  stoch_overbought: "overbought",
  confluence_low: "confluence low",
  confluence_high: "confluence high",
  // **Neither close type renders in a signal-type LIST any more** (owner's
  // call, 2026-09-23). Both are pulled out and shown as the `reversal`
  // badge instead -- see `REVERSAL_TYPES` below. These two entries stay
  // because `SIGNAL_LABELS` also backs the research tables
  // (`Research.tsx`), where a signal type is a cell of its own and the
  // badge treatment does not apply, and because the fallback for an
  // unmapped type is the raw enum value: "bull_close_below_lower" in a
  // 12px cell is how a label gap shows up.
  bear_close_above_upper: "bear close",
  // ADR 144's mirror, dormant until ADR 194 enabled it on 2026-09-10. This
  // comment said "it cannot reach a row today" until 2026-09-23, three
  // sessions after EOG fired it.
  bull_close_below_lower: "bull close",
};

/**
 * The close-confirmed reversals, which are **badged rather than listed**.
 *
 * ADR 111 makes a signal actionable only with a confirming reversal, so
 * this is the one label that changes what a reader does rather than
 * describing what fired -- and in a list of four it read like the least
 * important of them. Pulled out on 2026-08-19 (owner's request).
 *
 * **One list, read by every surface that renders a type list.** The bear
 * side was excluded in two places and the bull side in neither, because
 * every display path between ADR 144 and ADR 194 was written against rows
 * where only the bear side could fire. The result reached a reader: on
 * 2026-09-22 LUV's bear close showed as a badge and EOG's bull close
 * showed as the words "bull close", so the same fact wore two different
 * shapes -- and on the screener the bull side wore both at once, badge and
 * text. A shared constant is what stops that recurring.
 */
export const REVERSAL_TYPES: readonly string[] = [
  "bear_close_above_upper",
  "bull_close_below_lower",
];

/** The em-dash placeholder. One spelling, so a missing value never renders
 * as a blank cell that reads like a zero. */
export const NONE = "—";

export function fmt(value: number | null | undefined, digits = 2): string {
  return value === null || value === undefined ? NONE : value.toFixed(digits);
}

export function pct(value: number | null | undefined, digits = 0): string {
  return value === null || value === undefined
    ? NONE
    : `${(value * 100).toFixed(digits)}%`;
}

/** A signed percentage. Returns carry their direction in the glyph as well
 * as the colour, so the number still reads correctly in a screenshot or for
 * a reader who cannot separate the two hues. */
export function signedPct(
  value: number | null | undefined,
  digits = 1,
): string {
  if (value === null || value === undefined) return NONE;
  const s = (value * 100).toFixed(digits);
  return value > 0 ? `+${s}%` : `${s}%`;
}

/**
 * Market capitalisation, abbreviated.
 *
 * Two decimals at T and none below, because the interesting comparison
 * changes scale: among trillion-dollar names the difference between 2.56T
 * and 2.61T is the story, while at 195B nobody is reading the last digit.
 */
export function mcap(value: number | null | undefined): string {
  if (value === null || value === undefined) return NONE;
  if (value >= 1e12) return `${(value / 1e12).toFixed(2)}T`;
  if (value >= 1e9) return `${(value / 1e9).toFixed(0)}B`;
  if (value >= 1e6) return `${(value / 1e6).toFixed(0)}M`;
  return String(Math.round(value));
}

/** A dollar figure with thousands separators and two decimals -- the `$10k`
 * equity curve column, which is read at the cent (`compoundEquity` never
 * rounds between trades, only for this display). */
export function usd(value: number | null | undefined): string {
  if (value === null || value === undefined) return NONE;
  return `$${value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

/** Volume, abbreviated. A ten-digit share count in a dense row is noise. */
export function vol(value: number | null | undefined): string {
  if (value === null || value === undefined) return NONE;
  if (value >= 1e9) return `${(value / 1e9).toFixed(2)}B`;
  if (value >= 1e6) return `${(value / 1e6).toFixed(1)}M`;
  if (value >= 1e3) return `${(value / 1e3).toFixed(0)}K`;
  return String(value);
}

/**
 * The zone every timestamp on this site is rendered in, and its label.
 *
 * **Pacific, not Eastern and not the viewer's own zone** (user's decision,
 * 2026-08-27). This read `America/New_York` on the argument that "09:35"
 * should mean the open wherever the reader sits. The reader is one person,
 * sitting in Pacific, and a page showing 11:47 while their clock says 08:47
 * is a subtraction they have to do on every glance.
 *
 * The viewer's own zone is deliberately not used either: the server renders
 * these, so `toLocaleTimeString` without a zone would format in the *Pi's*
 * zone and change meaning if the Pi ever moved.
 *
 * `America/Los_Angeles` handles the PDT/PST switch itself, which is why the
 * label is the zone-agnostic "PT".
 */
export const DISPLAY_TZ = "America/Los_Angeles";
export const DISPLAY_TZ_LABEL = "PT";

/**
 * A timestamp as wall-clock time in `DISPLAY_TZ`.
 *
 * Callers that print the label must use `DISPLAY_TZ_LABEL` rather than
 * writing it out: three tooltips said "ET" in string literals, so changing
 * the zone here alone would have left them confidently wrong.
 */
export function clock(iso: string): string {
  return new Date(iso).toLocaleTimeString("en-US", {
    timeZone: DISPLAY_TZ,
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
  });
}

/**
 * Calendar days between two ISO dates, as a rough "how far behind".
 *
 * Deliberately not trading days: this is a gap between two *artifacts*, not
 * a staleness measure, and the exactness would imply a precision the number
 * does not have. `meta.stalenessDays` is the one counted in sessions.
 */
export function sessionsBetween(
  from: string | null,
  to: string | null,
): string {
  if (!from || !to) return "?";
  const days = Math.round(
    (Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) /
      86_400_000,
  );
  return `${days}d`;
}

/**
 * The ticker symbol as it must appear in a query parameter.
 *
 * Upper-cased and stripped to the characters a US symbol can hold. This is
 * not SQL escaping -- every query in this app is parameterised and nothing
 * interpolates -- it is so `/ticker/tsm`, `/ticker/TSM` and a pasted
 * `/ticker/TSM?` all resolve to the same page rather than to an empty one.
 *
 * An index keeps Yahoo's leading caret (`^GSPC`), because that is how its
 * `tickers` row is keyed; a caret anywhere else is stripped like any other
 * stray character.
 */
export function normalizeSymbol(raw: string): string {
  const upper = raw.toUpperCase();
  const caret = upper.startsWith("^") ? "^" : "";
  const body = upper.replace(/[^A-Z0-9.\-]/g, "");
  return (caret + body).slice(0, 12);
}

/**
 * The screener's URL for a given date, keeping the toggles.
 *
 * **Lives here rather than in `Screener.tsx` because a client component
 * needs it too**, and a function cannot cross the server/client boundary as
 * a prop — React has to serialize props into the RSC payload, and there is
 * no wire form for a closure. Passing `href` to `DatePicker` threw
 * `Functions cannot be passed directly to Client Components` at request
 * time; `next build` compiles it happily, because it is a serialization
 * fault rather than a type error.
 *
 * `null` means the newest date, which is the *absence* of the parameter.
 * Setting it empty would send `?date=` and the route would receive `""`,
 * which is neither a date nor missing.
 */
export function screenHref(
  date: string | null,
  {
    withStats,
    confluenceOnly,
    sort,
    dir,
  }: {
    withStats: boolean;
    confluenceOnly: boolean;
    /** Carried so stepping a date or toggling statistics keeps the sort. */
    sort?: string | null;
    dir?: string;
  },
): string {
  const q = new URLSearchParams();
  if (date) q.set("date", date);
  if (withStats) q.set("stats", "1");
  if (!confluenceOnly) q.set("all", "1");
  // Both or neither. A `dir` with no `sort` names a direction for the
  // default order, which is not a thing the query can honour.
  if (sort) {
    q.set("sort", sort);
    if (dir) q.set("dir", dir);
  }
  const query = q.toString();
  return query ? `/?${query}` : "/";
}

/**
 * Decimal places a probability keeps on its way into a client prop.
 *
 * **Every screener row serializes its prediction into the page** (the
 * Inference button is a client component), and Postgres hands back float8
 * at 16-17 digits: `0.43850726413625835` where the dialog prints `43.9%`.
 * Twenty-seven of those a row made the prediction the largest part of a
 * 3,045-byte row, measured on the Pi on 2026-11-17.
 *
 * Six, not fewer: the dialog prints a tenth of a percent and tests interval
 * symmetry against 0.01 (`MAX_ASYMMETRY`), so the rounding error, 5e-7 at
 * most, cannot move a rendered digit or a symmetry decision.
 */
export const PAYLOAD_PROB_DIGITS = 6;

function roundProb<T extends number | null | undefined>(x: T): T {
  return (typeof x === "number" ? Number(x.toFixed(PAYLOAD_PROB_DIGITS)) : x) as T;
}

function compactBand(band: Band): Band {
  return { p: roundProb(band.p), lo: roundProb(band.lo), hi: roundProb(band.hi), nEff: band.nEff };
}

/**
 * The prediction as a client prop needs it: probabilities at
 * `PAYLOAD_PROB_DIGITS`, and `modelVersion` dropped because the dialog
 * stopped rendering it (`InferenceModal`). `nEff` and every interval stay,
 * so invariant 8 holds for what reaches the page.
 */
export function compactPrediction(p: Prediction): Prediction {
  return {
    ...p,
    pTouch3: roundProb(p.pTouch3),
    ciLow: roundProb(p.ciLow),
    ciHigh: roundProb(p.ciHigh),
    modelVersion: null,
    bands: Object.fromEntries(
      Object.entries(p.bands).map(([field, band]) => [field, compactBand(band)]),
    ),
    adverse3: p.adverse3 ? compactBand(p.adverse3) : p.adverse3,
  };
}
