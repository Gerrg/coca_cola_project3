# A diagnostic and predictive analysis of TCCC commercial performance built to reflect the data environment of Coca-Cola East & Central Africa Franchise.

## Business Context

Coca-Cola ECAF manages five national markets — Kenya, Uganda, Tanzania, Ethiopia, and Rwanda — through a combination of direct distribution, third-party bottlers, and a route-to-market network that spans Modern Trade, General Trade, On-Premise, E-Commerce, and Wholesale channels. The franchise reports weekly volume in Unit Cases (UC) to its Commercial Director and produces monthly market share scorecards from Nielsen Retail Index data. When volume drops sharply in a market, the business needs to answer two questions quickly: is it a demand problem or a distribution problem, and how much revenue is at risk while the cause is being resolved? This project is built to answer those questions.

## The Analytical Question

What drove Tanzania's 59.3% month-on-month Sparkling volume decline in November 2023, and what is the net revenue at risk if the distribution gap is not resolved before Q4?

## What I Found

- Tanzania Sparkling volume fell from 18,068 UC in October 2023 to 7,349 UC in November 2023 — a drop of 10,719 UC (59.3%) concentrated in General Trade (−61.2%) and Wholesale (−56.2%), while Modern Trade and On-Premise remained broadly stable.
- Decomposition by trademark shows Krest fell 83.5% (2,798→463 UC) and Sprite fell 53.6% (5,248→2,435 UC) in the same period; Coca-Cola was broadly flat — ruling out a category-wide demand shock and pointing to a channel execution failure in two specific trademarks.
- At the October 2023 average channel price of $5.14 per UC, the monthly net revenue gap is $55,063, and the Q4 total exposure if unresolved is $165,189 — a number specific enough for the Commercial Director to authorise an emergency distributor push.

## What I Recommended

Commercial Director Tanzania to commission an outlet coverage audit for Sprite 300ml and Krest 500ml in General Trade and Wholesale within two weeks; success metric is Tanzania Sparkling General Trade + Wholesale combined volume returning to ≥14,805 UC (October baseline) within six weeks.

## How to Run the Project

1. `pip install pandas numpy streamlit plotly`
2. `python data/generate_data.py`  — generates both CSV files
3. `cp data/sales_volume.csv data/market_share.csv dashboard/`
4. `streamlit run dashboard/dashboard.py`

## Project Structure

```
coca_cola_project/
├── data/
│   ├── generate_data.py      Reproducible synthetic data generator (seed=42); prints exact DQ audit counts
│   ├── sales_volume.csv      18,906 rows — weekly shipment volume by market, channel, trademark, pack
│   └── market_share.csv      462 rows — monthly Nielsen Retail Index share by market and category
├── sql/
│   ├── sql_queries.sql       Six production-ready queries (window, multi-CTE, DQ audit, KPI, diagnostic, value)
│   └── diagnostic_query.sql  Standalone decomposition query for the Tanzania Sparkling Nov-2023 decline
├── dashboard/
│   ├── dashboard.py          Single-file Streamlit dashboard; runs with streamlit run dashboard.py
│   ├── sales_volume.csv      Copy of data file (dashboard reads from its own directory)
│   └── market_share.csv      Copy of data file
└── docs/
    ├── README.md             This file
    └── 
```

## Analytics Layers Covered

| Layer | Output | Business question it answers |
|---|---|---|
| Descriptive | KPI cards, Volume & Revenue tab, DQ Audit tab, Query 1 (window), Query 3 (DQ audit), Query 4 (KPI card) | What is TCCC's current volume, revenue, and market share across ECAF? |
| Diagnostic | Recommendation tab charts, Query 2 (multi-CTE BvA), Query 5 (decomposition) | Why did Tanzania Sparkling fall 59.3% in November 2023, and which channels and trademarks drove it? |
| Predictive | Forecast tab — 3-month moving average projection | If the current trajectory continues, what is the expected monthly volume run rate for the next quarter? |
| Prescriptive | Recommendation tab — Finding / Implication / Action / Success metric, Query 6 (value quantification) | What specific action should the Commercial Director take, who owns it, and how much revenue recovery is at stake? |

## Skills Demonstrated

| Technical | Business |
|---|---|
| PostgreSQL window functions (RANK, cumulative SUM OVER) | MRE (Monthly Rolling Estimate) process ownership |
| Multi-CTE query design with explicit cleaning steps | Nielsen Retail Index interpretation and scoring |
| Mixed date-format detection and resolution (CASE + SUBSTRING) | BvA (Budget vs Actual) gap decomposition for franchise review |
| Referential integrity violation detection via NOT IN subquery | Channel mix analysis for route-to-market planning |
| Streamlit + Plotly dashboard with global filter propagation | Business value quantification with Q4 revenue-at-risk framing |
