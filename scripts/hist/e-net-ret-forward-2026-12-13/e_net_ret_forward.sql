-- Does E[net_ret] = P(target) x gain + P(stop) x loss + P(neither) x other
-- hold its level on the forward log? (BACKLOG item 5, closed 2026-12-13)
--
-- P(target) = published p_touch_5. P(stop) = historical stop rate by
-- stop-distance decile (2 x atr_14 / entry_price). Payoffs = mean net_ret
-- per exit bucket and side. Table and payoffs fit on touch-entry in_trade
-- exits before 2026-07-27, the first forward-log signal date.
-- Intervals: cluster-robust by signal date (as_of). ADR 209 prefers month
-- blocks, and five months is too few clusters for that, so these are
-- narrower than its estimator would give.
-- Read-only against wivie's research database.
\pset footer off
CREATE TEMP VIEW hist AS
  SELECT side, exit_reason, net_ret::float AS r, 2.0*atr_14::float/entry_price::float AS sd
  FROM events
  WHERE config_hash='f183b0f5209a4677' AND in_trade AND entry_kind='touch'
    AND exit_reason IN ('target','stop','timeout','stoch_80','upper_band')
    AND exit_date < '2026-07-27';
CREATE TEMP TABLE edges AS
  SELECT percentile_cont(ARRAY[0.1,0.2,0.3,0.4,0.5,0.6,0.7,0.8,0.9]) WITHIN GROUP (ORDER BY sd) AS e FROM hist;
CREATE TEMP TABLE stoptab AS
  SELECT width_bucket(h.sd, ed.e) AS b, avg((h.exit_reason='stop')::int)::float AS p_stop, count(*) n
  FROM hist h, edges ed GROUP BY 1;
CREATE TEMP TABLE pay AS
  SELECT side, count(*) n,
    avg(r) FILTER (WHERE exit_reason='target') AS r_t,
    avg(r) FILTER (WHERE exit_reason='stop') AS r_s,
    avg(r) FILTER (WHERE exit_reason NOT IN ('target','stop')) AS r_n
  FROM hist GROUP BY side;
CREATE TEMP TABLE scored AS
  SELECT p.as_of, e.side, p.p_touch_5::float AS pt, e.exit_reason, e.net_ret::float AS r,
         (e.peak_ret_5d >= 0.05)::int AS hit5, (e.exit_reason='stop')::int AS stopped, st.p_stop AS ps,
         p.model_version,
         p.p_touch_5*pay.r_t + st.p_stop*pay.r_s + greatest(0,1-p.p_touch_5-st.p_stop)*pay.r_n AS ex
  FROM predictions p JOIN events e ON e.id=p.event_id
  CROSS JOIN edges ed
  JOIN stoptab st ON st.b = width_bucket(2.0*e.atr_14::float/e.entry_price::float, ed.e)
  JOIN pay ON pay.side = e.side
  WHERE p.config_hash='f183b0f5209a4677' AND p.model_scored AND NOT p.cosmetic
    AND e.exit_reason IN ('target','stop','timeout','stoch_80','upper_band');

\echo '== historical payoffs (pct) and stop table'
SELECT side, n, round(r_t::numeric*100,2) target, round(r_s::numeric*100,2) stop, round(r_n::numeric*100,2) other FROM pay ORDER BY side;
SELECT b, n, round(p_stop::numeric,3) p_stop FROM stoptab ORDER BY b;

\echo '== forward log: mean, date-clustered 95% CI, n_eff'
CREATE TEMP TABLE long_form AS
  SELECT side, as_of, 'E_formula_pct' AS metric, ex*100 AS v FROM scored
  UNION ALL SELECT side, as_of, 'realised_net_pct', r*100 FROM scored
  UNION ALL SELECT side, as_of, 'p_touch_5', pt FROM scored
  UNION ALL SELECT side, as_of, 'realised_touch_5', hit5 FROM scored
  UNION ALL SELECT side, as_of, 'p_stop_table', ps FROM scored
  UNION ALL SELECT side, as_of, 'realised_stop', stopped FROM scored;
