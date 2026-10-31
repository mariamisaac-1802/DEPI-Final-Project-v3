# Enterprise HR Analytics: Power BI Business Questions Catalog
## Virtualized Gold Data Warehouse Consumption Layer

| Document Metadata | Specification |
| :--- | :--- |
| **Document Title** | Enterprise People Analytics — Power BI Business Questions & KPI Catalog |
| **Project** | Enterprise No-Exit Strategy Data Warehouse & Analytics Platform |
| **Architecture** | Medallion Data Architecture (Microsoft SQL Server — Gold Serving Layer) |
| **Target BI Tool** | Microsoft Power BI (Desktop & Service) |
| **Target Audience** | CHRO, VP of People Operations, Talent Acquisition Heads, Business Unit Directors, DEI Officers, Total Rewards Executives, and BI Developers |
| **Version** | 1.0 (Production-Ready) |
| **Status** | Approved for BI Dashboard Implementation |

---

## 1. Executive Summary & Semantic Layer Architecture

This catalog establishes the definitive set of business, analytical, and diagnostic questions designed for executive and operational Power BI dashboards. Every question is anchored directly to the **Gold Serving Views** of the Enterprise Data Warehouse, abstracting over 820,000 operational records, external macroeconomic benchmarks (BLS OEWS, JOLTS, FRED CPI-U), and machine learning flight-risk predictions.

### 1.1 Gold Layer Serving Views Reference Matrix

```mermaid
flowchart TD
    subgraph DIMS["Conformed Dimension Views"]
        D1["vw_dim_employee<br/>(Demographics, Base Salary, LQI)"]
        D2["vw_dim_date<br/>(Calendar, Fiscal Periods 2018-2026)"]
        D3["vw_dim_department<br/>(Business Units & Headcount)"]
        D4["vw_dim_manager<br/>(Leadership Efficacy, Bias Flags)"]
        D5["vw_dim_recruitment_channel<br/>(Sourcing Categories)"]
        D6["vw_dim_role_benchmark<br/>(38 SOC Roles & BLS Wage Benchmarks)"]
        D7["vw_dim_employee_scd2<br/>(SCD Type 2: Career Epochs & Promotions)"]
    end

    subgraph FACTS["Fact & ML Serving Views"]
        F1["vw_fact_recruitment<br/>(Costs, Days to Fill, Bias Audit)"]
        F2["vw_fact_performance<br/>(Quarterly KPI, Quality, Skill)"]
        F3["vw_fact_pulse<br/>(Monthly Engagement & Culture Bands)"]
        F4["vw_fact_lifecycle<br/>(Tenure, Comp-vs-Market, Exit Reason)"]
        F5["vw_fact_wage_equity_benchmark<br/>(BLS OEWS Percentiles & Inflation)"]
        F6["vw_fact_exit_macro_comparison<br/>(BLS JOLTS Quits vs Internal Exits)"]
        F7["vw_ml_predictions_attrition<br/>(ML Probabilities & Risk Tiers)"]
    end

    DIMS --> FACTS
```

---

## 2. Core Business Questions Catalog by Domain

---

### Domain 1: Workforce Demographics, Organizational Structure & Career Progression
* **Underlying Views:** `vw_dim_employee`, `vw_dim_department`, `vw_dim_employee_scd2`, `vw_dim_date`
* **Grain:** 1 row per employee snapshot (`vw_dim_employee`) / 1 row per career epoch (`vw_dim_employee_scd2`)
* **Primary Stakeholders:** CHRO, VP of People Operations, Department Directors

#### Strategic & Executive Questions
1. **Headcount & Spans of Control:** What is our total active workforce headcount by department, and how has the managerial span of control (direct reports per manager) evolved over time?
2. **Diversity Representation:** How is diversity (gender, ethnicity, age brackets) distributed across business units, executive leadership, and individual contributor roles?
3. **Education Alignment:** Does educational attainment (High School, Bachelors, Masters, PhD) correlate with higher starting base salaries, faster career progression, or specific job roles?

