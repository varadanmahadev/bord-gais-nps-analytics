SELECT t.theme, count(*) AS mentions, count(nps_score) AS nps_answers, round(avg(nps_points), 1) AS nps,
       round(100.0 * count(*) FILTER (WHERE nps_score <= 6) / (SELECT count(*) FROM scored WHERE has_comment = 1 AND nps_score <= 6), 1) AS pct_of_detractors,
       round(100.0 * count(*) FILTER (WHERE nps_score >= 9) / (SELECT count(*) FROM scored WHERE has_comment = 1 AND nps_score >= 9), 1) AS pct_of_promoters
FROM themes t JOIN scored USING (response_key) GROUP BY 1 ORDER BY nps;
