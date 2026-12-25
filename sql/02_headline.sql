SELECT coalesce(period, 'Full year') AS period, count(*) AS responses, count(nps_score) AS nps_answers,
       round(avg(nps_points), 1) AS nps, round(avg(easy_points), 1) AS pct_easy, round(avg(satisfaction_score), 2) AS avg_satisfaction
FROM scored
GROUP BY GROUPING SETS ((), (period)) HAVING GROUPING(period) = 1 OR period IS NOT NULL ORDER BY responses DESC;