#### Diagnostic & Longitudinal Questions (SCD Type 2)
4. **Promotion Velocity:** What is the average elapsed tenure (months) before an employee earns their first formal vertical promotion, and how does this velocity differ across departments and demographics?
5. **Organizational Mobility Patterns:** How frequently do employees transition laterally across departments or reporting lines before attaining senior roles (`change_reason = 'Promotion_And_Comp_Progression'`)?
6. **Career Salary Compound Growth:** Tracking career milestones via `vw_dim_employee_scd2`, what is the annualized compensation growth rate from onboarding (`version = 1`) to current state (`is_current = 1`) across functional job families?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Decomposition Tree (Headcount drill-down by Dept $\to$ Role $\to$ Gender), Sankey Diagram (Role mobility), Clustered Bar Chart (Salary Band by Age Band).
* **Core DAX:**
  ```dax
  Active Headcount = CALCULATE(COUNTROWS(vw_dim_employee), vw_fact_lifecycle[is_active] = 1)
  Avg Promotion Velocity Months = AVERAGE(vw_dim_employee_scd2[valid_to]) -- calculated on promotion epoch duration
  ```

---

### Domain 2: Talent Acquisition Economics, Funnel Velocity & Sourcing Channel ROI
* **Underlying Views:** `vw_fact_recruitment`, `vw_dim_recruitment_channel`, `vw_dim_date`, `vw_dim_employee`
* **Grain:** 1 row per Job Application / Requisition (`req_id`)
* **Primary Stakeholders:** Head of Global Recruiting, VP of Talent Acquisition, Financial Controllers

#### Strategic & Descriptive Questions
7. **True Cost of Acquisition:** What is the true Cost per Hire across channels when combining direct third-party `sourcing_cost` with the business productivity loss incurred during vacancy (`cost_of_vacancy`)?
8. **Channel Yield & Conversion:** Which sourcing channels (Employee Referral, Agency, Job Board, LinkedIn, Campus, Internal Transfer) deliver the highest applicant-to-hire conversion rates?
9. **Requisition Latency:** What is the average `days_to_fill` across departments, and which specialized technical roles consistently experience vacancy durations exceeding 60 days?

#### Prescriptive & Financial Optimization Questions
10. **Third-Party Agency vs. Referral ROI:** External recruiting agencies average \$12,000 in direct fees and \$59,776 in total acquisition spend per hire. How much total spend would the organization save annually if 30% of agency requisitions were shifted to internal Employee Referrals (\$1,500 bonus)?
11. **Funnel Drop-Off Points:** At which specific recruiting funnel stage (`Screening`, `Assessment`, `Interview`, `Offer`) do qualified candidates abandon the process, withdraw, or reject offers?
12. **Post-Hire Quality by Channel:** Do high-cost sourcing channels yield higher initial potential scores (`is_high_potential`) or higher 12-month retention rates compared to lower-cost inbound channels?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Funnel Chart (Conversion rates by stage), Scatter Plot (`days_to_fill` vs. `total_acquisition_cost`), What-If Parameter Slider (Agency-to-Referral shift cost savings).
* **Core DAX:**
  ```dax
  Avg Total Cost Per Hire = DIVIDE(SUM(vw_fact_recruitment[total_acquisition_cost]), CALCULATE(COUNTROWS(vw_fact_recruitment), vw_fact_recruitment[pipeline_status] = "Hired"), 0)
  Channel Conversion Rate % = DIVIDE(CALCULATE(COUNTROWS(vw_fact_recruitment), vw_fact_recruitment[pipeline_status] = "Hired"), COUNTROWS(vw_fact_recruitment), 0) * 100
  ```

---

### Domain 3: Diversity, Equity & Inclusion (DEI) & Algorithmic Fairness Audit
* **Underlying Views:** `vw_fact_recruitment`, `vw_dim_employee`
* **Grain:** 1 row per applicant evaluation
* **Primary Stakeholders:** Chief Diversity Officer, Legal Counsel, Talent Assessment Review Board

