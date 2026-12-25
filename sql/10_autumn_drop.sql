-- Splits the Jan-Aug to Sep-Dec change in NPS into "more contacts were hard" (mix)
-- and "the same level of effort now scores lower" (rate). Midpoint weights, so the two sum exactly.
WITH g AS (SELECT period, effort_band, count(*) AS n, avg(nps_points) AS nps FROM scored
           WHERE period IS NOT NULL AND effort_band IS NOT NULL AND nps_score IS NOT NULL GROUP BY 1, 2),
     s AS (SELECT *, n / sum(n) OVER (PARTITION BY period) AS share FROM g),
     p AS (SELECT a.effort_band, a.share AS s0, b.share AS s1, a.nps AS n0, b.nps AS n1
           FROM s a JOIN s b USING (effort_band) WHERE a.period = 'Jan-Aug' AND b.period = 'Sep-Dec')
SELECT effort_band, round(100 * s0, 1) AS share_jan_aug, round(100 * s1, 1) AS share_sep_dec, round(n0, 1) AS nps_jan_aug, round(n1, 1) AS nps_sep_dec,
       round(sum((s1 - s0) * (n0 + n1) / 2) OVER (), 1) AS total_mix_effect, round(sum((n1 - n0) * (s0 + s1) / 2) OVER (), 1) AS total_rate_effect
FROM p ORDER BY effort_band;
