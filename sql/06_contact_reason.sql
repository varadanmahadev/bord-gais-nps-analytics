-- impact = how many NPS points the overall score moves because this reason is above or below average
WITH a AS (SELECT * FROM scored WHERE contact_reason <> 'Not answered' AND nps_score IS NOT NULL),
     t AS (SELECT avg(nps_points) AS overall, count(*) AS n FROM a)
SELECT contact_reason, count(*) AS nps_answers, round(avg(nps_points), 1) AS nps, round(avg(easy_points), 1) AS pct_easy,
       round((avg(nps_points) - any_value(overall)) * count(*) / any_value(n), 2) AS impact_on_nps
FROM a, t GROUP BY 1 ORDER BY impact_on_nps;
