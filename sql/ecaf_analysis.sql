/* ============================================================
   ECAF Data Insights & Analytics — SQL Analysis
   Author : Gerishom Khatete John
   Dataset: sales_volume + market_share (synthetic, 2023-2024)
   Purpose: Answers the five core business questions driving
            the Manager, Data Insights & Analytics role at
            Coca-Cola ECAF.
   ============================================================ */


/* ============================================================
   STEP 0 — DATA QUALITY AUDIT
   Business question: Before any analysis, are the raw tables
   trustworthy? What issues must be documented and resolved?
   ============================================================ */

-- QA-1: Identify and count each category of data quality defect
--        in sales_volume before loading to the reporting layer.
--
-- Decision: I surface all defect types in one CTE pass so the
-- Data Engineering team gets a single actionable report rather
-- than four separate scripts. In production this would feed a
-- data-quality monitoring table and trigger an alert if the
-- defect rate exceeds 1%.
--
-- Interviewer follow-up: "How would you automate this check
--  in a dbt or Azure Data Factory pipeline?"

WITH defects AS (
    SELECT
        week_label,
        market,
        channel,
        trademark,

        -- Flag: null volume — reporting gap from the field
        CASE WHEN volume_uc IS NULL                       THEN 1 ELSE 0 END AS flag_null_volume,

        -- Flag: zero or negative price — data entry / export error
        CASE WHEN price_per_uc_usd <= 0                  THEN 1 ELSE 0 END AS flag_bad_price,

        -- Flag: negative volume — system export artefact (impossible in reality)
        CASE WHEN volume_uc < 0                           THEN 1 ELSE 0 END AS flag_neg_volume,

        -- Flag: trailing whitespace in channel — ETL stripping failure
        CASE WHEN channel <> TRIM(channel)                THEN 1 ELSE 0 END AS flag_dirty_channel,

        -- Flag: statistical outlier — volume > 5× the weekly market average
        --       (captures promo spikes that inflate aggregates if uncontrolled)
        CASE WHEN volume_uc > 5 * AVG(volume_uc) OVER (
                PARTITION BY market, category
                ORDER BY week_start_date
                ROWS BETWEEN 12 PRECEDING AND 1 PRECEDING
             )                                            THEN 1 ELSE 0 END AS flag_volume_spike

    FROM sales_volume
)

SELECT
    'null_volume'    AS defect_type, SUM(flag_null_volume)    AS defect_count, ROUND(100.0 * SUM(flag_null_volume)    / COUNT(*), 2) AS pct_of_rows FROM defects
UNION ALL
SELECT 'bad_price',    SUM(flag_bad_price),    ROUND(100.0 * SUM(flag_bad_price)    / COUNT(*), 2) FROM defects
UNION ALL
SELECT 'neg_volume',   SUM(flag_neg_volume),   ROUND(100.0 * SUM(flag_neg_volume)   / COUNT(*), 2) FROM defects
UNION ALL
SELECT 'dirty_channel',SUM(flag_dirty_channel),ROUND(100.0 * SUM(flag_dirty_channel)/ COUNT(*), 2) FROM defects
UNION ALL
SELECT 'volume_spike', SUM(flag_volume_spike), ROUND(100.0 * SUM(flag_volume_spike) / COUNT(*), 2) FROM defects

ORDER BY defect_count DESC;

/*
   Resolution applied in all downstream queries:
     • NULL volume_uc rows excluded from volume aggregations.
     • Rows with price_per_uc_usd <= 0 excluded from revenue.
     • Negative volumes treated as NULL.
     • TRIM(channel) applied in all joins and GROUP BYs.
     • Volume spikes are retained but flagged; consumer of the
       report decides whether to include promotional weeks.
*/


/* ============================================================
   Q1 — MONTHLY ROLLING ESTIMATE (MRE) DRIVER ANALYSIS
   Business question: Which markets and channels are driving
   the gap between planned and actual volume this month?
   (Replicates the MRE process described in the JD.)
   ============================================================ */

-- Decision: I use a CTE to build a clean base layer first,
-- then compute BvA (Budget vs Actual) in the outer query.
-- This keeps the logic readable for non-SQL stakeholders who
-- review the code in governance reviews.
--
-- More complex version an interviewer might ask for:
-- "Add a waterfall decomposition that splits the BvA gap into
--  (a) volume mix, (b) price/pack mix, and (c) channel mix."

