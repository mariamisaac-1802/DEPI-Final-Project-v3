# """
# Gold ML Layer - Time-to-Exit (Survival) Attrition Model.

# Business question
# -----------------
# "This employee has been with us for 3 months. What is the probability that they
# leave within the NEXT 6 / 12 / 24 / 36 months (counted from that 3-month check),
# and in which month of their tenure is an exit most likely?"

# Method
# ------
# Discrete-time survival analysis. Time after the scoring point (month 3) is cut into
# 3-month periods. A classifier learns the *hazard* (chance of leaving in a period given
# the employee is still here). Chaining the hazards gives each employee a survival curve:

#     S(k)            = product over periods 1..k of (1 - hazard)
#     P(leave by t)   = 1 - S(t)

# Why this design (and not "left / did not leave")
# ------------------------------------------------
# * Active employees are CENSORED (they have not left *yet*); they are never treated as
#   "stayers". Only the periods we actually observed contribute to training.
# * Only information available at month 3 is used (no tenure, final salary, promotions,
#   career KPI or whole-stay pulse - those are only known after the outcome).
# * Gender, ethnicity and age band are NEVER model inputs. They are kept for fairness audits.

# This module has no database dependency: it works on pandas DataFrames, so the same code
# runs inside the warehouse pipeline (train_and_predict.py) and in offline validation.
# """
# from __future__ import annotations

# from dataclasses import dataclass, field
# from typing import Dict, List, Optional, Tuple

# import numpy as np
# import pandas as pd
# from sklearn.compose import ColumnTransformer
# from sklearn.ensemble import HistGradientBoostingClassifier
# from sklearn.impute import SimpleImputer
# from sklearn.linear_model import LogisticRegression
# from sklearn.metrics import roc_auc_score
# from sklearn.model_selection import train_test_split
# from sklearn.pipeline import Pipeline
# from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

# # ----------------------------------------------------------------------------------------
# # Configuration
# # ----------------------------------------------------------------------------------------
# SCORING_MONTH = 3                 # the model "sees" the employee after 3 months
# STEP = 3                          # one period = 3 months
# HORIZONS = (6, 12, 24, 36)        # "within the next N months" AFTER the month-3 check
# VALIDATION_HORIZONS = (12, 24)    # horizons used for model validation
# MAX_PERIODS = 27                  # longest follow-up in the data: 84 months -> 27 periods
# MEDIAN_SEARCH_MONTHS = 60         # "expected exit month" (tenure month) is searched up to this month
# PERIOD_CAP = 24                   # periods >= 24 share one baseline-hazard bucket (sparse data)

# # Risk tiers on the 12-month probability (documented, absolute, calibrated probabilities)
# TIER_CRITICAL = 0.45
# TIER_HIGH = 0.35
# TIER_MODERATE = 0.25

# NUM_FEATURES: List[str] = [
#     "log_base_salary", "skill_score", "culture_score", "potential_score", "lqi",
#     "manager_effect", "is_bad_manager", "is_biased_manager", "days_to_fill",
#     "pulse_first3m_avg", "pulse_first3m_min", "pulse_first3m_trend",
#     "kpi_first_quarter", "quality_first_quarter",
# ]
# CAT_FEATURES: List[str] = ["department", "role", "education_level", "sourcing_channel"]
# AUDIT_ONLY: List[str] = ["gender", "ethnicity", "age_band"]   # never used by the model

# assert not set(AUDIT_ONLY) & set(NUM_FEATURES + CAT_FEATURES), "protected attributes leaked into features"

# LEAKAGE_BLACKLIST = {
#     "tenure_months", "total_tenure_months", "observed_months", "final_salary", "salary_growth_pct",
#     "comp_vs_market", "avg_kpi_career", "promotion_count", "has_been_promoted", "latest_pulse_score",
#     "avg_pulse_score", "pulse_volatility", "exit_reason", "termination_date", "target_attrition",
#     "attrition_risk_score", "risk_tier", "hire_year",
# }
# assert not LEAKAGE_BLACKLIST & set(NUM_FEATURES + CAT_FEATURES), "leakage column in feature list"


# # ----------------------------------------------------------------------------------------
# # 1. Feature engineering (inputs are Gold-layer DataFrames)
# # ----------------------------------------------------------------------------------------
# def _early_pulse(df_pulse: pd.DataFrame) -> pd.DataFrame:
#     """Average, minimum and trend (slope per month) of the pulse score in months 1-3."""
#     p = df_pulse[df_pulse["month_number"] <= SCORING_MONTH].copy()
#     p["m"] = p["month_number"].astype(float)
#     p["s"] = p["monthly_pulse_score"].astype(float)
#     p["ms"] = p["m"] * p["s"]
#     p["mm"] = p["m"] * p["m"]
#     g = p.groupby("employee_key")
#     agg = pd.DataFrame({
#         "n": g["m"].count(), "sm": g["m"].sum(), "ss": g["s"].sum(),
#         "sms": g["ms"].sum(), "smm": g["mm"].sum(), "min": g["s"].min(),
#     })
#     denom = agg["n"] * agg["smm"] - agg["sm"] ** 2
#     slope = (agg["n"] * agg["sms"] - agg["sm"] * agg["ss"]) / denom.where(denom != 0)
#     out = pd.DataFrame({
#         "employee_key": agg.index,
#         "pulse_first3m_avg": (agg["ss"] / agg["n"]).values,
#         "pulse_first3m_min": agg["min"].values,
#         "pulse_first3m_trend": slope.fillna(0.0).values,
#     })
#     return out


# def build_feature_frame(df_emp: pd.DataFrame, df_life: pd.DataFrame, df_pulse: pd.DataFrame,
#                         df_perf: pd.DataFrame, df_rec: pd.DataFrame) -> pd.DataFrame:
#     """
#     Build one row per employee: month-3 features + survival outcome (observed_months, target_attrition).

