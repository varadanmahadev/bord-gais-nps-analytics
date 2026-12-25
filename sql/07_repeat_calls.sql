SELECT calls_to_resolve, count(*) AS responses, round(avg(nps_points), 1) AS nps, round(avg(easy_points), 1) AS pct_easy
FROM scored WHERE calls_to_resolve <> 'Not answered' GROUP BY 1 ORDER BY nps DESC;