WITH clean_sales AS (
    SELECT
        DATE_TRUNC('month', week_start_date)  AS report_month,
        market,
        TRIM(channel)                         AS channel,
        category,
        SUM(volume_uc)                        AS actual_volume_uc,
        SUM(plan_volume_uc)                   AS plan_volume_uc,
        SUM(net_revenue_usd)                  AS actual_revenue_usd
    FROM sales_volume
    WHERE
        volume_uc > 0                -- exclude null + negative
        AND price_per_uc_usd > 0     -- exclude bad-price rows
    GROUP BY 1, 2, 3, 4
),

mre_bva AS (
    SELECT
        report_month,
        market,
        channel,
        category,
        actual_volume_uc,
        plan_volume_uc,
        actual_revenue_usd,
        actual_volume_uc - plan_volume_uc                         AS vol_bva_uc,
        ROUND(
            100.0 * (actual_volume_uc - plan_volume_uc)
            / NULLIF(plan_volume_uc, 0)
        , 1)                                                      AS vol_bva_pct
    FROM clean_sales
)

SELECT
    report_month,
    market,
    channel,
    category,
    ROUND(actual_volume_uc, 0)  AS actual_uc,
    ROUND(plan_volume_uc,   0)  AS plan_uc,
    ROUND(vol_bva_uc,       0)  AS bva_uc,
    vol_bva_pct                 AS bva_pct,
    ROUND(actual_revenue_usd, 0) AS revenue_usd,
    -- Rank the gap within each month so leadership sees the biggest misses first
    RANK() OVER (
        PARTITION BY report_month
        ORDER BY ABS(vol_bva_uc) DESC
    )                           AS gap_rank
FROM mre_bva
ORDER BY report_month DESC, gap_rank;


/* ============================================================
   Q2 — FRANCHISE PERFORMANCE REVIEW: VOLUME TREND & FORECAST
   Business question: What is the trailing 13-week volume
   trend by market and trademark, and is trajectory improving
   or deteriorating versus the prior 13-week period?
   Uses a window function to compute rolling averages.
   ============================================================ */

-- Decision: 13-week rolling average mirrors the standard
-- Coca-Cola operating cadence (L13W). I compare it against
-- the prior-period (L14W-to-L26W) average to give leadership
-- a directional "momentum" signal without needing a full
-- forecast model.
--
-- More complex version: replace the simple rolling average
-- with an exponential smoothing (Holt-Winters) forecast
-- using Python UDFs in Snowflake / BigQuery.

WITH weekly_vol AS (
    SELECT
        week_start_date,
        market,
        trademark,
        SUM(CASE WHEN volume_uc > 0 THEN volume_uc ELSE 0 END) AS weekly_vol_uc
    FROM sales_volume
    WHERE price_per_uc_usd > 0
    GROUP BY 1, 2, 3
),

rolling AS (
    SELECT
        week_start_date,
        market,
        trademark,
        weekly_vol_uc,

        -- Current-period 13-week rolling average
        ROUND(
            AVG(weekly_vol_uc) OVER (
                PARTITION BY market, trademark
                ORDER BY week_start_date
                ROWS BETWEEN 12 PRECEDING AND CURRENT ROW
            ), 0
        ) AS rolling_13w_avg,

        -- Prior-period average (weeks 14–26 back) for momentum comparison
        ROUND(
            AVG(weekly_vol_uc) OVER (
                PARTITION BY market, trademark
                ORDER BY week_start_date
                ROWS BETWEEN 25 PRECEDING AND 13 PRECEDING
            ), 0
        ) AS prior_13w_avg

    FROM weekly_vol
)

SELECT
    week_start_date,
    market,
    trademark,
    weekly_vol_uc,
    rolling_13w_avg,
    prior_13w_avg,
    CASE
        WHEN prior_13w_avg IS NULL              THEN 'Insufficient history'
        WHEN rolling_13w_avg >  prior_13w_avg * 1.03 THEN 'Growing'
        WHEN rolling_13w_avg <  prior_13w_avg * 0.97 THEN 'Declining'
        ELSE                                         'Stable'
    END AS momentum_signal,
    ROUND(
        100.0 * (rolling_13w_avg - prior_13w_avg)
        / NULLIF(prior_13w_avg, 0)
    , 1) AS momentum_pct
