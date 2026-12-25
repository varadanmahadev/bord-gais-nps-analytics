SELECT count(*) AS responses, count(DISTINCT response_key) AS distinct_keys, count(nps_score) AS answered_nps,
       count(ease_score) AS answered_ease, count(satisfaction_score) AS answered_satisfaction,
       count(*) - count(response_date) AS undated,
       count(*) FILTER (WHERE month(response_date) = 9) AS september_responses,
       min(response_date) AS first_date, max(response_date) AS last_date,
       count(*) FILTER (WHERE nps_score NOT BETWEEN 0 AND 10) AS bad_nps
FROM responses;