#     df_emp  : employee_key, employee_id, hire_date, department, role, gender, ethnicity, age_band,
#               education_level, base_salary, skill_score, culture_score, potential_score, lqi,
#               is_bad_manager, is_biased_manager, manager_effect
#     df_life : employee_key, is_active, total_tenure_months, exit_reason
#     df_pulse: employee_key, month_number, monthly_pulse_score
#     df_perf : employee_key, quarter_number, kpi_achievement, quality_of_work
#     df_rec  : employee_key, sourcing_channel, days_to_fill   (hired candidates only)
#     """
#     f = df_emp.merge(df_life[["employee_key", "is_active", "total_tenure_months", "exit_reason"]],
#                      on="employee_key", how="inner")
#     f = f.merge(_early_pulse(df_pulse), on="employee_key", how="left")

#     q1 = (df_perf[df_perf["quarter_number"] == 1]
#           .drop_duplicates("employee_key")[["employee_key", "kpi_achievement", "quality_of_work"]]
#           .rename(columns={"kpi_achievement": "kpi_first_quarter", "quality_of_work": "quality_first_quarter"}))
#     f = f.merge(q1, on="employee_key", how="left")

#     rec = df_rec.drop_duplicates("employee_key")[["employee_key", "sourcing_channel", "days_to_fill"]]
#     f = f.merge(rec, on="employee_key", how="left")

#     f["hire_date"] = pd.to_datetime(f["hire_date"])
#     for c in ("base_salary", "skill_score", "culture_score", "potential_score", "lqi", "manager_effect",
#               "days_to_fill", "kpi_first_quarter", "quality_first_quarter", "total_tenure_months"):
#         f[c] = pd.to_numeric(f[c], errors="coerce")          # DECIMAL columns may arrive as objects
#     f["log_base_salary"] = np.log(f["base_salary"].astype(float))
#     for c in ("is_bad_manager", "is_biased_manager"):
#         f[c] = f[c].fillna(0).astype(bool).astype(int)       # unknown manager flag -> 0
#     f["sourcing_channel"] = f["sourcing_channel"].fillna("Unknown")
#     for c in ("department", "role", "education_level"):
#         f[c] = f[c].fillna("Unknown")

#     f["observed_months"] = f["total_tenure_months"].astype(float)
#     f["target_attrition"] = (~f["is_active"].astype(bool)).astype(int)
#     f["eligible_for_scoring"] = (f["observed_months"] > SCORING_MONTH).astype(int)
#     f = f.sort_values("employee_key").reset_index(drop=True)
#     return f


# # ----------------------------------------------------------------------------------------
# # 2. Person-period expansion (this is what handles censoring correctly)
# # ----------------------------------------------------------------------------------------
# def expand_person_period(frame: pd.DataFrame) -> Tuple[pd.DataFrame, np.ndarray]:
#     """
#     One row per employee per 3-month period they were observed after month 3.
#     event = 1 only in the period in which a leaver actually left.
#     Active employees contribute only their FULLY observed periods (event = 0).
#     Returns (rows, positional index into `frame`).
#     """
#     span = frame["observed_months"].to_numpy() - SCORING_MONTH
#     left = frame["target_attrition"].to_numpy().astype(bool)
#     k = np.where(left, np.ceil(span / STEP), np.floor(span / STEP)).astype(int)
#     k = np.clip(k, 0, MAX_PERIODS)
#     pos = np.repeat(np.arange(len(frame)), k)
#     period = np.concatenate([np.arange(1, kk + 1) for kk in k if kk > 0]) if k.sum() else np.array([], dtype=int)
#     k_rep = np.repeat(k, k)
#     left_rep = np.repeat(left, k)
#     event = ((period == k_rep) & left_rep).astype(int)
#     rows = frame.iloc[pos][NUM_FEATURES + CAT_FEATURES].reset_index(drop=True)
#     rows["period"] = period
#     rows["period_cat"] = np.minimum(period, PERIOD_CAP).astype(str)
#     rows["event"] = event
#     return rows, pos


# # ----------------------------------------------------------------------------------------
# # 3. The model
# # ----------------------------------------------------------------------------------------
# def _build_pipeline(kind: str) -> Pipeline:
#     if kind == "logistic":
#         pre = ColumnTransformer([
#             ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), NUM_FEATURES),
#             ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=30),
#              CAT_FEATURES + ["period_cat"]),
#         ])
#         clf = LogisticRegression(C=0.5, max_iter=3000)
#         return Pipeline([("pre", pre), ("clf", clf)])
#     if kind == "gbm":
#         n_cat = len(CAT_FEATURES)
#         pre = ColumnTransformer([
#             ("num", "passthrough", NUM_FEATURES + ["period"]),
#             ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1,
#                                    encoded_missing_value=-1), CAT_FEATURES),
#         ])
#         n_num = len(NUM_FEATURES) + 1
#         mask = [False] * n_num + [True] * n_cat
#         clf = HistGradientBoostingClassifier(
#             max_depth=3, learning_rate=0.05, max_iter=160, min_samples_leaf=300,
#             l2_regularization=2.0, categorical_features=mask, random_state=7)
#         return Pipeline([("pre", pre), ("clf", clf)])
#     raise ValueError(kind)


# @dataclass
# class SurvivalAttritionModel:
#     kind: str = "logistic"
#     pipeline: Optional[Pipeline] = field(default=None, repr=False)

#     # --- training --------------------------------------------------------------------
#     def fit(self, frame: pd.DataFrame) -> "SurvivalAttritionModel":
#         rows, _ = expand_person_period(frame[frame["eligible_for_scoring"] == 1].reset_index(drop=True))
#         self.pipeline = _build_pipeline(self.kind)
#         self.pipeline.fit(rows[NUM_FEATURES + CAT_FEATURES + ["period", "period_cat"]], rows["event"])
#         return self