FROM rolling
ORDER BY market, trademark, week_start_date;


/* ============================================================
   Q3 — NIELSEN MARKET SHARE SCORECARD
   Business question: Where is TCCC gaining or losing share
   across categories and markets? Which are the top declining
   trademarks (as referenced in the Nielsen reporting duties)?
   ============================================================ */

-- Decision: I JOIN the market_share table to itself using a
-- LAG window to compute the month-on-month share movement,
-- which powers the "Top Declining Trademarks" Nielsen report
-- mentioned explicitly in the JD.
--
-- More complex version: integrate unit price elasticity to
-- show whether a share decline is volume-driven or
-- price-driven, enabling a Pricing Scorecard view.

WITH share_clean AS (
    SELECT
        year_month,
        market,
        category,
        tccc_volume_share,
        total_cat_volume_kuc,
        avg_price_usd,
        -- Interpolate missing share values using the prior month's value
        -- (documented as the agreed imputation rule with the Nielsen team)
        COALESCE(
            tccc_volume_share,
            LAG(tccc_volume_share, 1) OVER (
                PARTITION BY market, category
                ORDER BY year_month
            )
        ) AS tccc_share_imputed,
        CASE WHEN tccc_volume_share IS NULL THEN 'Imputed' ELSE 'Reported' END AS data_status
    FROM market_share
),

share_with_mom AS (
    SELECT
        year_month,
        market,
        category,
        tccc_share_imputed                                         AS tccc_share,
        data_status,
        total_cat_volume_kuc,
        avg_price_usd,
        LAG(tccc_share_imputed, 1) OVER (
            PARTITION BY market, category
            ORDER BY year_month
        )                                                          AS prior_month_share,
        tccc_share_imputed - LAG(tccc_share_imputed, 1) OVER (
            PARTITION BY market, category
            ORDER BY year_month
        )                                                          AS share_change_pp   -- percentage points
    FROM share_clean
)

SELECT
    year_month,
    market,
    category,
    ROUND(tccc_share * 100, 1)        AS tccc_share_pct,
    ROUND(prior_month_share * 100, 1) AS prior_month_pct,
    ROUND(share_change_pp * 100, 2)   AS share_chg_pp,
    ROUND(total_cat_volume_kuc, 1)    AS total_cat_vol_kuc,
    ROUND(avg_price_usd, 2)           AS avg_price_usd,
    data_status,
    -- Flag for "Declining Trademarks" Nielsen report:
    -- share drop > 0.5pp in a single month
    CASE
        WHEN share_change_pp < -0.005 THEN 'DECLINING'
        WHEN share_change_pp >  0.005 THEN 'GAINING'
        ELSE                               'STABLE'
    END AS share_movement_flag
FROM share_with_mom
ORDER BY year_month DESC, share_chg_pp ASC;   -- ascending = biggest declines first


/* ============================================================
   Q4 — MAIN KPI: ECAF TOTAL VOLUME & NET REVENUE DASHBOARD
   Business question: What is the current Year-to-Date volume
   and revenue by market, with TALY (This Year vs Last Year)
   variance? This is the primary KPI used in board-level
   Quarterly Business Reviews.
   ============================================================ */

-- Decision: I segment by full year and use FILTER (WHERE ...)
-- syntax for readability over nested CASE-WHEN aggregations.
-- The TALY metric is the standard Coca-Cola operating
-- vocabulary for prior-year comparison.
--
-- More complex version: extend to include a TALLY (Target
-- Aligned Last Year) column by joining a planning table that
-- stores market-level volume targets.

WITH annual_summary AS (
    SELECT
        EXTRACT(YEAR FROM week_start_date)::INT  AS fiscal_year,
        market,
        category,
        SUM(CASE WHEN volume_uc > 0 THEN volume_uc ELSE 0 END)     AS total_vol_uc,
        SUM(CASE WHEN net_revenue_usd > 0 THEN net_revenue_usd
                 ELSE 0 END)                                         AS total_rev_usd,
        COUNT(DISTINCT week_label)                                   AS weeks_reported
    FROM sales_volume
    WHERE price_per_uc_usd > 0
    GROUP BY 1, 2, 3
),

