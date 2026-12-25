WITH m AS (SELECT date_trunc('month', response_date)::DATE AS month, count(*) AS responses, avg(nps_points) AS nps, avg(easy_points) AS pct_easy
           FROM scored WHERE response_date IS NOT NULL GROUP BY 1)
SELECT month, responses, round(nps, 1) AS nps, round(nps - lag(nps) OVER (ORDER BY month), 1) AS change, round(pct_easy, 1) AS pct_easy FROM m ORDER BY month;
