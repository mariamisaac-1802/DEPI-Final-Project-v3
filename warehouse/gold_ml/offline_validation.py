"""
Offline validation of the survival attrition model - NO database needed.

Reads the project's raw Excel source (same 5 sheets the warehouse is built from), converts it to the
same column names as the Gold views, then runs EXACTLY the same code as the warehouse pipeline.

Usage (from the project root, or in Google Colab):
    python warehouse/gold_ml/offline_validation.py no_exit_strategy_analytics.xlsx
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import survival_model as sm  # noqa: E402

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 30)


def load_gold_style_frames(xlsx_path: str):
    x = pd.ExcelFile(xlsx_path)
    emp = x.parse("Employee_Master")
    life = x.parse("Lifecycle_Retention")
    pulse = x.parse("Monthly_Pulse_Timeseries")
    perf = x.parse("Performance_Timeseries")
    rec = x.parse("Recruitment")

    key = lambda s: s.str.slice(4).astype(int)   # SUBSTRING(Employee_ID, 5, 10) as in the Gold views

    df_emp = pd.DataFrame({
        "employee_key": key(emp["Employee_ID"]), "employee_id": emp["Employee_ID"],
        "hire_date": emp["Hire_Date"], "department": emp["Department"], "role": emp["Role"],
        "gender": emp["Gender"], "ethnicity": emp["Ethnicity"], "age_band": emp["Age_Band"],
        "education_level": emp["Education_Level"], "base_salary": emp["Base_Salary"],
        "skill_score": emp["Skill_Score"], "culture_score": emp["Culture_Score"],
        "potential_score": emp["Potential_Score"], "lqi": emp["LQI"],
        "is_bad_manager": emp["Is_Bad_Manager"], "is_biased_manager": emp["Is_Biased_Manager"],
        "manager_effect": emp["Manager_Effect"],
    })
    df_life = pd.DataFrame({
        "employee_key": key(life["Employee_ID"]),
        "is_active": life["Employment_Status"].eq("Active"),
        "total_tenure_months": life["Total_Tenure_Months"], "exit_reason": life["Exit_Reason"],
    })
    df_pulse = pd.DataFrame({
        "employee_key": key(pulse["Employee_ID"]), "month_number": pulse["Month_Number"],
        "monthly_pulse_score": pulse["Monthly_Pulse_Score"],
    })
    df_perf = pd.DataFrame({
        "employee_key": key(perf["Employee_ID"]), "quarter_number": perf["Quarter_Number"],
        "kpi_achievement": perf["KPI_Achievement"], "quality_of_work": perf["Quality_of_Work"],
    })
    hired = rec[(rec["Pipeline_Status"] == "Hired") & rec["Employee_ID"].notna()]
    df_rec = pd.DataFrame({
        "employee_key": key(hired["Employee_ID"]), "sourcing_channel": hired["Sourcing_Channel"],
        "days_to_fill": hired["Days_to_Fill"],
    })
    return df_emp, df_life, df_pulse, df_perf, df_rec


def main(xlsx_path: str):
    print("Loading and converting source data ...")
    frame = sm.build_feature_frame(*load_gold_style_frames(xlsx_path))
    el = frame["eligible_for_scoring"].sum()
    print(f"Employees: {len(frame):,} | eligible (still here at month 3): {el:,} | "
          f"left overall: {frame['target_attrition'].mean():.1%}")

    print("\nTraining + validating (logistic vs gradient boosting) ...")
    model, split, rep = sm.select_and_fit(frame)
    m = rep["metrics"]
    print("\n" + "=" * 70)
    print(f"CHAMPION MODEL: {rep['best_kind']}")
    for k, v in rep["compare"].items():
        print(f"  {k:9s} AUC@12m={v['auc_12m']:.3f}  AUC@24m={v['auc_24m']:.3f}  C-index={v['c_index']:.3f}")
    print(f"\nHold-out (employees never seen in training, n={m['n_test']:,})")
    print(f"  AUC@12m = {m['auc_12m']:.3f}   AUC@24m = {m['auc_24m']:.3f}   C-index = {m['c_index']:.3f}")
    print(f"  Brier@12m = {m['brier_12m']:.3f}  (reference: always predicting the base rate = "
          f"{m['base_rate_12m'] * (1 - m['base_rate_12m']):.3f})")
    print(f"  Temporal check (train on early hires, test on later hires) AUC@12m = {rep['temporal_auc_12m']:.3f}")
    print(f"  Flagging High+Critical ({m['flag_rate']:.1%} of staff): precision={m['precision']:.1%} "
          f"recall={m['recall']:.1%}  (base rate {m['base_rate_12m']:.1%})")
    print("\nCalibration for the next 12 months (after the month-3 check) (predicted vs what really happened):")
    print(m["calibration_12m"])
    print("\nWhat drives the model (permutation importance on AUC@12m):")
    print(rep["importance"].head(8).to_string(index=False))

    scored = sm.score_employees(model, frame, split)
    print("\nRisk tier distribution (all employees):")
    print(scored["predicted_risk_tier"].value_counts().reindex(["Critical", "High", "Moderate", "Low"]))
    print("\nProbabilities summary:")
    print(scored[["prob_leave_6m", "prob_leave_12m", "prob_leave_24m", "prob_leave_36m",
                  "expected_exit_month"]].describe().round(3).loc[["mean", "min", "50%", "max"]])
    print("expected_exit_month missing (exit not expected within 60 months):",
          f"{scored['expected_exit_month'].isna().mean():.1%}")

    test = rep["test_frame"].reset_index(drop=True)
    p12 = sm.score_employees(model, test, split)["prob_leave_12m"].to_numpy()
    print("\nFairness audit on the hold-out (predicted vs actual 12-month exit rate):")
    print(sm.fairness_audit(test, p12).to_string(index=False))

    out = Path("offline_predictions.csv")
    scored.to_csv(out, index=False)
    print(f"\nSaved {out} ({len(scored):,} rows)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "no_exit_strategy_analytics.xlsx")
