# Customer NPS and Effort Analytics

> Why did customer satisfaction fall in autumn 2025? This project takes 4,579 contact-centre survey responses from raw export to SQL analysis, a tested Python forecast and an interactive Power BI report.

![Power BI](https://img.shields.io/badge/Power%20BI-F2C811?logo=powerbi&logoColor=black)
![DAX](https://img.shields.io/badge/DAX-measures-0F2742)
![SQL](https://img.shields.io/badge/SQL-DuckDB-FFF000?logo=duckdb&logoColor=black)
![Python](https://img.shields.io/badge/Python-pandas-3776AB?logo=python&logoColor=white)

![Overview page of the Power BI report](docs/screenshots/01-overview.png)

**Contents:** [Key findings](#key-findings) · [Dashboard](#dashboard) · [Forecast](#forecast) · [How it works](#how-it-works) · [Data model](#data-model) · [Run it](#run-it) · [Limitations](#limitations)

## Key findings

### 1. NPS fell 20 points in autumn

| Period | NPS | Found contact easy |
|---|---:|---:|
| January to August | **+19.1** | 61% |
| September to December | **−1.1** | 51% |

The drop starts in the week of 15 September. November was the lowest month, at −13.4.

### 2. Effort explains most of the fall

About **15 of the 20 points** came from more customers finding contact difficult. The other 5 came from lower scores at the same level of effort. Customers who found contact difficult give **76%** of all detractor scores.

### 3. Repeat calls go with very low scores

| Calls needed to resolve | NPS |
|---|---:|
| Once | **+46.3** |
| Twice | −0.7 |
| Three or more | **−72.0** |

### 4. Billing is the biggest drag

Bill questions take 2.9 points off overall NPS, more than any other contact reason. Billing and credit is also the topic detractors write about most (38% of those who left a comment).

### 5. Customers who tried webchat or email first score lowest

NPS is −33.1 for customers who tried webchat before phoning and −18.1 for email, against +20.9 for those who phoned first.

### Where to look next

- Check what changed for customers in mid-September: bills, prices, staffing or systems.
- Track first-call resolution next to NPS, starting with bill questions.
- Review webchat and email contacts that end in a phone call.

## Dashboard

Five linked pages. Every page except the forecast can be filtered by month and contact reason. Open [`powerbi/BordGaisNPS.pbix`](powerbi/BordGaisNPS.pbix) in Power BI Desktop to explore it.

### Trend and forecast
![Weekly NPS with an eight-week forecast](docs/screenshots/02-trend-and-forecast.png)

### Customer effort
![NPS by level of effort and by number of calls](docs/screenshots/03-customer-effort.png)

### Contact reasons
![Effect of each contact reason on NPS](docs/screenshots/04-contact-reasons.png)

### Channels and comments
![NPS by channel and topics customers write about](docs/screenshots/05-channels-and-comments.png)

## Forecast

NPS is expected to stay near or below zero into February 2026.

Five methods were compared with a rolling backtest. From week 27 onwards, each method forecast up to eight weeks ahead using only earlier weeks.

| Method | Average miss (NPS points) |
|---|---:|
| **13-week straight line** | **13.6** |
| Average of last 4 weeks | 14.5 |
| Local level model | 15.1 |
| Last week repeated | 17.4 |
| Average of all weeks | 18.9 |

The best method only just beats a four-week average, and it was picked on the same weeks it was scored on. Use the forecast for direction, not as a target.

## How it works

```mermaid
flowchart LR
    A[Raw survey export] --> B[Clean and de-identify<br/>Python]
    B --> C[Analysis<br/>SQL]
    C --> D[Backtest and forecast<br/>Python]
    B --> E[Report<br/>Power BI and DAX]
    C --> E
    D --> E
```

| Layer | Tool | What it does |
|---|---|---|
| Cleaning | Python, pandas | Fixes dates, codes answers, tags comment topics |
| Analysis | SQL on DuckDB | 11 queries using window functions, grouping sets and a mix and rate split |
| Forecast | Python, NumPy, SciPy | Five methods, rolling backtest, 80% range |
| Report | Power BI, DAX | Star-style model, DAX measures, five pages |

### Data problems found and handled

| Problem in the export | Effect if missed | What was done |
|---|---|---|
| September is written "Sept" | 394 responses drop out of the trend | Month name corrected before dates are read |
| Many people skip the NPS question | Weekly NPS sits too close to zero | NPS divided only by people who answered it |
| 1,960 blank answers on channel use | Blanks look like channel use | Kept as a separate "Not answered" group |

## Data model

```mermaid
erDiagram
    CALENDAR ||--o{ RESPONSES : "date"
    RESPONSES ||--o{ CHANNELS : "response key"
    RESPONSES ||--o{ THEMES : "response key"
```

`Outlook` and `Backtest` are separate tables that feed the forecast page.

| Measure | Definition |
|---|---|
| NPS | % scoring 9 or 10, minus % scoring 0 to 6, among people who gave a score |
| Easy % | % answering "very easy" or "extremely easy" |
| Reason impact | (Reason NPS − overall NPS) × the reason's share of answers |
| Share of detractors | A group's detractors ÷ all detractors |

## Repository structure

```
├── data/                  Cleaned answers, forecast and backtest
├── docs/screenshots/      Report pages
├── powerbi/
│   ├── BordGaisNPS.pbix   Finished report
│   └── BordGaisNPS.pbip   Same report as text, for version control
├── sql/                   11 queries, with output in sql/results/
├── src/
│   ├── prepare_data.py    Clean and de-identify the export
│   ├── run_sql.py         Run the queries
│   ├── forecast.py        Backtest and forecast
│   └── build_dashboard.py Build the Power BI project files
└── requirements.txt
```

## Run it

The cleaned data is included, so the analysis and forecast run without the raw export.

```bash
pip install -r requirements.txt
python src/run_sql.py
python src/forecast.py
```

Two steps are optional:

- `python src/prepare_data.py "<raw survey csv>"` rebuilds the cleaned data. It needs the raw export, which is not included.
- `python src/build_dashboard.py` rebuilds the text version of the report and **overwrites edits made to it**. The `.pbix` is not touched. Open the `.pbip` and select **Refresh** afterwards.

## Limitations

- The results show links, not causes. The survey does not say what changed in September.
- One year of data cannot show whether an autumn dip happens every year.
- Prepayment meter and Rewards have only 29 answers each.
- Comment topics come from keyword matching, so they are approximate.
- Seven responses have no date and are left out of trends.

**Privacy:** customers' written comments and the raw export are not in this repository.

## Author

**Varadan Venkatesan** · [@varadanmahadev](https://github.com/varadanmahadev)