#### Diagnostic & Regulatory Audit Questions
13. **Algorithmic Deflation Exposure:** What percentage of total job applicants suffered algorithmic score deflation (`bias_flag = 1`), and what was the average point deficit (`lqi_bias_deflation`) between their observed `lqi` and unpenalized `true_lqi`?
14. **Protected Demographic Disparities:** Which demographic groups (gender, ethnicity, age brackets) experienced a disproportionate incidence of algorithmic assessment bias?
15. **Unintended Candidate Disqualification:** How many candidates who failed pre-hire assessment thresholds under their deflated `lqi` would have passed under their `true_lqi`?
16. **Post-Hire Performance of Flagged Talent:** For candidates who overcame deflated assessment scores and were hired, did their subsequent quarterly KPI performance match their `true_lqi` rather than their penalized `lqi`?
17. **Four-Fifths (80%) Rule Compliance:** Does the hiring selection rate for any minority applicant cohort fall below 80% of the selection rate for the highest-performing group due to assessment scoring mechanics?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Scatter Plot (`True_LQI` vs. `LQI` with 45-degree parity reference line), Stacked Bar Chart (Bias rate % by Ethnicity & Gender), Impact Audit Table.
* **Core DAX:**
  ```dax
  Assessment Bias Incident Rate % = DIVIDE(CALCULATE(COUNTROWS(vw_fact_recruitment), vw_fact_recruitment[bias_flag] = TRUE()), COUNTROWS(vw_fact_recruitment), 0) * 100
  Avg LQI Deflation Points = CALCULATE(AVERAGE(vw_fact_recruitment[lqi_bias_deflation]), vw_fact_recruitment[bias_flag] = TRUE())
  ```

---

### Domain 4: Managerial Efficacy, Leadership Impact & Toxic Management Auditing
* **Underlying Views:** `vw_dim_manager`, `vw_dim_employee`, `vw_fact_lifecycle`, `vw_fact_pulse`, `vw_fact_performance`
* **Grain:** 1 row per people manager (`manager_id`)
* **Primary Stakeholders:** CHRO, Business Unit Vice Presidents, Leadership Development Directors

#### Diagnostic & Leadership Impact Questions
18. **Turnover Disparity by Manager Quality:** What is the attrition rate of teams led by `Toxic_Manager` leaders (68.0%) compared to teams led by `Exemplary_Manager` leaders (49.4%), and what is the net excess turnover attributable to bad management?
19. **Sentiment Degradation Under Toxic Leadership:** How rapidly do employee monthly pulse scores (`monthly_pulse_score`) decline following transfer or assignment to a manager flagged with `is_bad_manager = 1`?
20. **Managerial Appraisal Bias:** Do managers flagged with `is_biased_manager = 1` assign systematically lower quarterly `kpi_achievement` or `quality_of_work` ratings to demographic subgroups than non-biased peers?
21. **Organizational Headcount Exposure:** Exactly how many active employees are currently supervised by the 60 identified toxic or biased managers?
22. **Targeted Leadership Intervention:** Which specific line managers exhibit negative `manager_effect` coefficients worse than -0.15 combined with team turnover rates above 65%, warranting immediate 360-degree review, coaching, or team reassignment?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Scatter Visual (`Manager Effect` on X-axis vs. `Team Turnover Rate %` on Y-axis with bubble size representing Headcount), 100% Stacked Bar (Attrition % by Manager Category).
* **Core DAX:**
  ```dax
  Toxic Manager Excess Turnover Pts = 
  VAR ToxicRate = CALCULATE([Turnover Rate %], vw_dim_manager[manager_category] = "Toxic_Manager")
  VAR ExemplaryRate = CALCULATE([Turnover Rate %], vw_dim_manager[manager_category] = "Exemplary_Manager")
  RETURN ToxicRate - ExemplaryRate
  ```

---

### Domain 5: Longitudinal Performance Dynamics, Work Quality & Skill Acquisition
* **Underlying Views:** `vw_fact_performance`, `vw_dim_employee`, `vw_dim_date`, `vw_dim_department`
* **Grain:** 1 row per employee per evaluation quarter (`employee_key`, `quarter_label`)
* **Primary Stakeholders:** Performance Management Directors, Department Heads, People Analytics Specialists

