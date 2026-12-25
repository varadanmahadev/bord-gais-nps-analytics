SELECT ease_score, count(*) AS responses, count(nps_score) AS nps_answers, round(avg(nps_points), 1) AS nps,
       round(100.0 * count(*) FILTER (WHERE nps_score <= 6) / count(nps_score), 1) AS detractor_pct,
       round(100.0 * count(*) FILTER (WHERE nps_score <= 6) / sum(count(*) FILTER (WHERE nps_score <= 6)) OVER (), 1) AS share_of_detractors
FROM scored WHERE ease_score IS NOT NULL GROUP BY 1 ORDER BY 1;
