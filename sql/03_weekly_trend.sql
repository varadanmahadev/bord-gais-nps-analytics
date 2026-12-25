WITH w AS (
  SELECT week_start, count(*) AS responses, count(nps_score) AS nps_answers,
         avg(nps_points) AS nps, stddev_samp(nps_points) / sqrt(count(nps_score)) AS std_error,
         avg(easy_points) AS pct_easy
  FROM scored WHERE week_start IS NOT NULL GROUP BY week_start)
SELECT week_start, responses, nps_answers, round(nps, 2) AS nps, round(std_error, 2) AS std_error, round(pct_easy, 2) AS pct_easy,
       round(sum(nps * nps_answers) OVER last4 / sum(nps_answers) OVER last4, 2) AS nps_4wk
FROM w WINDOW last4 AS (ORDER BY week_start ROWS BETWEEN 3 PRECEDING AND CURRENT ROW) ORDER BY week_start;
