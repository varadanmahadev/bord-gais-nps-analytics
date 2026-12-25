-- A customer can name several channels, so channel rows overlap and do not add up.
SELECT 'Any: ' || prior_channel_use AS channel, count(*) AS responses, count(nps_score) AS nps_answers, round(avg(nps_points), 1) AS nps, round(avg(easy_points), 1) AS pct_easy
FROM scored GROUP BY 1
UNION ALL
SELECT c.channel, count(*), count(nps_score), round(avg(nps_points), 1), round(avg(easy_points), 1)
FROM channels c JOIN scored USING (response_key) GROUP BY 1 ORDER BY nps DESC;
