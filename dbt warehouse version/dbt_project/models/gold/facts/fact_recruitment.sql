{{ config(
    materialized='view',
    schema='gold'
) }}

SELECT 
    ROW_NUMBER() OVER (ORDER BY Req_ID) AS fact_recruitment_id,
    Req_ID AS req_id,
    Candidate_ID AS candidate_id,
    CASE 
        WHEN Employee_ID IS NOT NULL AND Employee_ID != '' 
        THEN CAST(SUBSTRING(Employee_ID, 5, 10) AS INT) 
        ELSE NULL 
    END AS employee_key,
    CASE Sourcing_Channel
        WHEN 'Employee_Referral' THEN 1
        WHEN 'Agency' THEN 2
        WHEN 'Job_Board' THEN 3
        WHEN 'Internal_Transfer' THEN 4
        WHEN 'Campus' THEN 5
        WHEN 'LinkedIn' THEN 6
        ELSE NULL
    END AS channel_key,
    Pipeline_Status AS pipeline_status,
    Funnel_Stage AS funnel_stage,
    Days_to_Fill AS days_to_fill,
    Sourcing_Cost AS sourcing_cost,
    Cost_of_Vacancy AS cost_of_vacancy,
    Total_Acquisition_Cost AS total_acquisition_cost,
    Skill_Score AS skill_score,
    Culture_Score AS culture_score,
    Potential_Score AS potential_score,
    LQI AS lqi,
    True_LQI AS true_lqi,
    Bias_Flag AS bias_flag,
    LQI_Bias_Deflation AS lqi_bias_deflation,
    Is_High_Potential AS is_high_potential
FROM {{ ref('slv_recruitment') }}
