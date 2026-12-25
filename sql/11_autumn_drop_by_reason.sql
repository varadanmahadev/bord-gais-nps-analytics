SELECT contact_reason, count(*) FILTER (WHERE period = 'Jan-Aug') AS n_jan_aug, count(*) FILTER (WHERE period = 'Sep-Dec') AS n_sep_dec,
       round(avg(nps_points) FILTER (WHERE period = 'Jan-Aug'), 1) AS nps_jan_aug, round(avg(nps_points) FILTER (WHERE period = 'Sep-Dec'), 1) AS nps_sep_dec
FROM scored WHERE nps_score IS NOT NULL GROUP BY 1 HAVING n_sep_dec >= 20 ORDER BY nps_sep_dec - nps_jan_aug;