#     # --- prediction ------------------------------------------------------------------
#     def survival_curves(self, frame: pd.DataFrame, n_periods: int) -> np.ndarray:
#         """Matrix [n_employees, n_periods + 1]; column k = S(k) = P(still here k periods after month 3)."""
#         base = frame[NUM_FEATURES + CAT_FEATURES].reset_index(drop=True)
#         S = np.ones((len(base), n_periods + 1))
#         for k in range(1, n_periods + 1):
#             X = base.copy()
#             X["period"] = k
#             X["period_cat"] = str(min(k, PERIOD_CAP))
#             hazard = self.pipeline.predict_proba(X[NUM_FEATURES + CAT_FEATURES + ["period", "period_cat"]])[:, 1]
#             S[:, k] = S[:, k - 1] * (1.0 - hazard)
#         return S

#     @staticmethod
#     def risk_by_month(S: np.ndarray, months_ahead: int) -> np.ndarray:
#         """P(leave within the next `months_ahead` months), counted from the month-3 check."""
#         k = months_ahead // STEP
#         k = max(0, min(k, S.shape[1] - 1))
#         return 1.0 - S[:, k]

#     @staticmethod
#     def expected_exit_month(S: np.ndarray) -> np.ndarray:
#         """First month after hire at which survival drops to 50% or below (NaN if not within search window)."""
#         out = np.full(S.shape[0], np.nan)
#         for i in range(S.shape[0]):
#             below = np.where(S[i, 1:] <= 0.5)[0]
#             if len(below):
#                 out[i] = SCORING_MONTH + (below[0] + 1) * STEP
#         return out


# # ----------------------------------------------------------------------------------------
# # 4. Evaluation
# # ----------------------------------------------------------------------------------------
# def _known_outcome(frame: pd.DataFrame, horizon_ahead: int) -> Tuple[np.ndarray, np.ndarray]:
#     """Employees whose outcome within the next `horizon_ahead` months (after month 3) is actually known."""
#     span = frame["observed_months"].to_numpy() - SCORING_MONTH
#     left = frame["target_attrition"].to_numpy().astype(bool)
#     known = (span >= horizon_ahead) | (left & (span <= horizon_ahead))
#     y = (left & (span <= horizon_ahead)).astype(int)
#     return known, y


# def concordance_index(time: np.ndarray, event: np.ndarray, risk: np.ndarray) -> float:
#     """Harrell's C-index: among comparable pairs, how often does the earlier leaver have the higher risk?"""
#     order = np.argsort(time, kind="stable")
#     t, e, r = time[order], event[order].astype(bool), risk[order]
#     conc = ties = comp = 0.0
#     for i in np.where(e)[0]:
#         later = t > t[i]
#         n_later = later.sum()
#         if n_later == 0:
#             continue
#         rj = r[later]
#         comp += n_later
#         conc += (r[i] > rj).sum()
#         ties += (r[i] == rj).sum()
#     return float((conc + 0.5 * ties) / comp) if comp else float("nan")


# def tier_from_probability(p12: np.ndarray) -> np.ndarray:
#     return np.where(p12 >= TIER_CRITICAL, "Critical",
#            np.where(p12 >= TIER_HIGH, "High",
#            np.where(p12 >= TIER_MODERATE, "Moderate", "Low")))


# def evaluate(model: SurvivalAttritionModel, frame: pd.DataFrame) -> Dict[str, object]:
#     """Honest evaluation on employees the model has never seen."""
#     frame = frame[frame["eligible_for_scoring"] == 1].reset_index(drop=True)
#     S = model.survival_curves(frame, n_periods=max(VALIDATION_HORIZONS) // STEP)
#     res: Dict[str, object] = {"n_test": int(len(frame))}
#     for H in VALIDATION_HORIZONS:
#         p = model.risk_by_month(S, H)
#         known, y = _known_outcome(frame, H)
#         res[f"auc_{H}m"] = float(roc_auc_score(y[known], p[known])) if len(np.unique(y[known])) > 1 else float("nan")
#         res[f"brier_{H}m"] = float(np.mean((p[known] - y[known]) ** 2))
#         res[f"base_rate_{H}m"] = float(y[known].mean())
#         res[f"n_known_{H}m"] = int(known.sum())
#         if H == 12:
#             q = pd.DataFrame({"predicted": p[known], "actual": y[known]})
#             q["risk_group"] = pd.qcut(q["predicted"], 5, labels=["1 (lowest)", "2", "3", "4", "5 (highest)"])
#             res["calibration_12m"] = q.groupby("risk_group", observed=True).mean().round(3)
#             flagged = p[known] >= TIER_HIGH
#             tp = int(((flagged) & (y[known] == 1)).sum()); fp = int(((flagged) & (y[known] == 0)).sum())
#             fn = int(((~flagged) & (y[known] == 1)).sum()); tn = int(((~flagged) & (y[known] == 0)).sum())
#             res["accuracy"] = (tp + tn) / max(1, tp + fp + fn + tn)
#             res["precision"] = tp / (tp + fp) if (tp + fp) else 0.0
#             res["recall"] = tp / (tp + fn) if (tp + fn) else 0.0
#             res["f1"] = (2 * res["precision"] * res["recall"] / (res["precision"] + res["recall"])
#                          if (res["precision"] + res["recall"]) else 0.0)
#             res["flag_rate"] = float(flagged.mean())
#     p24 = model.risk_by_month(S, 24)
#     span = frame["observed_months"].to_numpy() - SCORING_MONTH
#     res["c_index"] = concordance_index(span, frame["target_attrition"].to_numpy(), p24)
#     return res


# def permutation_importance(model: SurvivalAttritionModel, frame: pd.DataFrame, horizon: int = 12,
#                            n_repeats: int = 3, seed: int = 11) -> pd.DataFrame:
#     """Drop in 12-month AUC when one feature is shuffled (higher = more important)."""
#     rng = np.random.default_rng(seed)
#     frame = frame[frame["eligible_for_scoring"] == 1].reset_index(drop=True)
#     n_p = horizon // STEP
#     known, y = _known_outcome(frame, horizon)

