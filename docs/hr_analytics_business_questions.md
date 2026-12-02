# Enterprise HR Analytics: Power BI Business Questions & Integrated Dashboard Catalog
## Virtualized Gold, External & ML v2 Serving Layer

| Document Metadata | Specification |
| :--- | :--- |
| **Document Title** | Enterprise People Analytics — Power BI Business Questions & Integrated Dashboard Catalog |
| **Project** | Enterprise No-Exit Strategy Data Warehouse & Analytics Platform |
| **Architecture** | Medallion Data Architecture (`no_exit_strategy_dw`) + Galaxy Semantic Model ([`HR_Analytics_Semantic_Model.pbix`](../HR_Analytics_Semantic_Model.pbix)) + Thin Report ([`Final model.pbix`](../Final%20model.pbix)) |
| **Target BI Tool** | Microsoft Power BI (Desktop & Service Shared Dataset) |
| **Target Audience** | CHRO, VP of People Operations, Talent Acquisition Heads, Business Unit Directors, DEI Officers, Total Rewards Executives, and BI Developers |
| **Version** | 2.0 (Aligned with Gold ML v2 Survival Model & `Final model.pbix`) |
| **Status** | Implemented across the 11-Page Executive Dashboard Suite ([`Final model.pbix`](../Final%20model.pbix)) |

---

## 1. Executive Summary & Semantic Layer Architecture

This catalog defines the 47 analytical and diagnostic business questions answered by the implemented **11-page Power BI reporting suite** ([`Final model.pbix`](../Final%20model.pbix)), which connects live (`pbiServiceLive`) to the published Power BI Service dataset ([`HR_Analytics_Semantic_Model.pbix`](../HR_Analytics_Semantic_Model.pbix)). Every question is anchored to the SQL Server **Gold, External, and Gold ML v2 Serving Views** (`vw_*`), abstracting 821,006 operational records, live BLS/FRED benchmarks, and month-3 survival attrition forecasts.

### 1.1 Gold, External & ML v2 Serving Views Reference Matrix

```mermaid
flowchart TD
    subgraph DIMS["Conformed & Reference Dimension Views"]
        D1["vw_dim_employee\n(Demographics, Base Salary, Manager Tier)"]
        D2["vw_dim_date\n(Calendar, Fiscal Periods 2018-2026)"]
        D3["vw_dim_department\n(Business Units & Headcount)"]
        D4["vw_dim_manager\n(Leadership Efficacy, Bias Flags)"]
        D5["vw_dim_recruitment_channel\n(6 Sourcing Categories)"]
        D6["vw_dim_role_benchmark\n(38 SOC Roles & BLS Wage Percentiles)"]
        D7["vw_dim_employee_scd2\n(SCD Type 2: Career Epochs & Promotions)"]
    end

    subgraph FACTS["Fact & ML v2 Survival Serving Views"]
        F1["vw_fact_recruitment\n(Costs, Days to Fill, Bias Audit)"]
        F2["vw_fact_performance\n(Quarterly KPI, Quality, Skill)"]
        F3["vw_fact_pulse\n(Monthly Engagement & Rolling 3M Avg)"]
        F4["vw_fact_lifecycle\n(Tenure, Comp-vs-Market, Exit Reason)"]
        F5["vw_fact_wage_equity_benchmark\n(BLS OEWS Percentiles & Real Salary)"]
        F6["vw_fact_exit_macro_comparison\n(BLS JOLTS Quits vs Internal Exits)"]
        F7["vw_ml_predictions_attrition\n(6/12/24/36m Survival Probabilities & Expected Exit Month)"]
        F8["vw_ml_feature_employee_attrition\n(Month-3 Non-Leaky Features & Fairness Audit)"]
        F9["vw_ml_model_metadata & vw_ml_feature_importance\n(Validation Metrics & Permutation Importance)"]
    end

    DIMS --> FACTS
```

---

## 2. Core Business Questions Catalog by Domain

---

