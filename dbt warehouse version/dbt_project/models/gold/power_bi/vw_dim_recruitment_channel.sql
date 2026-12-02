{{ config(materialized='view', schema='gold') }}
SELECT * FROM {{ ref('dim_recruitment_channel') }}
