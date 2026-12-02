-- =============================================================================
-- SILVER LAYER DDL (DW-05)
-- Architecture: Medallion Data Warehouse - Silver Layer (Microsoft SQL Server)
-- Purpose: Conformed Entities, Business Rule Enrichment, Strict Consistency
-- Key Transformations:
--   1. Calculated business bands (Performance Band, Risk Tier, Tenure Bracket)
--   2. Algorithmic bias discrepancy auditing (LQI Deflation)
--   3. Manager category classification (Exemplary, Toxic, Biased)
--   4. Structural null resolution (Active_Employee, Has_Promotion flag)
-- =============================================================================
-- CAUTION: RUN ONCE DURING INITIAL ENVIRONMENT SETUP ONLY!
-- Executing this script tests whether the tables pre-exist and will DROP and
-- RECREATE them, causing PERMANENT LOSS of all previously loaded data.
-- Do NOT execute this script in an operational run unless an intentional,
-- full schema wipe and re-initialization is required.
-- =============================================================================

-- Drop tables in proper order
IF OBJECT_ID('dbo.slv_recruitment', 'U') IS NOT NULL DROP TABLE dbo.slv_recruitment;
GO
IF OBJECT_ID('dbo.slv_employees', 'U') IS NOT NULL DROP TABLE dbo.slv_employees;
GO
IF OBJECT_ID('dbo.slv_performance', 'U') IS NOT NULL DROP TABLE dbo.slv_performance;
GO
IF OBJECT_ID('dbo.slv_lifecycle', 'U') IS NOT NULL DROP TABLE dbo.slv_lifecycle;
GO
IF OBJECT_ID('dbo.slv_monthly_pulse', 'U') IS NOT NULL DROP TABLE dbo.slv_monthly_pulse;
GO

-- -----------------------------------------------------------------------------
-- 1. Table: slv_recruitment
-- -----------------------------------------------------------------------------
CREATE TABLE slv_recruitment (
    Req_ID                  VARCHAR(32) PRIMARY KEY,
    Candidate_ID            VARCHAR(32) NOT NULL,
    Employee_ID             VARCHAR(32),
    Pipeline_Status         VARCHAR(50) NOT NULL,
    Funnel_Stage            VARCHAR(30) NOT NULL,
    Vacancy_Start_Date      DATE,
    Hire_Date               DATE,
    Days_to_Fill            INTEGER NOT NULL,
    Sourcing_Channel        VARCHAR(50) NOT NULL,
    Sourcing_Cost           DECIMAL(10,2) NOT NULL,
    Cost_of_Vacancy         DECIMAL(10,2) NOT NULL,
    Total_Acquisition_Cost  DECIMAL(10,2) NOT NULL,
    Cost_Integrity_Flag     BIT NOT NULL,
    Skill_Score             DECIMAL(5,2) NOT NULL,
    Culture_Score           DECIMAL(5,2) NOT NULL,
    Potential_Score         DECIMAL(5,2) NOT NULL,
    LQI                     DECIMAL(5,2) NOT NULL,
    True_LQI                DECIMAL(5,2) NOT NULL,
    Bias_Flag               BIT NOT NULL,
    LQI_Bias_Deflation      DECIMAL(5,2) NOT NULL,
    Is_High_Potential       BIT NOT NULL,
    Gender                  VARCHAR(20) NOT NULL,
    Ethnicity               VARCHAR(50) NOT NULL,
    Age_Band                VARCHAR(20) NOT NULL,
    Education_Level         VARCHAR(30) NOT NULL,
    silver_updated_at       DATETIME2 NOT NULL
);
GO

CREATE INDEX idx_slv_rec_status ON slv_recruitment(Pipeline_Status);
CREATE INDEX idx_slv_rec_channel ON slv_recruitment(Sourcing_Channel);
GO

-- -----------------------------------------------------------------------------
-- 2. Table: slv_employees
-- -----------------------------------------------------------------------------
CREATE TABLE slv_employees (
    Employee_ID             VARCHAR(32) PRIMARY KEY,
    Candidate_ID            VARCHAR(32) NOT NULL,
    Hire_Date               DATE NOT NULL,
    Department              VARCHAR(50) NOT NULL,
    Role                    VARCHAR(100) NOT NULL,
    Base_Salary             INTEGER NOT NULL,
    Salary_Band             VARCHAR(30) NOT NULL,
    Manager_ID              VARCHAR(32) NOT NULL,
    Manager_Effect          DECIMAL(6,4) NOT NULL,
    Is_Bad_Manager          BIT NOT NULL,
    Is_Biased_Manager       BIT NOT NULL,
    Manager_Category        VARCHAR(50) NOT NULL,
    Assessment_Composite    DECIMAL(5,2) NOT NULL,
    Skill_Score             DECIMAL(5,2) NOT NULL,
    Culture_Score           DECIMAL(5,2) NOT NULL,
    Potential_Score         DECIMAL(5,2) NOT NULL,
    LQI                     DECIMAL(5,2) NOT NULL,
    Gender                  VARCHAR(20) NOT NULL,
    Ethnicity               VARCHAR(50) NOT NULL,
    Age_Band                VARCHAR(20) NOT NULL,
    Education_Level         VARCHAR(30) NOT NULL,
    silver_updated_at       DATETIME2 NOT NULL
);
GO

