-- DuckDB. Paths are relative to the repository root.
CREATE OR REPLACE TABLE responses AS SELECT * FROM read_csv('data/fact_responses.csv', header = true);
CREATE OR REPLACE TABLE channels  AS SELECT * FROM read_csv('data/bridge_channel.csv', header = true);
CREATE OR REPLACE TABLE themes    AS SELECT * FROM read_csv('data/bridge_theme.csv', header = true);

-- NPS = % scoring 9-10 minus % scoring 0-6, among people who answered the NPS question.
CREATE OR REPLACE VIEW scored AS
SELECT *,
       CASE WHEN nps_score >= 9 THEN 100 WHEN nps_score <= 6 THEN -100 WHEN nps_score IS NOT NULL THEN 0 END AS nps_points,
       CASE WHEN ease_score >= 6 THEN 100 WHEN ease_score IS NOT NULL THEN 0 END AS easy_points,
       CASE WHEN ease_score <= 3 THEN '1 Difficult' WHEN ease_score <= 5 THEN '2 Middling' WHEN ease_score >= 6 THEN '3 Easy' END AS effort_band,
       CASE WHEN response_date < DATE '2025-09-01' THEN 'Jan-Aug' WHEN response_date IS NOT NULL THEN 'Sep-Dec' END AS period
FROM responses;