#### Operational & Longitudinal Questions
23. **Performance Trajectory over Tenure:** How does quarterly `kpi_achievement` evolve over tenure? At what quarter (e.g., Quarter 4 vs. Quarter 12) does employee productivity peak, plateau, or experience a slump?
24. **Output vs. Deliverable Quality:** Is there an organizational disconnect between goal completion volume (`kpi_achievement`) and deliverable quality (`quality_of_work`) across technical versus non-technical teams?
25. **Skill Growth as a Promotion Catalyst:** Does a high `skill_acquisition_score` predict accelerated vertical promotion and salary growth in `vw_dim_employee_scd2`?
26. **Departmental Performance Volatility:** Which departments demonstrate high quarter-over-quarter swings in `quarterly_performance_index`, and does this volatility correlate with manager changes or reorganizations?
27. **Talent Grid Positioning:** What percentage of our workforce currently falls into the "High Potential / High Performance" tier of our 9-Box talent grid versus the "Low Performance / Low Potential" risk tier?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** 9-Box Grid (`KPI_Achievement` vs. `Potential_Score`), Multi-line Trend (Quarterly performance indices over tenure quarters), Departmental Heatmap.
* **Core DAX:**
  ```dax
  Avg Quarterly Performance Index = AVERAGE(vw_fact_performance[quarterly_performance_index])
  High Performer Ratio % = DIVIDE(CALCULATE(COUNTROWS(vw_fact_performance), vw_fact_performance[performance_band] = "Exceeds_Expectations"), COUNTROWS(vw_fact_performance), 0) * 100
  ```

---

### Domain 6: Continuous Pulse Sentiment, Culture Health & Early Disengagement Warning
* **Underlying Views:** `vw_fact_pulse`, `vw_dim_department`, `vw_dim_manager`, `vw_dim_date`
* **Grain:** 1 row per employee per calendar month (`employee_key`, `year_month`)
* **Primary Stakeholders:** Chief People Officer, Employee Experience (EX) Leaders, HRBPs

#### Trend & Early Warning Questions
28. **Enterprise Culture Trajectory:** What is the enterprise-wide average pulse score trend over the past 24 months, and which departments show persistent negative culture trends (`culture_band = 'Low'`)?
29. **Disengagement Lead-Time:** On average, how many months prior to voluntary resignation does an employee's sentiment score drop into the disengaged zone (`monthly_pulse_score < 50`)?
30. **Rolling Sentiment Slippage:** How many active employees currently exhibit a declining `rolling_3m_pulse_avg` of 15% or greater over consecutive months?
31. **Post-Onboarding Morale Slump:** In which month of employment does the initial new-hire engagement score decline most steeply across departments?
32. **Pulse Health by Manager Category:** What proportion of team members under "Toxic Managers" are flagged with `is_disengaged_flag = 1` compared to organizational benchmarks?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Area Chart (Rolling 3-month sentiment average over time), Matrix visual (Monthly sentiment status by department with conditional heatmap formatting), KPI Card (Disengaged employee count).
* **Core DAX:**
  ```dax
  Rolling 3M Pulse Score = 
  CALCULATE(
      AVERAGE(vw_fact_pulse[monthly_pulse_score]),
      DATESINPERIOD(vw_dim_date[full_date], MAX(vw_dim_date[full_date]), -3, MONTH)
  )
  Active Disengaged Headcount = CALCULATE(DISTINCTCOUNT(vw_fact_pulse[employee_key]), vw_fact_pulse[is_disengaged_flag] = 1, vw_fact_pulse[year_month] = MAX(vw_fact_pulse[year_month]))
  ```

---

### Domain 7: Employee Retention Dynamics, Tenure Inflection & Separation Root Causes
* **Underlying Views:** `vw_fact_lifecycle`, `vw_dim_employee`, `vw_dim_department`, `vw_dim_date`
* **Grain:** 1 row per employee lifecycle history
* **Primary Stakeholders:** CHRO, Business Unit Directors, HR Business Partners

