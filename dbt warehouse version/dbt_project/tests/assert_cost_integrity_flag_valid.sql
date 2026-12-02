-- Tests that acquisition cost integrity holds across all recruitment records
-- Returns records only if (Sourcing_Cost + Cost_of_Vacancy) does not match Total_Acquisition_Cost

SELECT 
    Req_ID,
    Sourcing_Cost,
    Cost_of_Vacancy,
    Total_Acquisition_Cost,
    (Sourcing_Cost + Cost_of_Vacancy) AS Calculated_Total
FROM {{ ref('slv_recruitment') }}
WHERE ABS((Sourcing_Cost + Cost_of_Vacancy) - Total_Acquisition_Cost) > 0.01
