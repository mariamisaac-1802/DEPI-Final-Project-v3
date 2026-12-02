{{ config(materialized='view', schema='gold') }}
SELECT * FROM {{ ref('fact_performance') }}