#### Diagnostic & Root Cause Questions
33. **Voluntary vs. Involuntary Exit Breakdown:** What proportion of total enterprise separations is voluntary (`Voluntary_Better_Offer`, `Voluntary_Low_Engagement`, `Voluntary_Personal`) versus involuntary (`Involuntary_Performance`, `Involuntary_Restructure`)?
34. **Tenure Inflection Points:** In which tenure brackets (`0_to_6_Months`, `6_to_12_Months`, `1_to_2_Years`, `2_Plus_Years`) are voluntary resignations concentrated, and what reasons dominate each bracket?
35. **Regrettable Attrition Volume:** How many departed employees were top performers (`avg_kpi_career > 0.85`) who left voluntarily for a "Better Offer"?
36. **Promotion Stagnation Penalty:** What is the attrition rate of employees with 24+ months of tenure who received 0 promotions versus those who received at least 1 promotion?
37. **Salary Progression Disparity:** Did departed employees experience significantly lower cumulative `salary_growth_pct` during their tenure compared to active peers in the same job role?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Separation Tree (Decomposition Tree drilling into Exit Reasons $\to$ Tenure Bands $\to$ Departments), Survival Curve (Retention % by Tenure Months), Donut Chart (Voluntary vs Involuntary).
* **Core DAX:**
  ```dax
  Enterprise Turnover Rate % = DIVIDE(CALCULATE(COUNTROWS(vw_fact_lifecycle), vw_fact_lifecycle[is_active] = 0), COUNTROWS(vw_fact_lifecycle), 0) * 100
  Regrettable Voluntary Exits = CALCULATE(COUNTROWS(vw_fact_lifecycle), vw_fact_lifecycle[is_active] = 0, vw_fact_lifecycle[exit_reason] = "Voluntary_Better_Offer", vw_fact_lifecycle[avg_kpi_career] >= 0.85)
  ```

---

### Domain 8: Total Rewards, Wage Equity & External Market Benchmarking (BLS OEWS & Macro JOLTS)
* **Underlying Views:** `vw_fact_wage_equity_benchmark`, `vw_dim_role_benchmark`, `vw_fact_exit_macro_comparison`
* **Grain:** 1 row per employee wage equity position / 1 row per calendar month macro comparison
* **Primary Stakeholders:** VP of Total Rewards, Compensation Committees, CFO

#### Strategic Market Alignment Questions
38. **Market Percentile Positioning:** What percentage of our active workforce is compensated below the BLS OEWS 25th market percentile (`market_p25_at_hire`), placing them at severe flight risk?
39. **Internal Wage Compression & Dollar Variance:** What is the cumulative dollar variance (`dollar_variance_to_median_current`) required to bring all below-market employees up to the market 50th percentile (P50)?
40. **Inflation Erosion on Real Compensation:** When discounting final salaries against cumulative CPI inflation since 2018 (`real_final_salary_2018_dollars`), what percentage of our workforce has experienced negative real wage growth despite nominal merit raises?
41. **Internal Turnover vs. Macroeconomic Quits (BLS JOLTS):** Does our monthly voluntary exit rate move in lockstep with national BLS JOLTS quit rates and job opening rates, or are our departures driven by internal company friction?
42. **Compensation Deficit as an Exit Driver:** Are voluntary departures citing `Voluntary_Better_Offer` disproportionately clustered among personnel whose compensation fell below the BLS market median?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Box-and-Whisker Plots (Internal salary distribution vs. BLS OEWS P25, P50, P75 markers by Role), Dual-Axis Line Chart (Internal Voluntary Quit % vs. BLS National/Tech Quit Rate over time).
* **Core DAX:**
  ```dax
  Compa-Ratio vs Market Median = DIVIDE(AVERAGE(vw_fact_wage_equity_benchmark[base_salary]), AVERAGE(vw_fact_wage_equity_benchmark[market_median_at_hire]), 1)
  Total Market Equity Deficit ($) = SUMX(FILTER(vw_fact_wage_equity_benchmark, vw_fact_wage_equity_benchmark[dollar_variance_to_median_current] < 0), ABS(vw_fact_wage_equity_benchmark[dollar_variance_to_median_current]))
  ```