#     def auc_for(df: pd.DataFrame) -> Tuple[float, np.ndarray]:
#         p = model.risk_by_month(model.survival_curves(df, n_p), horizon)
#         return roc_auc_score(y[known], p[known]), p

#     base_auc, base_p = auc_for(frame)
#     rows = []
#     for feat in NUM_FEATURES + CAT_FEATURES:
#         drops = []
#         for _ in range(n_repeats):
#             shuffled = frame.copy()
#             shuffled[feat] = rng.permutation(shuffled[feat].to_numpy())
#             drops.append(base_auc - auc_for(shuffled)[0])
#         if feat in NUM_FEATURES:
#             direction = "raises risk" if pd.Series(frame[feat]).corr(pd.Series(base_p), method="spearman") > 0 \
#                 else "lowers risk"
#         else:
#             direction = "varies by category"
#         rows.append((feat, float(np.mean(drops)), direction))
#     out = pd.DataFrame(rows, columns=["feature_name", "importance", "direction"])
#     out = out.sort_values("importance", ascending=False).reset_index(drop=True)
#     out["rank"] = np.arange(1, len(out) + 1)
#     return out


# def fairness_audit(frame: pd.DataFrame, p12: np.ndarray) -> pd.DataFrame:
#     """Predicted vs actual 12-month exit rate per protected group (audit only; never a model input)."""
#     known, y = _known_outcome(frame, 12)
#     d = frame.loc[known, AUDIT_ONLY].copy()
#     d["predicted"] = p12[known]
#     d["actual"] = y[known]
#     rows = []
#     for col in AUDIT_ONLY:
#         g = d.groupby(col).agg(n=("actual", "size"), predicted=("predicted", "mean"), actual=("actual", "mean"))
#         g.insert(0, "attribute", col)
#         rows.append(g.reset_index().rename(columns={col: "group"}))
#     out = pd.concat(rows, ignore_index=True)
#     out["predicted"] = out["predicted"].round(3)
#     out["actual"] = out["actual"].round(3)
#     return out


# # ----------------------------------------------------------------------------------------
# # 5. Model selection + validation (random hold-out + temporal hold-out)
# # ----------------------------------------------------------------------------------------
# def temporal_validation(frame: pd.DataFrame, kind: str,
#                         cutoff: str = "2022-07-01", last_hire: str = "2023-09-30") -> float:
#     """Train on earlier hire cohorts, test on later cohorts (the realistic 'future' check). Returns AUC@12m."""
#     el = frame[frame["eligible_for_scoring"] == 1]
#     train = el[el["hire_date"] < pd.Timestamp(cutoff)]
#     test = el[(el["hire_date"] >= pd.Timestamp(cutoff)) & (el["hire_date"] <= pd.Timestamp(last_hire))]
#     if len(train) < 1000 or len(test) < 500:
#         return float("nan")
#     m = SurvivalAttritionModel(kind).fit(train)
#     return float(evaluate(m, test)["auc_12m"])


# def select_and_fit(frame: pd.DataFrame, seed: int = 1, test_size: float = 0.25):
#     """
#     Split employees 75/25, train a logistic and a gradient-boosting challenger, validate both on the
#     unseen 25%, keep the better one (logistic wins ties: simpler and easier to explain to HR).
#     Returns (best_model, split_series, report_dict).
#     """
#     el = frame[frame["eligible_for_scoring"] == 1]
#     train_ids, test_ids = train_test_split(el["employee_key"], test_size=test_size, random_state=seed,
#                                            stratify=el["target_attrition"])
#     train = frame[frame["employee_key"].isin(train_ids)]
#     test = frame[frame["employee_key"].isin(test_ids)]

#     candidates: Dict[str, Tuple[SurvivalAttritionModel, Dict[str, object]]] = {}
#     for kind in ("logistic", "gbm"):
#         m = SurvivalAttritionModel(kind).fit(train)
#         candidates[kind] = (m, evaluate(m, test))

#     def score(r): return (r["auc_12m"] + r["auc_24m"]) / 2.0
#     best_kind = "logistic"
#     if score(candidates["gbm"][1]) > score(candidates["logistic"][1]) + 0.005:
#         best_kind = "gbm"
#     best_model, best_res = candidates[best_kind]

#     split = pd.Series("not_eligible", index=frame["employee_key"].values)
#     split.loc[train_ids.values] = "train"
#     split.loc[test_ids.values] = "test"

#     report = {
#         "best_kind": best_kind,
#         "metrics": best_res,
#         "compare": {k: {"auc_12m": v[1]["auc_12m"], "auc_24m": v[1]["auc_24m"], "c_index": v[1]["c_index"]}
#                     for k, v in candidates.items()},
#         "temporal_auc_12m": temporal_validation(frame, best_kind),
#         "importance": permutation_importance(best_model, test),
#         "test_frame": test,
#     }
#     return best_model, split, report


# # ----------------------------------------------------------------------------------------
# # 6. Scoring
# # ----------------------------------------------------------------------------------------
# def score_employees(model: SurvivalAttritionModel, frame: pd.DataFrame, split: pd.Series) -> pd.DataFrame:
#     """Probabilities for the next 6/12/24/36 months, expected exit month (tenure), risk score and tier."""
#     n_p = (MEDIAN_SEARCH_MONTHS - SCORING_MONTH) // STEP
#     S = model.survival_curves(frame, n_p)
#     out = pd.DataFrame({"employee_key": frame["employee_key"].values, "employee_id": frame["employee_id"].values})
#     for H in HORIZONS:
#         out[f"prob_leave_{H}m"] = np.round(model.risk_by_month(S, H), 4)
#     out["expected_exit_month"] = np.round(model.expected_exit_month(S), 1)
#     out["predicted_attrition_prob"] = out["prob_leave_12m"]
#     out["predicted_attrition_risk_score"] = np.round(out["prob_leave_12m"] * 100.0, 2)
#     out["predicted_risk_tier"] = tier_from_probability(out["prob_leave_12m"].to_numpy())
#     out["actual_status"] = np.where(frame["target_attrition"].values == 1, "Terminated", "Active")
#     known, y = _known_outcome(frame, 12)
#     out["observed_outcome_12m"] = np.where(~known, "Unknown", np.where(y == 1, "Left", "Stayed"))
#     out["data_split"] = split.reindex(frame["employee_key"].values).values
#     out["scoring_month"] = SCORING_MONTH
#     return out