WITH g AS (
  SELECT coalesce(side,'all') side, metric, count(*) n, avg(v) m, var_samp(v) vs
  FROM long_form GROUP BY GROUPING SETS ((side, metric), (metric))
), d AS (
  SELECT coalesce(l.side,'all') side, l.metric, l.as_of, sum(l.v) s, count(*) k
  FROM long_form l GROUP BY GROUPING SETS ((l.side, l.metric, l.as_of), (l.metric, l.as_of))
), se AS (
  SELECT g.side, g.metric, g.n, g.m, g.vs,
         sqrt(sum((d.s - d.k*g.m)^2)) / g.n AS se_c, count(*) days
  FROM g JOIN d USING (side, metric) GROUP BY g.side, g.metric, g.n, g.m, g.vs
)
SELECT side, metric, n, days, round(m::numeric,3) mean,
       round((m-1.96*se_c)::numeric,3) ci_lo, round((m+1.96*se_c)::numeric,3) ci_hi,
       round((n * (vs/n) / nullif(se_c^2,0))::numeric,0) n_eff
FROM se ORDER BY side, metric;

\echo '== by month'
SELECT to_char(date_trunc('month', as_of),'YYYY-MM') m, count(*) n, count(DISTINCT as_of) days,
  round(avg(pt)::numeric,3) p_touch5, round(avg(hit5)::numeric,3) real_touch5,
  round(avg(ps)::numeric,3) p_stop, round(avg(stopped)::numeric,3) real_stop,
  round(avg(ex)::numeric*100,3) e_pct, round(avg(r)::numeric*100,3) real_net_pct
FROM scored GROUP BY 1 ORDER BY 1;

\echo '== by E quintile'
SELECT q, count(*) n, round(avg(ex)::numeric*100,3) e_pct, round(avg(r)::numeric*100,3) real_net_pct,
  round(avg(pt)::numeric,3) p_touch5, round(avg(hit5)::numeric,3) real_touch5
FROM (SELECT *, ntile(5) OVER (ORDER BY ex) q FROM scored) s GROUP BY q ORDER BY q;

\echo '== sign of E'
SELECT (ex > 0) e_positive, count(*) n, round(avg(r)::numeric*100,3) real_net_pct FROM scored GROUP BY 1 ORDER BY 1;

\echo '== forward payoffs by exit bucket'
SELECT side, exit_reason, count(*), round(avg(r)::numeric*100,2) mean_pct FROM scored GROUP BY 1,2 ORDER BY 1,2;

\echo '== formula at the realised rates with historical payoffs (payoff error alone)'
SELECT s.side,
  round(((avg((s.exit_reason='target')::int)*max(p.r_t) + avg(s.stopped)*max(p.r_s)
     + (1-avg((s.exit_reason='target')::int)-avg(s.stopped))*max(p.r_n)))::numeric*100,3) e_true_rates,
  round(avg(s.ex)::numeric*100,3) e_formula, round(avg(s.r)::numeric*100,3) realised
FROM scored s JOIN pay p USING (side) GROUP BY s.side ORDER BY s.side;

\echo '== stop exits: distance from entry and loss past the level (pct)'
SELECT CASE WHEN p.id IS NULL THEN 'hist' ELSE 'fwd' END period, e.side, count(*) n,
  round(avg(2.0*e.atr_14/e.entry_price)::numeric*100,2) stop_dist,
  round(avg(e.net_ret)::numeric*100,2) stop_net,
  round(avg(e.net_ret + 2.0*e.atr_14/e.entry_price)::numeric*100,2) past_level
FROM events e LEFT JOIN predictions p ON p.event_id=e.id AND p.model_scored AND NOT p.cosmetic
     AND p.config_hash='f183b0f5209a4677'
WHERE e.config_hash='f183b0f5209a4677' AND e.in_trade AND e.entry_kind='touch'
  AND e.exit_reason='stop' AND (e.exit_date < '2026-07-27' OR p.id IS NOT NULL)
GROUP BY 1,2 ORDER BY 1,2;

\echo '== models spanned'
SELECT count(DISTINCT model_version) models, min(as_of), max(as_of) FROM scored;
