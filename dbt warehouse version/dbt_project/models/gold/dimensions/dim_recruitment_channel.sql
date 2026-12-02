{{ config(
    materialized='view',
    schema='gold'
) }}

SELECT 1 AS channel_key, 'Employee_Referral' AS channel_name, 'Internal_Network' AS channel_category
UNION ALL
SELECT 2, 'Agency', 'External_Staffing'
UNION ALL
SELECT 3, 'Job_Board', 'Inbound_Online'
UNION ALL
SELECT 4, 'Internal_Transfer', 'Internal_Mobility'
UNION ALL
SELECT 5, 'Campus', 'University_Relations'
UNION ALL
SELECT 6, 'LinkedIn', 'Direct_Sourcing'
