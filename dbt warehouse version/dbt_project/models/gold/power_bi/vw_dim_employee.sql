{{ config(
    materialized='view',
    schema='gold'
) }}

SELECT * FROM {{ ref('dim_employee') }}