CREATE INDEX idx_slv_emp_dept ON slv_employees(Department);
CREATE INDEX idx_slv_emp_mgr ON slv_employees(Manager_ID);
GO

-- -----------------------------------------------------------------------------
-- 3. Table: slv_performance
-- -----------------------------------------------------------------------------
CREATE TABLE slv_performance (
    Employee_ID                 VARCHAR(32) NOT NULL,
    Quarter_Label               VARCHAR(10) NOT NULL,
    Quarter_Number              INTEGER NOT NULL,
    Quarter_Date                DATE NOT NULL,
    Tenure_Quarters             INTEGER NOT NULL,
    KPI_Achievement             DECIMAL(5,4) NOT NULL,
    Quality_of_Work             DECIMAL(5,4) NOT NULL,
    Skill_Acquisition_Score     DECIMAL(5,4) NOT NULL,
    Quarterly_Performance_Index DECIMAL(5,4) NOT NULL,
    Performance_Band            VARCHAR(30) NOT NULL,
    Quality_Band                VARCHAR(30) NOT NULL,
    silver_updated_at           DATETIME2 NOT NULL,
    PRIMARY KEY (Employee_ID, Quarter_Label)
);
GO

CREATE INDEX idx_slv_perf_emp ON slv_performance(Employee_ID);
CREATE INDEX idx_slv_perf_qtr ON slv_performance(Quarter_Date);
GO

-- -----------------------------------------------------------------------------
-- 4. Table: slv_lifecycle
-- -----------------------------------------------------------------------------
CREATE TABLE slv_lifecycle (
    Employee_ID             VARCHAR(32) PRIMARY KEY,
    Employment_Status       VARCHAR(20) NOT NULL,
    Is_Active               BIT NOT NULL,
    Hire_Date               DATE NOT NULL,
    Termination_Date        DATE,
    Total_Tenure_Months     INTEGER NOT NULL,
    Tenure_Band             VARCHAR(30) NOT NULL,
    Comp_vs_Market          DECIMAL(6,4) NOT NULL,
    Pay_Competitiveness     VARCHAR(30) NOT NULL,
    Final_Salary            INTEGER NOT NULL,
    Avg_KPI_Career          DECIMAL(5,4),
    Has_KPI_History         BIT NOT NULL,
    Promotion_Count         INTEGER NOT NULL,
    Has_Been_Promoted       BIT NOT NULL,
    Last_Promotion_Date     DATE,
    Exit_Reason             VARCHAR(50) NOT NULL,
    Attrition_Risk_Score    DECIMAL(5,2) NOT NULL,
    Risk_Tier               VARCHAR(30) NOT NULL,
    silver_updated_at       DATETIME2 NOT NULL
);
GO

CREATE INDEX idx_slv_life_status ON slv_lifecycle(Employment_Status);
CREATE INDEX idx_slv_life_risk ON slv_lifecycle(Risk_Tier);
GO

-- -----------------------------------------------------------------------------
-- 5. Table: slv_monthly_pulse
-- -----------------------------------------------------------------------------
CREATE TABLE slv_monthly_pulse (
    Employee_ID             VARCHAR(32) NOT NULL,
    Year_Month              VARCHAR(7) NOT NULL,
    Pulse_Date              DATE NOT NULL,
    Month_Number            INTEGER NOT NULL,
    Monthly_Pulse_Score     DECIMAL(5,2) NOT NULL,
    Culture_Band            VARCHAR(20) NOT NULL,
    Sentiment_Status        VARCHAR(30) NOT NULL,
    silver_updated_at       DATETIME2 NOT NULL,
    PRIMARY KEY (Employee_ID, Year_Month)
);
GO

CREATE INDEX idx_slv_pulse_emp ON slv_monthly_pulse(Employee_ID);
CREATE INDEX idx_slv_pulse_ym ON slv_monthly_pulse(Year_Month);
GO