pivoted AS (
    SELECT
        market,
        category,
        MAX(CASE WHEN fiscal_year = 2023 THEN total_vol_uc   END) AS vol_2023,
        MAX(CASE WHEN fiscal_year = 2024 THEN total_vol_uc   END) AS vol_2024,
        MAX(CASE WHEN fiscal_year = 2023 THEN total_rev_usd  END) AS rev_2023,
        MAX(CASE WHEN fiscal_year = 2024 THEN total_rev_usd  END) AS rev_2024
    FROM annual_summary
    GROUP BY 1, 2
)

SELECT
    market,
    category,
    ROUND(vol_2023, 0)                                              AS vol_2023_uc,
    ROUND(vol_2024, 0)                                              AS vol_2024_uc,
    ROUND(vol_2024 - vol_2023, 0)                                   AS vol_taly_uc,
    ROUND(100.0 * (vol_2024 - vol_2023) / NULLIF(vol_2023, 0), 1)  AS vol_taly_pct,
    ROUND(rev_2023, 0)                                              AS rev_2023_usd,
    ROUND(rev_2024, 0)                                              AS rev_2024_usd,
    ROUND(rev_2024 - rev_2023, 0)                                   AS rev_taly_usd,
    ROUND(100.0 * (rev_2024 - rev_2023) / NULLIF(rev_2023, 0), 1)  AS rev_taly_pct
FROM pivoted
ORDER BY market, category;


/* ============================================================
   Q5 — CHANNEL MIX SHIFT ANALYSIS
   Business question: Is the business shifting volume toward
   or away from high-margin channels (Modern Trade, On-Premise)
   over time? This feeds the Annual Industry Estimates process
   and long-range planning.
   ============================================================ */

-- Decision: Expressing channel volume as a % of total market
-- volume in each period is more informative than raw units
-- because it controls for market-level growth and isolates
-- structural channel mix changes.
--
-- More complex version: weight channel contribution by
-- gross margin per channel (if margin data were available)
-- to produce a "revenue quality" index.

WITH channel_vol AS (
    SELECT
        EXTRACT(YEAR FROM week_start_date)::INT  AS fiscal_year,
        EXTRACT(QUARTER FROM week_start_date)::INT AS fiscal_quarter,
        market,
        TRIM(channel)                             AS channel,
        SUM(CASE WHEN volume_uc > 0 THEN volume_uc ELSE 0 END) AS vol_uc
    FROM sales_volume
    WHERE price_per_uc_usd > 0
    GROUP BY 1, 2, 3, 4
),

market_total AS (
    SELECT
        fiscal_year,
        fiscal_quarter,
        market,
        SUM(vol_uc) AS total_market_vol_uc
    FROM channel_vol
    GROUP BY 1, 2, 3
)

SELECT
    cv.fiscal_year,
    cv.fiscal_quarter,
    cv.market,
    cv.channel,
    ROUND(cv.vol_uc, 0)                                                AS channel_vol_uc,
    ROUND(mt.total_market_vol_uc, 0)                                   AS market_total_uc,
    ROUND(100.0 * cv.vol_uc / NULLIF(mt.total_market_vol_uc, 0), 1)   AS channel_mix_pct,
    -- Quarter-on-quarter channel mix change (percentage points)
    ROUND(
        (100.0 * cv.vol_uc / NULLIF(mt.total_market_vol_uc, 0))
        - LAG(100.0 * cv.vol_uc / NULLIF(mt.total_market_vol_uc, 0), 1) OVER (
            PARTITION BY cv.market, cv.channel
            ORDER BY cv.fiscal_year, cv.fiscal_quarter
          )
    , 1) AS qoq_mix_chg_pp
FROM channel_vol cv
JOIN market_total mt
  ON  cv.fiscal_year    = mt.fiscal_year
  AND cv.fiscal_quarter = mt.fiscal_quarter
  AND cv.market         = mt.market
ORDER BY cv.market, cv.channel, cv.fiscal_year, cv.fiscal_quarter;