---

### Domain 9: Predictive Flight Risk, Machine Learning Scoring & Proactive Retention
* **Underlying Views:** `vw_ml_predictions_attrition`, `vw_ml_feature_employee_attrition`, `vw_fact_lifecycle`
* **Grain:** 1 row per employee ML inference vector
* **Primary Stakeholders:** HR Business Partners, Retention Taskforce, Department Directors

#### Predictive & Prescriptive Action Questions
43. **Critical Flight Risk Headcount & Financial Exposure:** How many active employees are classified in the `Critical` (>75% probability) or `High` (55-75% probability) flight-risk tiers, and what is the total annualized payroll exposed?
44. **Key Behavioral Attrition Drivers:** Across the 25 features in `vw_ml_feature_employee_attrition`, which attributes (`pulse_volatility`, `comp_vs_market`, `is_bad_manager`, `promotion_count`) exert the strongest predictive weight on model scoring?
45. **High-Value Flight Risk Roster:** Which employees in the `Critical` risk tier possess both exceptional performance (`avg_kpi_career > 0.85`) and high growth potential (`potential_score > 80`), representing immediate retention intervention priorities?
46. **Departmental Flight Risk Concentration:** Which business units currently carry the highest concentration of high-risk personnel, posing imminent operational risks to business deliverables?
47. **Retention What-If Scenario:** If HR executes targeted market equity wage increases for underpaid critical-risk talent, what proportion of those employees are projected to shift down to the `Medium` or `Low` flight risk tier?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Risk Tier Donut Chart (`Critical`, `High`, `Medium`, `Low`), Interactive Action Roster Table (Filterable by HRBP with direct drill-down into employee feature vectors), Department Risk Heatmap.
* **Core DAX:**
  ```dax
  Critical Flight Risk Headcount = CALCULATE(COUNTROWS(vw_ml_predictions_attrition), vw_ml_predictions_attrition[predicted_risk_tier] = "Critical", vw_ml_predictions_attrition[actual_status] = "Active")
  Exposed Payroll at Risk = CALCULATE(SUM(vw_dim_employee[base_salary]), FILTER(vw_ml_predictions_attrition, vw_ml_predictions_attrition[predicted_risk_tier] IN {"Critical", "High"}))
  ```

---

## 3. Cross-Dimensional Data Intersection Matrix

To verify that the catalog comprehensively touches all enterprise data warehouse dimensions, the matrix below outlines how each core dimension interacts with our primary fact domains:

| Dimension / Aspect | Talent Acquisition (`fact_recruitment`) | Employee Performance (`fact_performance`) | Continuous Sentiment (`fact_pulse`) | Lifecycle & Attrition (`fact_lifecycle` / `ml`) | Total Rewards & Market (`wage_equity`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Demographic** (Gender, Ethnicity, Age, Edu) | Pre-employment bias audit (`bias_flag`, `lqi_bias_deflation`) | Performance appraisal rating equity across cohorts | Demographic sentiment variance and culture bands | Attrition rate disparity across demographic groups | Internal gender and ethnic pay equity vs. market |
| **Organizational** (Department, Role, Seniority) | Cost per hire and vacancy latency by job family | KPI achievement and deliverable quality by department | Departmental morale and disengagement index | Turnover rate and replacement costs by department | Role compensation positioning vs. BLS SOC codes |
| **Leadership** (Manager ID, Category, Effect) | N/A (Candidate stage) | Managerial appraisal rating severity / leniency | Sentiment degradation under toxic managers | Team turnover penalty under bad managers (+18.6%) | Merit promotion frequency approved by manager type |
| **Temporal** (Calendar, Fiscal, Tenure) | Sourcing funnel conversion velocity (`days_to_fill`) | Quarter-over-quarter skill acquisition trajectory | Longitudinal rolling 3-month pulse trajectories | Tenure inflection risk points (0-6m vs. 1-2y) | Real wage purchasing power vs. CPI inflation (2018-2024) |
| **Economic & Financial** (Salary, Costs, Market) | Direct sourcing spend vs. cost of vacancy | Goal achievement vs. compensation level | Pay satisfaction reflected in survey pulse scores | Below-market comp driving "Better Offer" departures | Dollar variance to BLS OEWS 50th percentile |

---

## 4. Recommended 5-Page Power BI Information Architecture

To translate these 47 questions into an intuitive executive reporting suite, the BI engineering team should implement the following multi-page report structure:

```
├── Page 1: Executive Workforce & Career Mobility Cockpit (CHRO Overview)
│   ├── Top KPI Ribbon: Total Headcount, Active Headcount, Enterprise Turnover %, Avg Pulse Score, Total Acquisition Spend
│   ├── Visual 1: Headcount Distribution by Department & Demographics (Stacked Bar)
│   ├── Visual 2: Career Epoch Velocity & Promotion Trajectory (SCD2 Timeline / Table)
│   └── Slicers: Fiscal Year, Department, Gender, Ethnicity, Age Band
│
├── Page 2: Talent Acquisition Economics & Algorithmic DEI Audit (Recruiting & Legal)
│   ├── Visual 1: Sourcing Spend ROI vs. Days to Fill (Scatter Plot with Channel Bubble Size)
│   ├── Visual 2: Candidate Funnel Conversion by Channel (Funnel Chart)
│   ├── Visual 3: Assessment Bias Audit: Observed LQI vs. True Potential (Scatter Plot with 45° Parity Line)
│   └── Visual 4: Score Deflation Summary Table by Protected Demographics
│
├── Page 3: Managerial Efficacy & Continuous Culture Health (People Operations)
│   ├── Visual 1: Turnover Disparity by Manager Category (Toxic vs. Exemplary Stacked Bar)
│   ├── Visual 2: Manager Effect Coefficient Distribution (Histogram with Zero-Effect Line)
│   ├── Visual 3: Enterprise Sentiment Trajectory & Rolling 3-Month Average (Line Chart)
│   └── Visual 4: Departmental Disengagement Heatmap (Matrix Table)
│
├── Page 4: Retention Diagnostics & Market Benchmark Integration (Total Rewards)
│   ├── Visual 1: Separation Root Cause Tree (Decomposition Tree: Status → Exit Reason → Tenure Band)
│   ├── Visual 2: Internal Salary Bands vs. BLS OEWS Percentiles P10-P90 (Box-and-Whisker Plot)
│   ├── Visual 3: Real Final Salary vs. Nominal Salary (CPI Inflation Discount Line Chart)
│   └── Visual 4: Internal Voluntary Quits vs. BLS JOLTS Macro Quit Rates (Dual-Axis Trend)
│
└── Page 5: ML Flight Risk & Proactive Retention Cockpit (HRBP Intervention Center)
    ├── Visual 1: Active Workforce by Predicted Flight Risk Tier (Donut Chart)
    ├── Visual 2: Urgent Regrettable Flight Risk Roster (Interactive Matrix: High KPI + High Risk)
    ├── Visual 3: Top Contributing Behavioral Features (Horizontal Bar Chart)
    └── Visual 4: What-If Compensation Adjustment Simulator (Scenario DAX Parameter)
```

---

## 5. Implementation Roadmap for the BI & Data Engineering Team

1. **Direct Connection:** Import all views via Microsoft SQL Server connector using direct view references (`vw_dim_*`, `vw_fact_*`, `vw_ml_*`).
2. **Relationships & Cross-Filtering:** Establish single-direction (1:Many) relationships from Dimension views (`vw_dim_employee`, `vw_dim_date`, `vw_dim_department`, `vw_dim_manager`, `vw_dim_recruitment_channel`) to Fact views.
3. **DAX Governance:** Organize all measures into dedicated `_Measures` tables categorized by business domain.
4. **Security & Data Privacy (RLS):** Implement Row-Level Security (RLS) based on Department and Data Classification tiers defined in our Governance Data Dictionary (restricting PII columns like Candidate IDs and exact compensation to authorized People Analytics roles).
