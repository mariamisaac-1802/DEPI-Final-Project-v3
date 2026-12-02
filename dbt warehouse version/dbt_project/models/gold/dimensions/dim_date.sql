{{ config(
    materialized='view',
    schema='gold'
) }}

WITH Nums AS (
    SELECT TOP (3287) ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) - 1 AS n
    FROM sys.all_objects a CROSS JOIN sys.all_objects b
),
Dates AS (
    SELECT DATEADD(DAY, n, CAST('2018-01-01' AS DATE)) AS d
    FROM Nums
)
SELECT 
    CAST(CONVERT(VARCHAR(8), d, 112) AS INT) AS date_key,
    d AS full_date,
    CAST(((DATEPART(WEEKDAY, d) + @@DATEFIRST - 2) % 7) + 1 AS INT) AS day_of_week,
    DATENAME(WEEKDAY, d) AS day_name,
    DATEPART(DAY, d) AS day_of_month,
    DATEPART(DAYOFYEAR, d) AS day_of_year,
    DATEPART(ISO_WEEK, d) AS week_of_year,
    DATEPART(MONTH, d) AS month_number,
    DATENAME(MONTH, d) AS month_name,
    DATEPART(QUARTER, d) AS quarter_number,
    CONCAT(DATEPART(YEAR, d), 'Q', DATEPART(QUARTER, d)) AS quarter_label,
    DATEPART(YEAR, d) AS year,
    CONVERT(VARCHAR(7), d, 120) AS year_month,
    CAST(CASE WHEN ((DATEPART(WEEKDAY, d) + @@DATEFIRST - 2) % 7) + 1 >= 6 THEN 1 ELSE 0 END AS BIT) AS is_weekend,
    CAST(CASE WHEN d = EOMONTH(d) THEN 1 ELSE 0 END AS BIT) AS is_month_end,
    CAST(CASE WHEN d = EOMONTH(d) AND DATEPART(MONTH, d) IN (3, 6, 9, 12) THEN 1 ELSE 0 END AS BIT) AS is_quarter_end,
    CAST(CASE WHEN DATEPART(MONTH, d) >= 7 THEN DATEPART(YEAR, d) + 1 ELSE DATEPART(YEAR, d) END AS INT) AS fiscal_year,
    CAST(CASE WHEN DATEPART(MONTH, d) >= 7 THEN ((DATEPART(MONTH, d) - 7) / 3) + 1 ELSE ((DATEPART(MONTH, d) + 5) / 3) + 1 END AS INT) AS fiscal_quarter
FROM Dates
