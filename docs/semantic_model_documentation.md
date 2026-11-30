# Enterprise HR Analytics Platform — Semantic Model & Data Engineering Documentation

| Metadata | Details |
| :--- | :--- |
| **Model Artifact** | `HR_Analytics_Semantic_Model.pbix` |
| **Schema Topology** | Galaxy Schema (Fact Constellation) |
| **Upstream Source** | SQL Server Gold Views (`vw_*`) |
| **Deployment Pattern** | Decoupled Shared Dataset (Power BI Service) |
| **Program / Track** | DEPI Round 5 — Data Analytics |
| **Document Scope** | Data Modeling, Power Query & DAX Layer |

---

## 1. Semantic Model Architecture & Collaboration Topology

This document specifies the data engineering transformations, dimensional modeling design, field governance standards, and DAX calculation structure implemented inside `HR_Analytics_Semantic_Model.pbix`. The semantic layer sits directly on top of curated SQL Server Gold-layer views and acts as the single governed analytical engine for the entire reporting suite.

* **Galaxy Schema (Fact Constellation) Design:** Because enterprise HR analytics spans six distinct operational processes (workforce lifecycle, recruitment funnel, quarterly performance, monthly engagement pulse, market wage equity, and macro attrition benchmarks), the model is architected as a **Galaxy Schema**. Each Fact table operates as an independent analytical star sharing **Conformed Dimensions** (`vw_dim_date` and `vw_dim_employee`), enabling seamless cross-process filtering without bidirectional relationship ambiguity.
* **Decoupled Shared Dataset Architecture:** The semantic model is decoupled from report visualization files and published centrally to the Power BI Service Workspace. All five team members connect live from Power BI Desktop to this published dataset to build their respective report pages in parallel—eliminating manual PBIX merging, duplicate DAX definitions, and schema drift.

---

## 2. Power Query Transformations & Data Modeling Decisions

Before defining relationships or DAX calculations, targeted data shaping and schema normalization decisions were applied in Power Query and the Model View to optimize VertiPaq compression and query performance:

| Model Layer / Entity | Power Query & Modeling Action | Architectural & Performance Rationale |
| :--- | :--- | :--- |
| **`vw_dim_manager` $\rightarrow$ `vw_dim_employee`** | Executed a **Left Outer Join** in Power Query on `manager_id`, expanding `manager_effect`, `is_bad_manager`, `is_biased_manager`, and `manager_category` into `vw_dim_employee`, then disabled load on `vw_dim_manager`. | Eliminates Snowflake relationship chaining by denormalizing leadership attributes directly into the core employee dimension. Keeps every star in the Galaxy flat (1-hop joins) and reduces relationship traversal overhead. |
| **`vw_dim_department`** | Hidden from Report View without performing a redundant join (department names are already materialized inside core Gold views). | Prevents duplicate department columns across multiple tables and enforces a **Single Source of Truth** so all department slicers filter from one canonical attribute. |
| **`vw_dim_employee` (`base_salary`)** | Changed column data type in Power Query to **Fixed Decimal Number (Currency)** with standardized `$#,##0` formatting. | Guarantees exact monetary precision across compensation measures and prevents floating-point rounding discrepancies. |
| **Surrogate Keys & Business IDs** | Hid all technical primary/foreign keys (`employee_key`, `date_key`, `fact_*_id`) from Report View and set business identifiers (`employee_id`, `manager_id`) to **Don't Summarize**. | Protects report authors from dragging technical join keys onto visuals or accidentally aggregating non-additive identifier numbers. |
| **Dynamic Field Parameters** | Configured the `Diversity_Metric` field parameter table (`Fields` + `Sort Order`) to group Gender, Ethnicity, and Age Band. | Allows dynamic demographic axis switching at the semantic layer without duplicating underlying DAX measures. |

---

## 3. Galaxy Schema Table & Relationship Inventory

The semantic model organizes eleven tables across Conformed Dimensions, Slowly Changing Dimensions (SCD Type 2), six Fact tables, and dedicated calculation/parameter structures:

| Table Name | Model Role | Grain & Analytical Coverage |
| :--- | :--- | :--- |
| **`vw_dim_date`** | Conformed Dimension | Calendar date grain; drives Fiscal Year, Quarter, and Year-Month time intelligence across all Fact tables via single-direction `1:*` relationships. |
| **`vw_dim_employee`** | Conformed Dimension | Employee grain (one row per employee); enriched with denormalized manager attributes, demographics, hire dates, and base salary. |
| **`vw_dim_employee_scd2`** | SCD Type 2 Dimension | Historical career-epoch grain tracking role transitions, department transfers, promotions, and salary progression over time. |
| **`vw_fact_lifecycle`** | Fact Table | Employee tenure, active/leaver status, voluntary vs. involuntary exit classifications, promotion counts, and lateral mobility events. |
| **`vw_fact_recruitment`** | Fact Table | Candidate and requisition funnel grain (`Applied` $\rightarrow$ `Assessment` $\rightarrow$ `Offer` $\rightarrow$ `Hired`), time-to-fill latency, sourcing channels, and hiring costs. |
| **`vw_fact_pulse`** | Fact Table | Monthly employee engagement pulse scores, disengagement flags, and rolling sentiment trajectories segmented by manager category. |
| **`vw_fact_performance`** | Fact Table | Quarterly KPI achievement, quality-of-work ratings, potential scores, skill acquisition metrics, and 9-Box Talent Grid classifications. |
| **`vw_fact_wage_equity_benchmark`** | Fact Table | Internal compensation positioning (Compa-Ratio) benchmarked against external market salary percentiles (`P10`, `P25`, `Median`, `P75`, `P90`). |
| **`vw_fact_exit_macro_comparison`** | Fact Table | Internal voluntary separation rates benchmarked against external U.S. BLS JOLTS national and technology sector quit rates. |
| **`Measures`** | Calculation Table | Dedicated measure-only table housing all DAX logic structured into five domain-specific Display Folders. |
| **`Diversity_Metric`** | Parameter Table | Power BI Field Parameter supporting dynamic demographic slicing across workforce and DEI analytics. |