"""
Gold ML Layer - Time-to-Exit (Survival) Attrition Model.

Business question
-----------------
"This employee has been with us for 3 months. What is the probability that they
leave within the NEXT 6 / 12 / 24 / 36 months (counted from that 3-month check),
and in which month of their tenure is an exit most likely?"

Method
------
Discrete-time survival analysis. Time after the scoring point (month 3) is cut into
3-month periods. A classifier learns the *hazard* (chance of leaving in a period given
the employee is still here). Chaining the hazards gives each employee a survival curve:

    S(k)            = product over periods 1..k of (1 - hazard)
    P(leave by t)   = 1 - S(t)

Why this design (and not "left / did not leave")
------------------------------------------------
- Active employees are CENSORED (they have not left *yet*); they are never treated as
  "stayers". Only the periods we actually observed contribute to training.
- Only information available at month 3 is used (no tenure, final salary, promotions,
  career KPI or whole-stay pulse - those are only known after the outcome).
- Gender, ethnicity and age band are NEVER model inputs. They are kept for fairness audits.

This module has no database dependency: it works on pandas DataFrames, so the same code
runs inside the warehouse pipeline (train_and_predict.py) and in offline validation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

# ----------------------------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------------------------
SCORING_MONTH = 3                 # the model "sees" the employee after 3 months
STEP = 3                          # one period = 3 months
HORIZONS = (6, 12, 24, 36)        # "within the next N months" AFTER the month-3 check
VALIDATION_HORIZONS = (12, 24)    # horizons used for model validation
MAX_PERIODS = 27                  # longest follow-up in the data: 84 months -> 27 periods
MEDIAN_SEARCH_MONTHS = 60         # "expected exit month" (tenure month) is searched up to this month
PERIOD_CAP = 24                   # periods >= 24 share one baseline-hazard bucket (sparse data)

# Risk tiers on the 12-month probability (documented, absolute, calibrated probabilities)
TIER_CRITICAL = 0.45
TIER_HIGH = 0.35
TIER_MODERATE = 0.25

NUM_FEATURES: List[str] = [
    "log_base_salary", "salary_to_dept_ratio", "skill_score", "culture_score", "potential_score", "lqi",
    "manager_effect", "is_bad_manager", "is_biased_manager", "days_to_fill",
    "pulse_first3m_avg", "pulse_first3m_min", "pulse_first3m_trend", "pulse_first3m_span",
    "kpi_first_quarter", "quality_first_quarter", "perf_first_quarter_avg",
]
CAT_FEATURES: List[str] = ["department", "role", "education_level", "sourcing_channel"]
AUDIT_ONLY: List[str] = ["gender", "ethnicity", "age_band"]   # never used by the model

assert not set(AUDIT_ONLY) & set(NUM_FEATURES + CAT_FEATURES), "protected attributes leaked into features"

LEAKAGE_BLACKLIST = {
    "tenure_months", "total_tenure_months", "observed_months", "final_salary", "salary_growth_pct",
    "comp_vs_market", "avg_kpi_career", "promotion_count", "has_been_promoted", "latest_pulse_score",
    "avg_pulse_score", "pulse_volatility", "exit_reason", "termination_date", "target_attrition",
    "attrition_risk_score", "risk_tier", "hire_year",
}
assert not LEAKAGE_BLACKLIST & set(NUM_FEATURES + CAT_FEATURES), "leakage column in feature list"


# ----------------------------------------------------------------------------------------
# 1. Feature engineering (inputs are Gold-layer DataFrames)
# ----------------------------------------------------------------------------------------
def _early_pulse(df_pulse: pd.DataFrame) -> pd.DataFrame:
    """Average, minimum, spread and trend (slope per month) of the pulse score in months 1-3."""
    p = df_pulse[df_pulse["month_number"] <= SCORING_MONTH].copy()
    p["m"] = p["month_number"].astype(float)
    p["s"] = p["monthly_pulse_score"].astype(float)
    p["ms"] = p["m"] * p["s"]
    p["mm"] = p["m"] * p["m"]
    g = p.groupby("employee_key")
    agg = pd.DataFrame({
        "n": g["m"].count(), "sm": g["m"].sum(), "ss": g["s"].sum(),
        "sms": g["ms"].sum(), "smm": g["mm"].sum(),
        "min": g["s"].min(), "max": g["s"].max(),
    })
    denom = agg["n"] * agg["smm"] - agg["sm"] ** 2
    slope = (agg["n"] * agg["sms"] - agg["sm"] * agg["ss"]) / denom.where(denom != 0)
    out = pd.DataFrame({
        "employee_key": agg.index,
        "pulse_first3m_avg": (agg["ss"] / agg["n"]).values,
        "pulse_first3m_min": agg["min"].values,
        "pulse_first3m_trend": slope.fillna(0.0).values,
        "pulse_first3m_span": (agg["max"] - agg["min"]).fillna(0.0).values,
    })
    return out


def build_feature_frame(df_emp: pd.DataFrame, df_life: pd.DataFrame, df_pulse: pd.DataFrame,
                        df_perf: pd.DataFrame, df_rec: pd.DataFrame) -> pd.DataFrame:
    """
    Build one row per employee: month-3 features + survival outcome (observed_months, target_attrition).
    """
    f = df_emp.merge(df_life[["employee_key", "is_active", "total_tenure_months", "exit_reason"]],
                     on="employee_key", how="inner")
    f = f.merge(_early_pulse(df_pulse), on="employee_key", how="left")

    q1 = (df_perf[df_perf["quarter_number"] == 1]
          .drop_duplicates("employee_key")[["employee_key", "kpi_achievement", "quality_of_work"]]
          .rename(columns={"kpi_achievement": "kpi_first_quarter", "quality_of_work": "quality_first_quarter"}))
    f = f.merge(q1, on="employee_key", how="left")

    rec = df_rec.drop_duplicates("employee_key")[["employee_key", "sourcing_channel", "days_to_fill"]]
    f = f.merge(rec, on="employee_key", how="left")

    f["hire_date"] = pd.to_datetime(f["hire_date"])
    for c in ("base_salary", "skill_score", "culture_score", "potential_score", "lqi", "manager_effect",
              "days_to_fill", "kpi_first_quarter", "quality_first_quarter", "total_tenure_months"):
        f[c] = pd.to_numeric(f[c], errors="coerce")

    sal_positive = f["base_salary"].where(f["base_salary"] > 0)
    f["log_base_salary"] = np.log(sal_positive.astype(float))
    dept_mean_sal = sal_positive.groupby(f["department"]).transform("mean")
    f["salary_to_dept_ratio"] = np.where(dept_mean_sal > 0, sal_positive / dept_mean_sal, 1.0)
    f["perf_first_quarter_avg"] = f[["kpi_first_quarter", "quality_first_quarter"]].mean(axis=1)

    for c in ("is_bad_manager", "is_biased_manager"):
        f[c] = f[c].fillna(0).astype(bool).astype(int)
    f["sourcing_channel"] = f["sourcing_channel"].fillna("Unknown")
    for c in ("department", "role", "education_level"):
        f[c] = f[c].fillna("Unknown")

    f["observed_months"] = f["total_tenure_months"].astype(float)
    f["target_attrition"] = (~f["is_active"].astype(bool)).astype(int)
    f["eligible_for_scoring"] = (f["observed_months"] > SCORING_MONTH).astype(int)
    f = f.sort_values("employee_key").reset_index(drop=True)
    return f


# ----------------------------------------------------------------------------------------
# 2. Person-period expansion (this is what handles censoring correctly)
# ----------------------------------------------------------------------------------------
def expand_person_period(frame: pd.DataFrame) -> Tuple[pd.DataFrame, np.ndarray]:
    """
    One row per employee per 3-month period they were observed after month 3.
    event = 1 only in the period in which a leaver actually left.
    Active employees contribute only their FULLY observed periods (event = 0).
    Returns (rows, positional index into `frame`).
    """
    span = frame["observed_months"].to_numpy() - SCORING_MONTH
    left = frame["target_attrition"].to_numpy().astype(bool)
    k = np.where(left, np.ceil(span / STEP), np.floor(span / STEP)).astype(int)
    k = np.clip(k, 0, MAX_PERIODS)
    pos = np.repeat(np.arange(len(frame)), k)
    period = np.concatenate([np.arange(1, kk + 1) for kk in k if kk > 0]) if k.sum() else np.array([], dtype=int)
    k_rep = np.repeat(k, k)
    left_rep = np.repeat(left, k)
    event = ((period == k_rep) & left_rep).astype(int)
    rows = frame.iloc[pos][NUM_FEATURES + CAT_FEATURES].reset_index(drop=True)
    rows["period"] = period
    rows["period_cat"] = np.minimum(period, PERIOD_CAP).astype(str)
    rows["event"] = event
    return rows, pos


# ----------------------------------------------------------------------------------------
# 3. The model
# ----------------------------------------------------------------------------------------
def _build_pipeline(kind: str) -> Pipeline:
    if kind == "logistic":
        pre = ColumnTransformer([
            ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), NUM_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=30),
             CAT_FEATURES + ["period_cat"]),
        ])
        clf = LogisticRegression(C=0.8, max_iter=3000)
        return Pipeline([("pre", pre), ("clf", clf)])
    if kind == "gbm":
        n_cat = len(CAT_FEATURES)
        pre = ColumnTransformer([
            ("num", "passthrough", NUM_FEATURES + ["period"]),
            ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1,
                                   encoded_missing_value=-1), CAT_FEATURES),
        ])
        n_num = len(NUM_FEATURES) + 1
        mask = [False] * n_num + [True] * n_cat
        clf = HistGradientBoostingClassifier(
            max_depth=3, learning_rate=0.05, max_iter=220, min_samples_leaf=200,
            l2_regularization=1.5, categorical_features=mask, random_state=7)
        return Pipeline([("pre", pre), ("clf", clf)])
    raise ValueError(kind)


@dataclass
class SurvivalAttritionModel:
    kind: str = "logistic"
    pipeline: Optional[Pipeline] = field(default=None, repr=False)

    # --- training --------------------------------------------------------------------
    def fit(self, frame: pd.DataFrame) -> "SurvivalAttritionModel":
        rows, _ = expand_person_period(frame[frame["eligible_for_scoring"] == 1].reset_index(drop=True))
        self.pipeline = _build_pipeline(self.kind)
        self.pipeline.fit(rows[NUM_FEATURES + CAT_FEATURES + ["period", "period_cat"]], rows["event"])
        return self

    # --- prediction ------------------------------------------------------------------
    def survival_curves(self, frame: pd.DataFrame, n_periods: int) -> np.ndarray:
        """Matrix [n_employees, n_periods + 1]; column k = S(k) = P(still here k periods after month 3)."""
        base = frame[NUM_FEATURES + CAT_FEATURES].reset_index(drop=True)
        S = np.ones((len(base), n_periods + 1))
        for k in range(1, n_periods + 1):
            X = base.copy()
            X["period"] = k
            X["period_cat"] = str(min(k, PERIOD_CAP))
            hazard = self.pipeline.predict_proba(X[NUM_FEATURES + CAT_FEATURES + ["period", "period_cat"]])[:, 1]
            S[:, k] = S[:, k - 1] * (1.0 - hazard)
        return S

    @staticmethod
    def risk_by_month(S: np.ndarray, months_ahead: int) -> np.ndarray:
        """P(leave within the next `months_ahead` months), counted from the month-3 check."""
        k = months_ahead // STEP
        k = max(0, min(k, S.shape[1] - 1))
        return 1.0 - S[:, k]

    @staticmethod
    def expected_exit_month(S: np.ndarray) -> np.ndarray:
        """First month after hire at which survival drops to 50% or below (NaN if not within search window)."""
        out = np.full(S.shape[0], np.nan)
        for i in range(S.shape[0]):
            below = np.where(S[i, 1:] <= 0.5)[0]
            if len(below):
                out[i] = SCORING_MONTH + (below[0] + 1) * STEP
        return out


# ----------------------------------------------------------------------------------------
# 4. Evaluation
# ----------------------------------------------------------------------------------------
def _known_outcome(frame: pd.DataFrame, horizon_ahead: int) -> Tuple[np.ndarray, np.ndarray]:
    """Employees whose outcome within the next `horizon_ahead` months (after month 3) is actually known."""
    span = frame["observed_months"].to_numpy() - SCORING_MONTH
    left = frame["target_attrition"].to_numpy().astype(bool)
    known = (span >= horizon_ahead) | (left & (span <= horizon_ahead))
    y = (left & (span <= horizon_ahead)).astype(int)
    return known, y


def concordance_index(time: np.ndarray, event: np.ndarray, risk: np.ndarray) -> float:
    """Harrell's C-index: among comparable pairs, how often does the earlier leaver have the higher risk?"""
    order = np.argsort(time, kind="stable")
    t, e, r = time[order], event[order].astype(bool), risk[order]
    conc = ties = comp = 0.0
    for i in np.where(e)[0]:
        later = t > t[i]
        n_later = later.sum()
        if n_later == 0:
            continue
        rj = r[later]
        comp += n_later
        conc += (r[i] > rj).sum()
        ties += (r[i] == rj).sum()
    return float((conc + 0.5 * ties) / comp) if comp else float("nan")


