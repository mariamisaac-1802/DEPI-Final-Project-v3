{{ config(
    materialized='table',
    schema='silver'
) }}

WITH ranked AS (
    SELECT 
        *,
        ROW_NUMBER() OVER (
            PARTITION BY Req_ID 
            ORDER BY bronze_id DESC
        ) AS dedup_rank
    FROM {{ ref('brz_recruitment') }}
)
SELECT
    Req_ID,
    Candidate_ID,
    Employee_ID,
    Pipeline_Status,
    CASE Pipeline_Status
        WHEN 'Hired' THEN 'Hired'
        WHEN 'Rejected_Offer' THEN 'Offer_Stage'
        WHEN 'Failed_Assessment' THEN 'Assessment_Stage'
        WHEN 'Withdrawn' THEN 'Screening_Stage'
        WHEN 'No_Show' THEN 'Screening_Stage'
        ELSE 'Screening_Stage'
    END AS Funnel_Stage,
    Vacancy_Start_Date,
    Hire_Date,
    Days_to_Fill,
    Sourcing_Channel,
    Sourcing_Cost,
    Cost_of_Vacancy,
    Total_Acquisition_Cost,
    CASE 
        WHEN (Sourcing_Cost + Cost_of_Vacancy) = Total_Acquisition_Cost THEN 1 
        ELSE 0 
    END AS Cost_Integrity_Flag,
    Skill_Score,
    Culture_Score,
    Potential_Score,
    LQI,
    True_LQI,
    Bias_Flag,
    ROUND(True_LQI - LQI, 2) AS LQI_Bias_Deflation,
    CASE WHEN Potential_Score >= 80.0 THEN 1 ELSE 0 END AS Is_High_Potential,
    Gender,
    Ethnicity,
    Age_Band,
    Education_Level,
    CURRENT_TIMESTAMP AS silver_updated_at
FROM ranked
WHERE dedup_rank = 1