---

## 4. DAX Layer Governance & Domain Display Folders

To maintain clean calculation governance and prevent clutter across more than 60 DAX measures, a comprehensive audit and structural reorganization of the calculation layer was completed:

* **Home Table Audit & Reallocation:** Audited physical Fact and Dimension tables for misplaced calculations and reassigned orphaned measures—specifically `[Active Headcount]`, which had been created inside `vw_fact_exit_macro_comparison`—to the centralized `Measures` table. Because DAX references measures unambiguously by name (`[Active Headcount]`), all downstream formulas remained unaffected.
* **Domain-Aligned Display Folder Structure:** Organized all DAX measures into five numbered Display Folders inside the `Measures` table corresponding directly to the five analytical business domains, enabling rapid self-service discovery for all report developers:

| Display Folder Name | Analytical Domain | Governed DAX Measures |
| :--- | :--- | :--- |
| **`01_Workforce & Mobility`** | Workforce Demographics & Career Velocity | `Total Headcount`, `Active Headcount`, `Headcount % of Total`, `Headcount (Period End)`, `Avg Base Salary (Employee)`, `Avg Starting Salary (SCD2)`, `Avg Current Salary (SCD2)`, `Avg Salary CAGR`, `Avg Months to First Promotion`, `Promotion Events`, `Career Epochs per Employee`, `Avg Span of Control`, `Active Managers`, `Avg Department Moves per Employee`, `% Employees with Lateral Move` |
| **`02_Recruiting & Sourcing`** | Talent Acquisition & Channel ROI | `Applications`, `Hires`, `Avg Total Cost per Hire`, `Avg Days to Fill`, `Funnel 1 - Applied`, `Funnel 2 - Reached Assessment`, `Funnel 3 - Reached Offer`, `Funnel 4 - Hired`, `Sourcing Cost per Hire`, `Vacancy Cost per Hire`, `High Potential % of Hires`, `12M Retention of Hires`, `Agency -> Referral Savings (30% shift)` |
| **`03_DEI & Culture Health`** | Algorithmic Fairness, Leadership & Pulse | `Turnover Rate`, `Toxic Excess Turnover Pts`, `Assessment Bias Incident Rate`, `Avg Pulse Score`, `Rolling 3M Pulse Score`, `Turnover - Toxic Managers`, `Turnover - Exemplary Managers`, `Excess Leavers from Toxic Mgmt`, `Avg Manager Effect`, `Managers Needing Review`, `Active Employees under Toxic/Biased Managers`, `Avg LQI`, `Avg True LQI`, `Avg LQI Deflation Points`, `Biased Evaluations`, `Wrongly Disqualified Candidates` |
| **`04_Retention & Benchmarks`** | Attrition Dynamics & Market Wage Equity | `Enterprise Turnover Rate`, `Voluntary Share of Exits`, `Compa-Ratio vs Market Median`, `Total Market Equity Deficit ($)`, `Leavers`, `Voluntary Exits`, `Involuntary Exits`, `Regrettable Voluntary Exits`, `Better-Offer Leavers Below Median %`, `All Employees Below Median %`, `Exit Rate Below Median`, `Exit Rate At/Above Median`, `Internal Voluntary Quit %`, `BLS National Quits %`, `BLS Tech Quits %`, `% Negative Real Wage Growth`, `Active Below P25 %` |
| **`05_Performance & Skills`** | Productivity, Quality & 9-Box Talent | `Avg Performance Index`, `Avg KPI Achievement`, `High Performer Ratio`, `% High Potential / High Performance`, `% Low Performance / Low Potential`, `Avg Quality of Work`, `KPI vs Quality Gap`, `Avg Skill Score - Promoted`, `Avg Skill Score - Not Promoted`, `Skill Score Gap (Promoted - Not)` |

---

### Repository & Version Control Reference (GitHub)
* **Semantic Model File:** `HR_Analytics_Semantic_Model.pbix`
* **Branch:** `main`
* **Commit Summary:** `feat(semantic-model): structure Galaxy schema, govern fields, and organize DAX into 5 domain folders`
