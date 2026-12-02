{{ config(
    materialized='view',
    schema='gold'
) }}

SELECT 
    CAST(SUBSTRING(Manager_ID, 5, 10) AS INT) AS manager_key,
    Manager_ID AS manager_id,
    MAX(Manager_Effect) AS manager_effect,
    CAST(MAX(CAST(Is_Bad_Manager AS TINYINT)) AS BIT) AS is_bad_manager,
    CAST(MAX(CAST(Is_Biased_Manager AS TINYINT)) AS BIT) AS is_biased_manager,
    MAX(Manager_Category) AS manager_category
FROM {{ ref('slv_employees') }}
GROUP BY Manager_ID