### Domain 1: Workforce Demographics, Organizational Structure & Career Progression
* **Underlying Views:** `vw_dim_employee`, `vw_dim_department`, `vw_dim_employee_scd2`, `vw_dim_date`
* **Grain:** 1 row per employee (`vw_dim_employee`) / 1 row per career epoch (`vw_dim_employee_scd2`)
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
* **Visuals:** Decomposition Tree (Headcount drill-down by Dept -> Role -> Gender), Career Progression Table, Clustered Bar Chart (Salary Band by Age Band).
* **Core DAX:**
  ```dax
  Active Headcount =
  CALCULATE(COUNTROWS(vw_dim_employee), vw_fact_lifecycle[is_active] = 1)

  Avg Months to Promotion =
  AVERAGEX(
      FILTER(vw_dim_employee_scd2, vw_dim_employee_scd2[version] = 1 && vw_dim_employee_scd2[valid_to] < DATE(9999, 12, 31)),
      DATEDIFF(vw_dim_employee_scd2[valid_from], vw_dim_employee_scd2[valid_to], MONTH)
  )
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
11. **Funnel Drop-Off Points:** At which specific recruiting funnel stage (`Screening_Stage`, `Assessment_Stage`, `Offer_Stage`, `Hired`) do qualified candidates abandon the process, withdraw, or reject offers?
12. **Post-Hire Quality by Channel:** Do high-cost sourcing channels yield higher initial potential scores (`is_high_potential`) or higher 12-month retention rates compared to lower-cost inbound channels?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Funnel Chart (Conversion rates by stage), Scatter Plot (`days_to_fill` vs. `total_acquisition_cost`), What-If Parameter Slider (Agency-to-Referral shift cost savings).
* **Core DAX:**
  ```dax
  Avg Total Cost Per Hire =
  DIVIDE(
      SUM(vw_fact_recruitment[total_acquisition_cost]),
      CALCULATE(COUNTROWS(vw_fact_recruitment), vw_fact_recruitment[pipeline_status] = "Hired"),
      0
  )

  Channel Conversion Rate % =
  DIVIDE(
      CALCULATE(COUNTROWS(vw_fact_recruitment), vw_fact_recruitment[pipeline_status] = "Hired"),
      COUNTROWS(vw_fact_recruitment),
      0
  ) * 100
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
  Assessment Bias Incident Rate % =
  DIVIDE(
      CALCULATE(COUNTROWS(vw_fact_recruitment), vw_fact_recruitment[bias_flag] = 1),
      COUNTROWS(vw_fact_recruitment),
      0
  ) * 100

  Avg LQI Deflation Points =
  CALCULATE(AVERAGE(vw_fact_recruitment[lqi_bias_deflation]), vw_fact_recruitment[bias_flag] = 1)
  ```

---

### Domain 4: Managerial Efficacy, Leadership Impact & Toxic Management Auditing
* **Underlying Views:** `vw_dim_employee` (enriched with manager attributes), `vw_dim_manager`, `vw_fact_lifecycle`, `vw_fact_pulse`, `vw_fact_performance`
* **Grain:** 1 row per people manager (`manager_id`)
* **Primary Stakeholders:** CHRO, Business Unit Vice Presidents, Leadership Development Directors

#### Diagnostic & Leadership Impact Questions
18. **Turnover Disparity by Manager Quality:** What is the attrition rate of teams led by `Toxic_Manager` leaders (68.03%) compared to teams led by `Exemplary_Manager` leaders (49.44%), and what is the net excess turnover attributable to bad management?
19. **Sentiment Degradation Under Toxic Leadership:** How rapidly do employee monthly pulse scores (`monthly_pulse_score`) decline following assignment to a manager flagged with `is_bad_manager = 1`?
20. **Managerial Appraisal Bias:** Do managers flagged with `is_biased_manager = 1` assign systematically lower quarterly `kpi_achievement` or `quality_of_work` ratings to demographic subgroups than non-biased peers?
21. **Organizational Headcount Exposure:** Exactly how many active employees are currently supervised by the 60 identified toxic or biased managers?
22. **Targeted Leadership Intervention:** Which specific line managers exhibit negative `manager_effect` coefficients worse than -0.15 combined with team turnover rates above 65%, warranting immediate 360-degree review, coaching, or team reassignment?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Scatter Visual (`manager_effect` vs. `Turnover Rate` with bubble size representing Headcount), 100% Stacked Bar (Attrition % by `manager_category`).
* **Core DAX:**
  ```dax
  Toxic Excess Turnover Pts =
  VAR ToxicRate = CALCULATE([Turnover Rate], vw_dim_employee[manager_category] = "Toxic_Manager")
  VAR ExemplaryRate = CALCULATE([Turnover Rate], vw_dim_employee[manager_category] = "Exemplary_Manager")
  RETURN ToxicRate - ExemplaryRate
  ```

---

### Domain 5: Longitudinal Performance Dynamics, Work Quality & Skill Acquisition
* **Underlying Views:** `vw_fact_performance`, `vw_dim_employee`, `vw_dim_date`
* **Grain:** 1 row per employee per evaluation quarter (`employee_key`, `quarter_label`)
* **Primary Stakeholders:** Performance Management Directors, Department Heads, People Analytics Specialists

#### Operational & Longitudinal Questions
23. **Performance Trajectory over Tenure:** How does quarterly `kpi_achievement` evolve over tenure? At what quarter does employee productivity peak, plateau, or experience a slump?
24. **Output vs. Deliverable Quality:** Is there an organizational disconnect between goal completion volume (`kpi_achievement`) and deliverable quality (`quality_of_work`) across technical versus non-technical teams?
25. **Skill Growth as a Promotion Catalyst:** Does a high `skill_acquisition_score` predict accelerated vertical promotion and salary growth in `vw_dim_employee_scd2`?
26. **Departmental Performance Volatility:** Which departments demonstrate high quarter-over-quarter swings in `quarterly_performance_index`, and does this volatility correlate with manager changes or reorganizations?
27. **Talent Grid Positioning:** What percentage of our workforce falls into the "High Potential / High Performance" tier of our 9-Box talent grid versus the "Low Performance / Low Potential" risk tier?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** 9-Box Grid (`KPI_Achievement` vs. `Potential_Score`), Multi-line Trend (Quarterly performance indices over tenure quarters), Departmental Heatmap.
* **Core DAX:**
  ```dax
  Avg Performance Index =
  AVERAGE(vw_fact_performance[quarterly_performance_index])

  High Performer Ratio =
  DIVIDE(
      CALCULATE(COUNTROWS(vw_fact_performance), vw_fact_performance[performance_band] = "High_Performer"),
      COUNTROWS(vw_fact_performance),
      0
  )
  ```

---

### Domain 6: Continuous Pulse Sentiment, Culture Health & Early Disengagement Warning
* **Underlying Views:** `vw_fact_pulse`, `vw_dim_employee`, `vw_dim_date`
* **Grain:** 1 row per employee per calendar month (`employee_key`, `year_month`)
* **Primary Stakeholders:** Chief People Officer, Employee Experience (EX) Leaders, HRBPs

#### Trend & Early Warning Questions
28. **Enterprise Culture Trajectory:** What is the enterprise-wide average pulse score trend over the past 24 months, and which departments show persistent negative culture trends (`culture_band = 'Low'`)?
29. **Disengagement Lead-Time:** On average, how many months prior to voluntary resignation does an employee's sentiment score drop into the disengaged zone (`monthly_pulse_score < 50`)?
30. **Rolling Sentiment Slippage:** How many active employees exhibit a declining `rolling_3m_pulse_avg` over consecutive months?
31. **Post-Onboarding Morale Slump:** In which month of employment does the initial new-hire engagement score decline most steeply across departments?
32. **Pulse Health by Manager Category:** What proportion of team members under "Toxic Managers" are flagged with `is_disengaged_flag = 1` compared to organizational benchmarks?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Area Chart (`Rolling 3M Pulse Score` over time), Matrix visual (Monthly sentiment status by department with conditional heatmap formatting), KPI Card (Disengaged employee count).
* **Core DAX:**
  ```dax
  Rolling 3M Pulse Score =
  CALCULATE(
      AVERAGE(vw_fact_pulse[monthly_pulse_score]),
      DATESINPERIOD(vw_dim_date[full_date], MAX(vw_dim_date[full_date]), -3, MONTH)
  )

  Active Disengaged Headcount =
  CALCULATE(
      DISTINCTCOUNT(vw_fact_pulse[employee_key]),
      vw_fact_pulse[is_disengaged_flag] = 1,
      vw_fact_lifecycle[is_active] = 1
  )
  ```

---

### Domain 7: Employee Retention Dynamics, Tenure Inflection & Separation Root Causes
* **Underlying Views:** `vw_fact_lifecycle`, `vw_dim_employee`, `vw_dim_date`
* **Grain:** 1 row per employee lifecycle history (`25,000` rows)
* **Primary Stakeholders:** CHRO, Business Unit Directors, HR Business Partners

#### Diagnostic & Root Cause Questions
33. **Voluntary vs. Involuntary Exit Breakdown:** What proportion of total enterprise separations is voluntary (`Voluntary_Better_Offer`, `Voluntary_Low_Engagement`, `Voluntary_Personal`) versus involuntary (`Involuntary_Performance`, `Involuntary_Restructure`)?
34. **Tenure Inflection Points:** In which tenure brackets (`0-6_Months`, `6-12_Months`, `1-2_Years`, `2-4_Years`, `4+_Years`) are voluntary resignations concentrated, and what reasons dominate each bracket?
35. **Regrettable Attrition Volume:** How many departed employees were top performers (`avg_kpi_career >= 0.85`) who left voluntarily for a "Better Offer"?
36. **Promotion Stagnation Penalty:** What is the attrition rate of employees with 24+ months of tenure who received 0 promotions versus those who received at least 1 promotion?
37. **Salary Progression Disparity:** Did departed employees experience significantly lower cumulative `salary_growth_pct` during their tenure compared to active peers in the same job role?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Separation Tree (Decomposition Tree: Exit Reasons -> Tenure Bands -> Departments), Retention Cohort Curve, Donut Chart (Voluntary vs Involuntary).
* **Core DAX:**
  ```dax
  Enterprise Turnover Rate =
  DIVIDE(
      CALCULATE(COUNTROWS(vw_fact_lifecycle), vw_fact_lifecycle[is_active] = 0),
      COUNTROWS(vw_fact_lifecycle),
      0
  )

  Regrettable Voluntary Exits =
  CALCULATE(
      COUNTROWS(vw_fact_lifecycle),
      vw_fact_lifecycle[is_active] = 0,
      vw_fact_lifecycle[exit_reason] = "Voluntary_Better_Offer",
      vw_fact_lifecycle[avg_kpi_career] >= 0.85
  )
  ```

---

### Domain 8: Total Rewards, Wage Equity & External Market Benchmarking (BLS & FRED)
* **Underlying Views:** `vw_fact_wage_equity_benchmark`, `vw_dim_role_benchmark`, `vw_fact_exit_macro_comparison`
* **Grain:** 1 row per employee wage equity position (`25,000`) / 1 row per calendar month macro comparison (`84`)
* **Primary Stakeholders:** VP of Total Rewards, Compensation Committees, CFO

#### Strategic Market Alignment Questions
38. **Market Percentile Positioning:** What percentage of our active workforce is compensated below the BLS OEWS 25th market percentile (`market_p25_at_hire`), placing them at elevated flight risk?
39. **Internal Wage Compression & Dollar Variance:** What is the cumulative dollar variance (`dollar_variance_to_median_current`) required to bring all below-market employees up to the market 50th percentile ($P_{50}$)?
40. **Inflation Erosion on Real Compensation:** When discounting final salaries against cumulative CPI inflation since 2018 (`real_final_salary_2018_dollars`), what percentage of our workforce experienced negative real wage growth despite nominal merit raises?
41. **Internal Turnover vs. Macroeconomic Quits (BLS JOLTS):** Does our monthly voluntary exit rate move in lockstep with national BLS JOLTS quit rates and job openings, or are departures driven by internal company friction?
42. **Compensation Deficit as an Exit Driver:** Are voluntary departures citing `Voluntary_Better_Offer` disproportionately clustered among personnel whose compensation fell below the BLS market median?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Box-and-Whisker / Range Plots (Internal salary distribution vs. BLS OEWS $P_{25}, P_{50}, P_{75}$ by Role), Dual-Axis Line Chart (Internal Voluntary Quit % vs. BLS National/Tech Quit Rate over time).
* **Core DAX:**
  ```dax
  Compa-Ratio vs Market Median =
  DIVIDE(
      AVERAGE(vw_fact_wage_equity_benchmark[base_salary]),
      AVERAGE(vw_fact_wage_equity_benchmark[market_median_at_hire]),
      1
  )

  Total Market Equity Deficit ($) =
  SUMX(
      FILTER(vw_fact_wage_equity_benchmark, vw_fact_wage_equity_benchmark[dollar_variance_to_median_current] < 0),
      ABS(vw_fact_wage_equity_benchmark[dollar_variance_to_median_current])
  )
  ```

---

### Domain 9: Predictive Flight Risk, Survival Modeling (v2) & Proactive Retention
* **Underlying Views:** `vw_ml_predictions_attrition`, `vw_ml_feature_employee_attrition`, `vw_ml_model_metadata`, `vw_ml_feature_importance`, `vw_fact_lifecycle`
* **Grain:** 1 row per employee survival inference (`25,000` rows, scored from Month 3)
* **Primary Stakeholders:** HR Business Partners, Retention Taskforce, Department Directors

#### Predictive & Prescriptive Action Questions
43. **Critical Flight Risk Headcount & Multi-Horizon Exposure:** How many active employees fall into the `Critical` (`prob_leave_12m >= 45%`) or `High` (`35% <= prob_leave_12m < 45%`) survival risk tiers, what are their 6/12/24/36-month departure probabilities (`prob_leave_6m/12m/24m/36m`) and `expected_exit_month`, and what is the total annualized payroll exposed?
44. **Key Month-3 Survival Drivers:** Across the 21 leakage-free month-3 model features (`pulse_first3m_avg`, `pulse_first3m_min`, `pulse_first3m_trend`, `pulse_first3m_span`, `kpi_first_quarter`, `quality_first_quarter`, `salary_to_dept_ratio`, `manager_effect`, `is_bad_manager`, `sourcing_channel`, etc.) tracked in `vw_ml_feature_importance`, which attributes exert the highest permutation AUC drop?
45. **High-Value Flight Risk Roster:** Which active employees in the `Critical` or `High` 12-month survival tier possess strong early performance (`kpi_first_quarter >= 0.80`) and high growth potential (`potential_score >= 80`), representing immediate retention intervention priorities?
46. **Departmental & Fairness Audit Concentration:** Which business units carry the highest concentration of `Critical`/`High` flight-risk personnel, and does the model maintain parity across `gender`, `ethnicity`, and `age_band` (audit-only attributes excluded from training)?
47. **Model Calibration & Retention Timing:** Using `expected_exit_month` and `vw_ml_model_metadata` (`metric_roc_auc`, `metric_auc_24m`, `metric_c_index`, `metric_brier_12m`, `metric_temporal_auc_12m`), when are high-risk cohorts predicted to exit, allowing HRBPs to intervene prior to their median exit month?

#### Recommended Visualizations & DAX KPIs
* **Visuals:** Risk Tier Donut Chart (`Critical`, `High`, `Moderate`, `Low`), Interactive HRBP Intervention Roster (`prob_leave_6m/12m/24m/36m` & `expected_exit_month`), Permutation Feature Importance Bar Chart (`vw_ml_feature_importance`), Model Governance Card (`vw_ml_model_metadata`).
* **Core DAX:**
  ```dax
  Critical Flight Risk Headcount =
  CALCULATE(
      COUNTROWS(vw_ml_predictions_attrition),
      vw_ml_predictions_attrition[predicted_risk_tier] = "Critical",
      vw_ml_predictions_attrition[actual_status] = "Active"
  )

  Exposed Payroll at Risk =
  CALCULATE(
      SUM(vw_dim_employee[base_salary]),
      TREATAS(
          VALUES(vw_ml_predictions_attrition[employee_key]),
          vw_dim_employee[employee_key]
      ),
      vw_ml_predictions_attrition[predicted_risk_tier] IN {"Critical", "High"},
      vw_ml_predictions_attrition[actual_status] = "Active"
  )
  ```

---

## 3. Cross-Dimensional Data Intersection Matrix

| Dimension / Aspect | Talent Acquisition (`fact_recruitment`) | Employee Performance (`fact_performance`) | Continuous Sentiment (`fact_pulse`) | Lifecycle & ML Survival (`fact_lifecycle` / `vw_ml_*`) | Total Rewards & Market (`wage_equity`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Demographic** (Gender, Ethnicity, Age, Edu) | Pre-employment bias audit (`bias_flag`, `lqi_bias_deflation`) | Performance appraisal equity across cohorts | Demographic sentiment variance and culture bands | Attrition disparities & ML fairness audits (excluded from training) | Internal pay equity vs. BLS market percentiles |
| **Organizational** (Department, Role, Seniority) | Cost per hire and vacancy latency by role/channel | KPI achievement and deliverable quality by department | Departmental morale and disengagement index | Turnover rates and survival hazard concentration by dept | Role positioning vs. 18 federal SOC codes |
| **Leadership** (Manager ID, Category, Effect) | N/A (Candidate stage) | Managerial appraisal severity / leniency | Sentiment degradation under toxic managers | Team turnover penalty (+18.59 pp) & month-3 risk | Promotion velocity across manager categories |
| **Temporal** (Calendar, Fiscal, Tenure) | Sourcing funnel conversion velocity (`days_to_fill`) | Quarter-over-quarter skill acquisition trajectory | Longitudinal rolling 3-month pulse trajectories | 6/12/24/36-month hazard curves & `expected_exit_month` | Real wage purchasing power vs. CPI-U (2018–2024) |
| **Economic & Financial** (Salary, Costs, Market) | Direct sourcing spend vs. cost of vacancy | Goal achievement vs. compensation tier | Pay satisfaction reflected in pulse scores | `salary_to_dept_ratio` & below-market exit risk | Dollar variance to BLS OEWS $P_{50}$ |

---

## 4. Implemented 11-Page Power BI Dashboard Architecture (`Final model.pbix`)

The live-connected Power BI report ([`Final model.pbix`](../Final%20model.pbix)) connects via `pbiServiceLive` to the published `HR_Analytics_Semantic_Model` dataset (`Measures (2)` + conformed views + `Diversity_Metric`, plus report-level measures `[Turnover Rate F]`, `[Compa Ratio F]`, `[Equity Deficit F]`, `[Employees With 2Q Skill Decline]`, `[% Employees With 2Q Skill Decline]`) and organizes the analytical narrative into **11 pages** (10 visible pages + 1 hidden drill-through page):

```text
├── Page 1: Intro (Story Navigation Landing Page)
│   └── 6 guided story entry cards linking Workforce, Sourcing ROI, DEI, Retention, Performance/Skills, and Flight Risk (820K+ records, 2018-2026)
│
├── Page 2: Data (Data & Method Lineage)
│   └── Medallion architecture summary (Bronze, Silver, Gold, Power BI model) and analytical assumptions
│
├── Page 3: Workforce ("Who works here, and how do careers progress?")
│   ├── KPI Cards: Total Headcount, Active Headcount
│   ├── Visuals: Avg Span of Control by quarter_label (line), Active Headcount by department (bar), Headcount by department & education_level (column), Diversity by gender/department (100% stacked bar)
│   └── Slicers: Year, Department, Gender, Ethnicity, Age Band, Select Metric
│
├── Page 4: Sourcing ROI ("What does it cost to hire, and which channels work?")
│   ├── KPI Cards: Applications, Hires, Avg Days to Fill, Avg Total Cost per Hire
│   ├── Visuals: Candidate Drop-off Funnel (Applied -> Assessment -> Offer -> Hired), Vacancy vs. Sourcing Cost per Hire by channel, Channel Speed/Cost Scatter (Hires vs. Avg Days to Fill vs. Avg Total Cost per Hire), Channel Retention Pivot (Hires, High Potential Hires, 12M Retention of Hires, Vacancy Cost)
│   └── Slicers: Year, Department, Gender, Ethnicity, Age Band
│
├── Page 5: DEI ("Do our managers and assessments treat people fairly?")
│   ├── KPI Cards: Turnover Rate, Toxic Excess Turnover Pts, Assessment Bias Incident Rate, Avg Pulse Score
│   ├── Visuals: Toxic vs. Exemplary Manager Turnover Bar (with Excess Leavers), Manager Effect vs. Turnover Rate Scatter (drill-through to Page 6), Rolling 3M Pulse & Avg Pulse Trend by quarter_label, Observed LQI vs. True LQI Bias Scatter & Demographic Bias Table (Biased Evaluations, Wrongly Disqualified Candidates)
│   └── Slicers & Navigation: Diversity_Metric, Bookmark Navigator, Year, Department, Gender, Ethnicity, Age Band
│
├── Page 6: Managers needing review [Hidden Drill-Through Page]
│   ├── KPI Cards: Managers Needing Review, Active Employees under Toxic/Biased Managers
│   └── Visual: Drill-through table of manager_id, Avg Manager Effect, and Turnover Rate
│
├── Page 7: Retention ("Why do people leave, and is it pay?")
│   ├── KPI Cards: Enterprise Turnover Rate, Voluntary Share of Exits, Compa-Ratio vs Market Median, Total Market Equity Deficit ($)
│   ├── Visuals: Voluntary / Regrettable / Involuntary Exits Donut, Leavers by tenure_band & exit_reason (column), Below-Median Pay Comparison Bar (Better-Offer Leavers Below Median %, All Employees Below Median %, Exit Rate Below vs. At/Above Median), Internal Voluntary Quit % vs. BLS National Quits %, BLS Tech Quits % & BLS Job Openings % by year_month (line)
│   └── Slicers: Year, Department, Gender, Ethnicity, Age Band
│
├── Page 8: Details ("Retention details: Pay gaps, stagnation & salary growth")
│   ├── KPI Cards: Regrettable Voluntary Exits, Active Below P25 %, % Negative Real Wage Growth, Salary Growth Gap (Leavers - Active)
│   ├── Visuals: Role Pay Equity Table (vw_dim_role_benchmark.internal_role: Active Employees Below P25, Active Below P25 %, % Negative Real Wage Growth, Total Market Equity Deficit), Promotion Stagnation Comparison (Attrition - 24M+ No Promotion vs. Promoted), Salary Growth % Active vs. Leavers by department
│   └── Slicers: Year, Department, Gender, Ethnicity, Age Band
│
├── Page 9: Performance ("Who performs, and what drives promotion?")
│   ├── KPI Cards: High Performer Ratio, % High Potential / High Performance, % Low Performance / Low Potential
│   ├── Visuals: 9-Box Talent Grid Matrix (vw_fact_lifecycle[Potential Band] x [KPI Band] by Active Headcount), Performance Peak Trajectory (Avg KPI Achievement by tenure_quarters)
│   └── Slicers: Year, Department, Gender, Ethnicity, Age Band
│
├── Page 10: Skills ("Output, quality and skills")
│   ├── KPI Cards: Avg Performance Index, Avg KPI Achievement
│   ├── Visuals: Output vs. Quality by department (Avg Quality of Work, Avg KPI Achievement, KPI vs Quality Gap), Skills as Promotion Catalyst by department (Avg Skill Score Promoted vs. Not Promoted & Skill Score Gap)
│   └── Slicers: Year, Department, Gender, Ethnicity, Age Band
│
└── Page 11: Flight risk ("Who is most likely to leave next?")
    ├── KPI Cards: Avg Attrition Prob, ML High & Critical Risk %, Avg Expected Exit Month (At Risk)
    ├── Visuals: Active Employees at Risk Donut (vw_ml_predictions_attrition[predicted_risk_tier] by ML Scored Active Employees), Departmental Risk Column Chart (Avg Attrition Prob by department)
    └── Slicers: Department, Gender, Ethnicity, Age Band
```

---

## 5. Governance & Security Standards

1. **Decoupled Live Connection:** [`Final model.pbix`](../Final%20model.pbix) connects live (`pbiServiceLive`) to the published Power BI Service dataset built from [`HR_Analytics_Semantic_Model.pbix`](../HR_Analytics_Semantic_Model.pbix), importing from SQL Server Gold/ML/External views (`vw_*`).
2. **Conformed Star Relationships:** Single-direction (`1:Many`) relationships connect `vw_dim_employee` and `vw_dim_date` to Fact tables, with `vw_dim_manager` denormalized into `vw_dim_employee`.
3. **Centralized DAX Governance:** Core governed measures reside in the semantic model's `Measures` calculation table organized by business domain display folders, supplemented by report-level comparison measures in `Final model.pbix`.
4. **Row-Level Security (RLS) & Privacy:** Restrict `Confidential - PII` fields (`candidate_id`, `employee_id`, compensation columns) by department and HR role per [`data_dictionary.md`](data_dictionary.md).
