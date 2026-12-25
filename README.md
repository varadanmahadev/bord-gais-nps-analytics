# Customer NPS analytics, 2025

Contact-centre survey data taken from raw export to SQL analysis, a tested forecast and a five-page Power BI dashboard. This is a prototype.

![Overview page](docs/overview.png)

## What it found

- NPS fell from **+19.1** in January to August to **−1.1** in September to December. The drop starts in the week of 15 September.
- Most of the fall comes from effort. About 15 points came from more customers finding contact difficult, and 5 from lower scores at the same level of effort.
- Customers who found contact difficult give **76%** of all detractor scores.
- Bill questions pull the overall score down more than any other contact reason (−2.9 points).
- NPS is **+46** when one call solves the issue and **−72** when it takes three or more.

These are associations. The survey does not show what caused the change in September.

## Forecast

NPS is expected to stay near or below zero into February 2026. Five methods were compared by forecasting weeks each one had not seen. A 13-week straight line had the lowest average miss, at 13.6 NPS points, only just ahead of a four-week average at 14.5. Use it for direction, not as a target. One year of data cannot show a seasonal pattern.

## Corrections to the earlier report

| Problem | Effect | Fix |
|---|---|---|
| The export writes September as "Sept", which did not parse | 394 responses missing from the trend | Month name corrected before parsing |
| Weekly NPS was divided by all responses | Most weekly scores were too close to zero | Divided by people who answered the NPS question |
| Blank answers were counted as "used another channel" | 3,553 shown instead of 1,617 | Blanks are now "Not answered" |

## Open the dashboard

Open `powerbi/BordGaisNPS.pbix` in Power BI Desktop. To work from the text version, open `powerbi/BordGaisNPS.pbip` and select **Refresh** once. The data is stored inside the model, so there are no file paths to change.

## Run it again

```
pip install -r requirements.txt
python python/01_prepare.py "<path to raw survey csv>"
python python/02_run_sql.py
python python/03_forecast.py
python python/04_build_powerbi.py
```

The last step deletes and rebuilds the whole `powerbi` folder, including the `.pbix` and any edits made in Power BI. Skip it if you have changed the report by hand.

| Folder | Contents |
|---|---|
| `data` | Cleaned, coded answers and the forecast |
| `sql` | Eleven DuckDB queries, with results in `sql/results` |
| `python` | Cleaning, query runner, forecast and report builder |
| `powerbi` | Dashboard as `.pbix` and as a text project |

## Data notes

- 4,579 responses, of which 3,357 have an NPS score. Seven have no date and are left out of trends.
- The raw export and customers' written comments are not in this repository. Comments appear only as yes/no topic tags, found by keyword matching, so topics are approximate.