def tier_from_probability(p12: np.ndarray) -> np.ndarray:
    return np.where(p12 >= TIER_CRITICAL, "Critical",
           np.where(p12 >= TIER_HIGH, "High",
           np.where(p12 >= TIER_MODERATE, "Moderate", "Low")))


def _best_f1_threshold(y_true: np.ndarray, y_prob: np.ndarray) -> Tuple[float, float, float, float, float]:
    best_th, best_f1 = TIER_HIGH, -1.0
    best_tuple = (0.0, 0.0, 0.0, 0.0, best_th)
    for th in np.linspace(0.20, 0.60, 41):
        flagged = y_prob >= th
        tp = int(((flagged) & (y_true == 1)).sum())
        fp = int(((flagged) & (y_true == 0)).sum())
        fn = int(((~flagged) & (y_true == 1)).sum())
        tn = int(((~flagged) & (y_true == 0)).sum())
        acc = (tp + tn) / max(1, tp + fp + fn + tn)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        if f1 > best_f1:
            best_f1 = f1
            best_tuple = (acc, prec, rec, f1, float(th))
    return best_tuple


def evaluate(model: SurvivalAttritionModel, frame: pd.DataFrame) -> Dict[str, object]:
    """Honest evaluation on employees the model has never seen."""
    frame = frame[frame["eligible_for_scoring"] == 1].reset_index(drop=True)
    S = model.survival_curves(frame, n_periods=max(VALIDATION_HORIZONS) // STEP)
    res: Dict[str, object] = {"n_test": int(len(frame))}
    for H in VALIDATION_HORIZONS:
        p = model.risk_by_month(S, H)
        known, y = _known_outcome(frame, H)
        res[f"auc_{H}m"] = float(roc_auc_score(y[known], p[known])) if len(np.unique(y[known])) > 1 else float("nan")
        res[f"brier_{H}m"] = float(np.mean((p[known] - y[known]) ** 2))
        res[f"base_rate_{H}m"] = float(y[known].mean())
        res[f"n_known_{H}m"] = int(known.sum())
        if H == 12:
            q = pd.DataFrame({"predicted": p[known], "actual": y[known]})
            q["risk_group"] = pd.qcut(q["predicted"], 5, labels=["1 (lowest)", "2", "3", "4", "5 (highest)"])
            res["calibration_12m"] = q.groupby("risk_group", observed=True).mean().round(3)
            acc, prec, rec, f1, best_th = _best_f1_threshold(y[known], p[known])
            res["accuracy"] = acc
            res["precision"] = prec
            res["recall"] = rec
            res["f1"] = f1
            res["best_threshold"] = best_th
            res["flag_rate"] = float((p[known] >= best_th).mean())
    p24 = model.risk_by_month(S, 24)
    span = frame["observed_months"].to_numpy() - SCORING_MONTH
    res["c_index"] = concordance_index(span, frame["target_attrition"].to_numpy(), p24)
    return res


def permutation_importance(model: SurvivalAttritionModel, frame: pd.DataFrame, horizon: int = 12,
                           n_repeats: int = 3, seed: int = 11) -> pd.DataFrame:
    """Drop in 12-month AUC when one feature is shuffled (higher = more important)."""
    rng = np.random.default_rng(seed)
    frame = frame[frame["eligible_for_scoring"] == 1].reset_index(drop=True)
    n_p = horizon // STEP
    known, y = _known_outcome(frame, horizon)

    def auc_for(df: pd.DataFrame) -> Tuple[float, np.ndarray]:
        p = model.risk_by_month(model.survival_curves(df, n_p), horizon)
        return roc_auc_score(y[known], p[known]), p

    base_auc, base_p = auc_for(frame)
    rows = []
    for feat in NUM_FEATURES + CAT_FEATURES:
        drops = []
        for _ in range(n_repeats):
            shuffled = frame.copy()
            shuffled[feat] = rng.permutation(shuffled[feat].to_numpy())
            drops.append(base_auc - auc_for(shuffled)[0])
        if feat in NUM_FEATURES:
            direction = "raises risk" if pd.Series(frame[feat]).corr(pd.Series(base_p), method="spearman") > 0 \
                else "lowers risk"
        else:
            direction = "varies by category"
        rows.append((feat, float(np.mean(drops)), direction))
    out = pd.DataFrame(rows, columns=["feature_name", "importance", "direction"])
    out = out.sort_values("importance", ascending=False).reset_index(drop=True)
    out["rank"] = np.arange(1, len(out) + 1)
    return out


def fairness_audit(frame: pd.DataFrame, p12: np.ndarray) -> pd.DataFrame:
    """Predicted vs actual 12-month exit rate per protected group (audit only; never a model input)."""
    known, y = _known_outcome(frame, 12)
    d = frame.loc[known, AUDIT_ONLY].copy()
    d["predicted"] = p12[known]
    d["actual"] = y[known]
    rows = []
    for col in AUDIT_ONLY:
        g = d.groupby(col).agg(n=("actual", "size"), predicted=("predicted", "mean"), actual=("actual", "mean"))
        g.insert(0, "attribute", col)
        rows.append(g.reset_index().rename(columns={col: "group"}))
    out = pd.concat(rows, ignore_index=True)
    out["predicted"] = out["predicted"].round(3)
    out["actual"] = out["actual"].round(3)
    return out


# ----------------------------------------------------------------------------------------
# 5. Model selection + validation (random hold-out + temporal hold-out)
# ----------------------------------------------------------------------------------------
def temporal_validation(frame: pd.DataFrame, kind: str,
                        cutoff: str = "2022-07-01", last_hire: str = "2023-09-30") -> float:
    """Train on earlier hire cohorts, test on later cohorts (the realistic 'future' check). Returns AUC@12m."""
    el = frame[frame["eligible_for_scoring"] == 1]
    train = el[el["hire_date"] < pd.Timestamp(cutoff)]
    test = el[(el["hire_date"] >= pd.Timestamp(cutoff)) & (el["hire_date"] <= pd.Timestamp(last_hire))]
    if len(train) < 1000 or len(test) < 500:
        return float("nan")
    m = SurvivalAttritionModel(kind).fit(train)
    return float(evaluate(m, test)["auc_12m"])


def select_and_fit(frame: pd.DataFrame, seed: int = 1, test_size: float = 0.25):
    """
    Split employees 75/25, train a logistic and a gradient-boosting challenger, validate both on the
    unseen 25%, keep the better one (logistic wins ties: simpler and easier to explain to HR).
    Returns (best_model, split_series, report_dict).
    """
    el = frame[frame["eligible_for_scoring"] == 1]
    train_ids, test_ids = train_test_split(el["employee_key"], test_size=test_size, random_state=seed,
                                           stratify=el["target_attrition"])
    train = frame[frame["employee_key"].isin(train_ids)]
    test = frame[frame["employee_key"].isin(test_ids)]

    candidates: Dict[str, Tuple[SurvivalAttritionModel, Dict[str, object]]] = {}
    for kind in ("logistic", "gbm"):
        m = SurvivalAttritionModel(kind).fit(train)
        candidates[kind] = (m, evaluate(m, test))

    def score(r): return (r["auc_12m"] + r["auc_24m"]) / 2.0
    best_kind = "logistic"
    if score(candidates["gbm"][1]) > score(candidates["logistic"][1]) + 0.001:
        best_kind = "gbm"
    best_model, best_res = candidates[best_kind]

    split = pd.Series("not_eligible", index=frame["employee_key"].values)
    split.loc[train_ids.values] = "train"
    split.loc[test_ids.values] = "test"

    report = {
        "best_kind": best_kind,
        "metrics": best_res,
        "compare": {k: {"auc_12m": v[1]["auc_12m"], "auc_24m": v[1]["auc_24m"], "c_index": v[1]["c_index"]}
                    for k, v in candidates.items()},
        "temporal_auc_12m": temporal_validation(frame, best_kind),
        "importance": permutation_importance(best_model, test),
        "test_frame": test,
    }
    return best_model, split, report


# ----------------------------------------------------------------------------------------
# 6. Scoring
# ----------------------------------------------------------------------------------------
def score_employees(model: SurvivalAttritionModel, frame: pd.DataFrame, split: pd.Series) -> pd.DataFrame:
    """Probabilities for the next 6/12/24/36 months, expected exit month (tenure), risk score and tier."""
    n_p = (MEDIAN_SEARCH_MONTHS - SCORING_MONTH) // STEP
    S = model.survival_curves(frame, n_p)
    out = pd.DataFrame({"employee_key": frame["employee_key"].values, "employee_id": frame["employee_id"].values})
    for H in HORIZONS:
        out[f"prob_leave_{H}m"] = np.round(model.risk_by_month(S, H), 4)
    out["expected_exit_month"] = np.round(model.expected_exit_month(S), 1)
    out["predicted_attrition_prob"] = out["prob_leave_12m"]
    out["predicted_attrition_risk_score"] = np.round(out["prob_leave_12m"] * 100.0, 2)
    out["predicted_risk_tier"] = tier_from_probability(out["prob_leave_12m"].to_numpy())
    out["actual_status"] = np.where(frame["target_attrition"].values == 1, "Terminated", "Active")
    known, y = _known_outcome(frame, 12)
    out["observed_outcome_12m"] = np.where(~known, "Unknown", np.where(y == 1, "Left", "Stayed"))
    out["data_split"] = split.reindex(frame["employee_key"].values).values
    out["scoring_month"] = SCORING_MONTH
    return out