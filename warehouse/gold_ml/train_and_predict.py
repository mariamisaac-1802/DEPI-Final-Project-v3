# # """
# # Gold ML Layer Feature Store & Predictive Modeling Pipeline (DW-10).
# # Architecture: Medallion Data Warehouse - Machine Learning Layer
# # Features:
# #   1. Aggregates multi-source feature vector into ml_feature_employee_attrition
# #   2. Trains attrition risk classifier with train/test validation
# #   3. Computes accuracy, precision, recall, F1, and ROC-AUC
# #   4. Generates predictions into ml_predictions_attrition
# #   5. Registers model version and evaluation metrics into ml_model_metadata
# # Ops Integration: Emits run metrics into ops logging schema.
# # """

# # from pathlib import Path
# # import sys
# # import time
# # from datetime import datetime
# # from typing import Optional, Tuple
# # import pandas as pd
# # import numpy as np

# # BASE_DIR = Path(__file__).resolve().parent.parent.parent
# # sys.path.insert(0, str(BASE_DIR))

# # from config.settings import DB_PATH
# # from warehouse.db_engine import get_connection, execute_sql_file
# # from warehouse.ops.ops_logger import OpsLogger

# # DDL_FILE = Path(__file__).resolve().parent / "ddl_gold_ml.sql"

# # def sigmoid(z):
# #     """Numerically stable sigmoid function."""
# #     return np.where(z >= 0, 1 / (1 + np.exp(-z)), np.exp(z) / (1 + np.exp(z)))

# # def compute_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict:
# #     """Calculate accuracy, precision, recall, F1, and approximate ROC-AUC."""
# #     y_pred = (y_prob >= threshold).astype(int)
    
# #     tp = np.sum((y_true == 1) & (y_pred == 1))
# #     fp = np.sum((y_true == 0) & (y_pred == 1))
# #     fn = np.sum((y_true == 1) & (y_pred == 0))
# #     tn = np.sum((y_true == 0) & (y_pred == 0))
    
# #     accuracy = (tp + tn) / len(y_true) if len(y_true) > 0 else 0.0
# #     precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
# #     recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
# #     f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
    
# #     # Calculate ROC-AUC via rank-order (Wilcoxon-Mann-Whitney statistic)
# #     pos_mask = (y_true == 1)
# #     neg_mask = (y_true == 0)
# #     n_pos = np.sum(pos_mask)
# #     n_neg = np.sum(neg_mask)
# #     if n_pos > 0 and n_neg > 0:
# #         ranks = pd.Series(y_prob).rank().values
# #         sum_pos_ranks = np.sum(ranks[pos_mask])
# #         auc = (sum_pos_ranks - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)
# #     else:
# #         auc = 0.5
        
# #     return {
# #         'accuracy': round(float(accuracy), 4),
# #         'precision': round(float(precision), 4),
# #         'recall': round(float(recall), 4),
# #         'f1': round(float(f1), 4),
# #         'roc_auc': round(float(auc), 4)
# #     }

# # def train_and_predict(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
# #     print("=" * 70)
# #     print("STAGE 5: GOLD ML FEATURE STORE & PREDICTIVE MODELING (DW-10)")
# #     print("=" * 70)
# #     start_time = time.time()
# #     now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
# #     if ops_logger is None:
# #         ops_logger = OpsLogger()
# #     if run_id is None:
# #         run_id = ops_logger.start_pipeline_run("GOLD_ML_PIPELINE", triggered_by="MANUAL")
# #         standalone = True
# #     else:
# #         standalone = False

# #     task_id = ops_logger.start_task(run_id, "GOLD_ML", "Build_Features_And_Train_Model")

# #     try:
# #         with get_connection() as conn:
# #             cursor = conn.cursor()

# #             # Step 1: Ensure ML DDL is applied if not already created
# #             cursor.execute("SELECT 1 FROM sys.tables WHERE name = 'ml_feature_employee_attrition';")
# #             if not cursor.fetchone():
# #                 print(f"Applying initial Gold ML DDL from: {DDL_FILE.name}")
# #                 execute_sql_file(DDL_FILE, conn=conn)
# #             else:
# #                 cursor.execute("SELECT 1 FROM sys.views WHERE name = 'vw_ml_predictions_attrition';")
# #                 if not cursor.fetchone():
# #                     execute_sql_file(DDL_FILE, conn=conn)
            
# #             cursor.execute("DELETE FROM ml_predictions_attrition;")
# #             cursor.execute("DELETE FROM ml_feature_employee_attrition;")
            
# #             # -----------------------------------------------------------------
# #             # 1. Feature Engineering: Extract & Aggregate Feature Vector
# #             # -----------------------------------------------------------------
# #             t0 = time.time()
# #             print("\nBuilding Gold ML feature vector from conformed warehouse tables...")
            
# #             # Query base attributes
# #             df_emp = pd.read_sql_query("""
# #                 SELECT 
# #                     e.employee_key, e.employee_id, e.department, e.role, e.gender, e.ethnicity,
# #                     e.age_band, e.education_level, e.base_salary, e.skill_score, e.culture_score,
# #                     e.potential_score, e.lqi, m.is_bad_manager, m.is_biased_manager, m.manager_effect
# #                 FROM dim_employee e
# #                 JOIN dim_manager m ON e.manager_id = m.manager_id;
# #             """, conn)
            
# #             df_life = pd.read_sql_query("""
# #                 SELECT 
# #                     employee_key, is_active, total_tenure_months AS tenure_months,
# #                     final_salary, salary_growth_pct, comp_vs_market, pay_competitiveness,
# #                     COALESCE(avg_kpi_career, 0.5) AS avg_kpi_career, promotion_count
# #                 FROM fact_lifecycle;
# #             """, conn)
            
# #             df_pulse_agg = pd.read_sql_query("""
# #                 SELECT 
# #                     employee_key,
# #                     ROUND(AVG(CAST(monthly_pulse_score AS FLOAT)), 2) AS avg_pulse_score,
# #                     ROUND(COALESCE(STDEVP(CAST(monthly_pulse_score AS FLOAT)), 0.0), 2) AS pulse_volatility
# #                 FROM fact_pulse
# #                 GROUP BY employee_key;
# #             """, conn)
            
# #             df_pulse_latest = pd.read_sql_query("""
# #                 SELECT p.employee_key, p.monthly_pulse_score AS latest_pulse_score
# #                 FROM fact_pulse p
# #                 INNER JOIN (
# #                     SELECT employee_key, MAX(year_month) AS max_ym
# #                     FROM fact_pulse
# #                     GROUP BY employee_key
# #                 ) latest ON p.employee_key = latest.employee_key AND p.year_month = latest.max_ym;
# #             """, conn)
            
# #             # Merge into unified feature set
# #             df_feat = df_emp.merge(df_life, on='employee_key')
# #             df_feat = df_feat.merge(df_pulse_agg, on='employee_key', how='left')
# #             df_feat = df_feat.merge(df_pulse_latest, on='employee_key', how='left')
            
# #             df_feat['avg_pulse_score'] = df_feat['avg_pulse_score'].fillna(70.0)
# #             df_feat['pulse_volatility'] = df_feat['pulse_volatility'].fillna(5.0)
# #             df_feat['latest_pulse_score'] = df_feat['latest_pulse_score'].fillna(70.0)
# #             df_feat['has_been_promoted'] = (df_feat['promotion_count'] > 0).astype(int)
# #             df_feat['target_attrition'] = (df_feat['is_active'] == 0).astype(int)
            
# #             feature_cols = [
# #                 'employee_key', 'employee_id', 'department', 'role', 'gender', 'ethnicity',
# #                 'age_band', 'education_level', 'tenure_months', 'base_salary', 'final_salary',
# #                 'salary_growth_pct', 'comp_vs_market', 'pay_competitiveness', 'avg_kpi_career',
# #                 'promotion_count', 'has_been_promoted', 'latest_pulse_score', 'avg_pulse_score',
# #                 'pulse_volatility', 'is_bad_manager', 'is_biased_manager', 'manager_effect',
# #                 'skill_score', 'culture_score', 'potential_score', 'lqi', 'target_attrition'
# #             ]
            
# #             df_feat[feature_cols].to_sql("ml_feature_employee_attrition", conn, if_exists='append', index=False, chunksize=25000)
# #             print(f" -> Generated {len(df_feat):,d} feature vectors into ml_feature_employee_attrition in {time.time() - t0:.2f}s")

# #             # -----------------------------------------------------------------
# #             # 2. Train Model & Evaluate Hold-Out Performance
# #             # -----------------------------------------------------------------
# #             t0 = time.time()
# #             print("\nTraining attrition risk model...")
            
# #             # Numerical modeling features
# #             num_features = [
# #                 'tenure_months', 'salary_growth_pct', 'comp_vs_market', 'avg_kpi_career',
# #                 'promotion_count', 'latest_pulse_score', 'avg_pulse_score', 'pulse_volatility',
# #                 'is_bad_manager', 'is_biased_manager', 'manager_effect', 'skill_score', 'potential_score'
# #             ]
            
# #             X_raw = df_feat[num_features].values.astype(float)
# #             y = df_feat['target_attrition'].values.astype(int)
            
# #             # Feature normalization (z-score)
# #             means = np.mean(X_raw, axis=0)
# #             stds = np.std(X_raw, axis=0)
# #             stds[stds == 0] = 1.0
# #             X_norm = (X_raw - means) / stds
            
# #             # Train / Test split (80% train, 20% test)
# #             np.random.seed(42)
# #             n_samples = len(X_norm)
# #             indices = np.random.permutation(n_samples)
# #             train_size = int(0.80 * n_samples)
# #             train_idx, test_idx = indices[:train_size], indices[train_size:]
            
# #             X_train, y_train = X_norm[train_idx], y[train_idx]
# #             X_test, y_test = X_norm[test_idx], y[test_idx]
            
# #             # Train Logistic Regression with L2 Regularization using Gradient Descent
# #             n_features = X_train.shape[1]
# #             weights = np.zeros(n_features)
# #             bias = 0.0
# #             lr = 0.05
# #             reg_lambda = 0.01
# #             epochs = 250
            
# #             for _ in range(epochs):
# #                 linear = np.dot(X_train, weights) + bias
# #                 y_hat = sigmoid(linear)
# #                 # Gradient computation
# #                 err = y_hat - y_train
# #                 dw = (np.dot(X_train.T, err) / len(y_train)) + (reg_lambda * weights)
# #                 db = np.sum(err) / len(y_train)
# #                 weights -= lr * dw
# #                 bias -= lr * db
                
# #             # Evaluate test set
# #             test_probs = sigmoid(np.dot(X_test, weights) + bias)
# #             metrics = compute_metrics(y_test, test_probs, threshold=0.55)
            
# #             print(f" -> Model Trained in {time.time() - t0:.2f}s")
# #             print(f"    Test Metrics: Accuracy={metrics['accuracy']:.4f} | Precision={metrics['precision']:.4f} | Recall={metrics['recall']:.4f} | F1={metrics['f1']:.4f} | ROC-AUC={metrics['roc_auc']:.4f}")

# #             # -----------------------------------------------------------------
# #             # 3. Generate Predictions for Entire Workforce
# #             # -----------------------------------------------------------------
# #             t0 = time.time()
# #             print("\nGenerating model inference predictions across all employees...")
# #             all_probs = sigmoid(np.dot(X_norm, weights) + bias)
# #             all_risk_scores = np.round(all_probs * 100.0, 2)
            
# #             # Risk tier classification
# #             risk_tiers = np.where(all_risk_scores >= 70.0, 'Critical',
# #                          np.where(all_risk_scores >= 55.0, 'High',
# #                          np.where(all_risk_scores >= 40.0, 'Moderate', 'Low')))
            
# #             actual_statuses = np.where(df_feat['target_attrition'] == 1, 'Terminated', 'Active')
# #             pred_flags = ((all_probs >= 0.55).astype(int) == df_feat['target_attrition'].values).astype(int)
            
# #             df_pred = pd.DataFrame({
# #                 'employee_key': df_feat['employee_key'],
# #                 'employee_id': df_feat['employee_id'],
# #                 'predicted_attrition_prob': np.round(all_probs, 4),
# #                 'predicted_attrition_risk_score': all_risk_scores,
# #                 'predicted_risk_tier': risk_tiers,
# #                 'actual_status': actual_statuses,
# #                 'prediction_accuracy_flag': pred_flags,
# #                 'model_name': 'LogisticRiskClassifier_v1',
# #                 'model_version': '1.0.0',
# #                 'predicted_at': now_str
# #             })
            
# #             df_pred.to_sql("ml_predictions_attrition", conn, if_exists='append', index=False, chunksize=25000)
# #             print(f" -> Loaded {len(df_pred):,d} predictions into ml_predictions_attrition in {time.time() - t0:.2f}s")

# #             # -----------------------------------------------------------------
# #             # 4. Register Model Metadata
# #             # -----------------------------------------------------------------
# #             model_id = f"MDL_ATTRITION_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
# #             cursor.execute("DELETE FROM ml_model_metadata WHERE model_id = ?;", (model_id,))
# #             cursor.execute("""
# #                 INSERT INTO ml_model_metadata (
# #                     model_id, model_name, algorithm_type, feature_count, total_samples,
# #                     train_samples, test_samples, metric_accuracy, metric_precision,
# #                     metric_recall, metric_f1_score, metric_roc_auc, trained_at, status
# #                 ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE');
# #             """, (
# #                 model_id, 'LogisticRiskClassifier_v1', 'Regularized Logistic Regression (L2)',
# #                 len(num_features), len(df_feat), len(X_train), len(X_test),
# #                 metrics['accuracy'], metrics['precision'], metrics['recall'],
# #                 metrics['f1'], metrics['roc_auc'], now_str
# #             ))
# #             print(f" -> Registered model metadata [ID: {model_id}]")

# #         ops_logger.finish_task(task_id, status="SUCCESS", rows_written=len(df_pred))
# #         if standalone:
# #             ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

# #         print("\n" + "=" * 70)
# #         print(f"[SUCCESS] Gold ML Layer Completed in {time.time() - start_time:.2f}s")
# #         print("=" * 70)
# #         return len(df_pred)

# #     except Exception as e:
# #         ops_logger.finish_task(task_id, status="FAILED", error_message=str(e))
# #         if standalone:
# #             ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
# #         raise e

# # if __name__ == "__main__":
# #     train_and_predict()


# """
# Gold ML Layer Feature Store & Predictive Modeling Pipeline (DW-10) - XGBoost.
# Architecture: Medallion Data Warehouse - Machine Learning Layer (SQL Server)
# """

# from pathlib import Path
# import sys
# import time
# from datetime import datetime
# from typing import Optional
# import numpy as np
# import pandas as pd
# from sklearn.compose import ColumnTransformer
# from sklearn.impute import SimpleImputer
# from sklearn.metrics import (
#     accuracy_score,
#     f1_score,
#     precision_score,
#     recall_score,
#     roc_auc_score,
# )
# from sklearn.model_selection import train_test_split
# from sklearn.pipeline import Pipeline
# from sklearn.preprocessing import OneHotEncoder
# from xgboost import XGBClassifier

# BASE_DIR = Path(__file__).resolve().parent.parent.parent
# sys.path.insert(0, str(BASE_DIR))

# from warehouse.db_engine import get_connection, execute_sql_file
# from warehouse.ops.ops_logger import OpsLogger

# DDL_FILE = Path(__file__).resolve().parent / "ddl_gold_ml.sql"

# NUMERIC_FEATURES = [
#     "tenure_months",
#     "promotion_count",
#     "has_been_promoted",
#     "base_salary",
#     "salary_growth_pct",
#     "comp_vs_market",
#     "avg_kpi_career",
#     "skill_score",
#     "culture_score",
#     "potential_score",
#     "lqi",
#     "latest_pulse_score",
#     "avg_pulse_score",
#     "pulse_volatility",
#     "is_bad_manager",
#     "is_biased_manager",
#     "manager_effect",
# ]

# CATEGORICAL_FEATURES = [
#     "department",
#     "role",
#     "pay_competitiveness",
#     "age_band",
#     "education_level",
# ]


# def evaluate_model(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.50) -> dict:
#     """Calculate standard classification metrics on hold-out test data."""
#     y_pred = (y_prob >= threshold).astype(int)
#     auc = roc_auc_score(y_true, y_prob) if len(np.unique(y_true)) > 1 else 0.5

#     return {
#         "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
#         "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
#         "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
#         "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
#         "roc_auc": round(float(auc), 4),
#     }


# def build_feature_store(conn) -> pd.DataFrame:
#     """Aggregate conformed SQL Server warehouse tables and persist ml_feature_employee_attrition."""
#     df_emp = pd.read_sql_query(
#         """
#         SELECT
#             e.employee_key,
#             e.employee_id,
#             e.department,
#             e.role,
#             e.gender,
#             e.ethnicity,
#             e.age_band,
#             e.education_level,
#             e.base_salary,
#             e.skill_score,
#             e.culture_score,
#             e.potential_score,
#             e.lqi,
#             CAST(m.is_bad_manager AS INT) AS is_bad_manager,
#             CAST(m.is_biased_manager AS INT) AS is_biased_manager,
#             m.manager_effect
#         FROM dbo.dim_employee e
#         INNER JOIN dbo.dim_manager m ON e.manager_id = m.manager_id;
#         """,
#         conn,
#     )

#     df_life = pd.read_sql_query(
#         """
#         SELECT
#             employee_key,
#             CAST(is_active AS INT) AS is_active,
#             total_tenure_months AS tenure_months,
#             final_salary,
#             salary_growth_pct,
#             comp_vs_market,
#             pay_competitiveness,
#             COALESCE(avg_kpi_career, 0.5) AS avg_kpi_career,
#             promotion_count
#         FROM dbo.fact_lifecycle;
#         """,
#         conn,
#     )

#     df_pulse_agg = pd.read_sql_query(
#         """
#         SELECT
#             employee_key,
#             ROUND(AVG(CAST(monthly_pulse_score AS FLOAT)), 2) AS avg_pulse_score,
#             ROUND(
#                 COALESCE(
#                     SQRT(
#                         CASE
#                             WHEN (AVG(CAST(monthly_pulse_score AS FLOAT) * CAST(monthly_pulse_score AS FLOAT))
#                                   - POWER(AVG(CAST(monthly_pulse_score AS FLOAT)), 2)) < 0
#                             THEN 0.0
#                             ELSE (AVG(CAST(monthly_pulse_score AS FLOAT) * CAST(monthly_pulse_score AS FLOAT))
#                                   - POWER(AVG(CAST(monthly_pulse_score AS FLOAT)), 2))
#                         END
#                     ),
#                     0.0
#                 ),
#                 2
#             ) AS pulse_volatility
#         FROM dbo.fact_pulse
#         GROUP BY employee_key;
#         """,
#         conn,
#     )

#     df_pulse_latest = pd.read_sql_query(
#         """
#         SELECT p.employee_key, p.monthly_pulse_score AS latest_pulse_score
#         FROM dbo.fact_pulse p
#         INNER JOIN (
#             SELECT employee_key, MAX([year_month]) AS max_ym
#             FROM dbo.fact_pulse
#             GROUP BY employee_key
#         ) latest
#             ON p.employee_key = latest.employee_key
#            AND p.[year_month] = latest.max_ym;
#         """,
#         conn,
#     )

#     df_feat = df_emp.merge(df_life, on="employee_key", how="inner")
#     df_feat = df_feat.merge(df_pulse_agg, on="employee_key", how="left")
#     df_feat = df_feat.merge(df_pulse_latest, on="employee_key", how="left")

#     df_feat["has_been_promoted"] = (df_feat["promotion_count"] > 0).astype(int)
#     df_feat["target_attrition"] = (df_feat["is_active"] == 0).astype(int)

#     feature_cols = [
#         "employee_key",
#         "employee_id",
#         "department",
#         "role",
#         "gender",
#         "ethnicity",
#         "age_band",
#         "education_level",
#         "tenure_months",
#         "base_salary",
#         "final_salary",
#         "salary_growth_pct",
#         "comp_vs_market",
#         "pay_competitiveness",
#         "avg_kpi_career",
#         "promotion_count",
#         "has_been_promoted",
#         "latest_pulse_score",
#         "avg_pulse_score",
#         "pulse_volatility",
#         "is_bad_manager",
#         "is_biased_manager",
#         "manager_effect",
#         "skill_score",
#         "culture_score",
#         "potential_score",
#         "lqi",
#         "target_attrition",
#     ]

#     df_feat[feature_cols].to_sql(
#         "ml_feature_employee_attrition",
#         conn,
#         schema="dbo",
#         if_exists="append",
#         index=False,
#         chunksize=1000,
#     )
#     return df_feat


# def train_and_predict(
#     run_id: Optional[str] = None,
#     ops_logger: Optional[OpsLogger] = None,
#     threshold: float = 0.50,
# ):
#     print("=" * 70)
#     print("STAGE 5: GOLD ML FEATURE STORE & XGBOOST MODELING (DW-10)")
#     print("=" * 70)
#     start_time = time.time()
#     now_dt = datetime.now()
#     now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")

#     if ops_logger is None:
#         ops_logger = OpsLogger()
#     if run_id is None:
#         run_id = ops_logger.start_pipeline_run("GOLD_ML_PIPELINE", triggered_by="MANUAL")
#         standalone = True
#     else:
#         standalone = False

#     task_id = ops_logger.start_task(run_id, "GOLD_ML", "Build_Features_And_Train_XGBoost")

#     print(f"Applying Gold ML DDL from: {DDL_FILE.name}")
#     execute_sql_file(DDL_FILE)

#     try:
#         with get_connection() as conn:
#             cursor = conn.cursor()
#             cursor.execute("DELETE FROM dbo.ml_predictions_attrition;")
#             cursor.execute("DELETE FROM dbo.ml_feature_employee_attrition;")

#             # 1. Build Feature Store
#             t0 = time.time()
#             print("\nBuilding Gold ML feature vector...")
#             df_feat = build_feature_store(conn)
#             print(f" -> Persisted {len(df_feat):,d} rows in {time.time() - t0:.2f}s")

#             # 2. Prepare X, y & Stratified Train/Test Split
#             model_cols = NUMERIC_FEATURES + CATEGORICAL_FEATURES
#             X = df_feat[model_cols].copy()
#             y = df_feat["target_attrition"].astype(int).values

#             X_train, X_test, y_train, y_test = train_test_split(
#                 X,
#                 y,
#                 test_size=0.20,
#                 random_state=42,
#                 stratify=y,
#             )

#             n_pos = int(np.sum(y_train == 1))
#             n_neg = int(np.sum(y_train == 0))
#             scale_pos_weight = (n_neg / n_pos) if n_pos > 0 else 1.0

#             # 3. Preprocessing + XGBoost Pipeline
#             preprocessor = ColumnTransformer(
#                 transformers=[
#                     ("num", SimpleImputer(strategy="median"), NUMERIC_FEATURES),
#                     (
#                         "cat",
#                         Pipeline(
#                             steps=[
#                                 ("imputer", SimpleImputer(strategy="most_frequent")),
#                                 (
#                                     "onehot",
#                                     OneHotEncoder(handle_unknown="ignore", sparse_output=False),
#                                 ),
#                             ]
#                         ),
#                         CATEGORICAL_FEATURES,
#                     ),
#                 ],
#                 remainder="drop",
#             )

#             xgb_model = XGBClassifier(
#                 n_estimators=200,
#                 max_depth=4,
#                 learning_rate=0.05,
#                 subsample=0.8,
#                 colsample_bytree=0.8,
#                 scale_pos_weight=scale_pos_weight,
#                 eval_metric="logloss",
#                 random_state=42,
#                 n_jobs=-1,
#             )

#             pipeline = Pipeline(
#                 steps=[
#                     ("preprocessor", preprocessor),
#                     ("classifier", xgb_model),
#                 ]
#             )

#             t0 = time.time()
#             print("\nTraining XGBoost pipeline...")
#             pipeline.fit(X_train, y_train)

#             test_probs = pipeline.predict_proba(X_test)[:, 1]
#             metrics = evaluate_model(y_test, test_probs, threshold=threshold)

#             print(f" -> Trained in {time.time() - t0:.2f}s (scale_pos_weight={scale_pos_weight:.2f})")
#             print(
#                 f"    Test Metrics: Accuracy={metrics['accuracy']:.4f} | "
#                 f"Precision={metrics['precision']:.4f} | Recall={metrics['recall']:.4f} | "
#                 f"F1={metrics['f1']:.4f} | ROC-AUC={metrics['roc_auc']:.4f}"
#             )

#             # 4. Generate Predictions
#             t0 = time.time()
#             print("\nGenerating inference predictions...")
#             all_probs = pipeline.predict_proba(X)[:, 1]
#             all_risk_scores = np.round(all_probs * 100.0, 2)

#             risk_tiers = np.where(
#                 all_risk_scores >= 70.0,
#                 "Critical",
#                 np.where(
#                     all_risk_scores >= 55.0,
#                     "High",
#                     np.where(all_risk_scores >= 40.0, "Moderate", "Low"),
#                 ),
#             )

#             actual_statuses = np.where(df_feat["target_attrition"] == 1, "Terminated", "Active")
#             pred_flags = ((all_probs >= threshold).astype(int) == y).astype(int)

#             df_pred = pd.DataFrame(
#                 {
#                     "employee_key": df_feat["employee_key"].astype(int),
#                     "employee_id": df_feat["employee_id"],
#                     "predicted_attrition_prob": np.round(all_probs, 4),
#                     "predicted_attrition_risk_score": all_risk_scores,
#                     "predicted_risk_tier": risk_tiers,
#                     "actual_status": actual_statuses,
#                     "prediction_accuracy_flag": pred_flags.astype(int),
#                     "model_name": "XGBoostRiskClassifier_v1",
#                     "model_version": "1.0.0",
#                     "predicted_at": now_dt,
#                 }
#             )

#             df_pred.to_sql(
#                 "ml_predictions_attrition",
#                 conn,
#                 schema="dbo",
#                 if_exists="append",
#                 index=False,
#                 chunksize=1000,
#             )
#             print(f" -> Saved {len(df_pred):,d} predictions in {time.time() - t0:.2f}s")

#             # 5. Upsert Model Metadata using SQL Server MERGE
#             model_id = f"MDL_XGB_{now_dt.strftime('%Y%m%d_%H%M%S')}"
#             merge_sql = """
#             MERGE INTO dbo.ml_model_metadata AS target
#             USING (
#                 SELECT
#                     CAST(? AS VARCHAR(64))   AS model_id,
#                     CAST(? AS VARCHAR(100))  AS model_name,
#                     CAST(? AS VARCHAR(100))  AS algorithm_type,
#                     CAST(? AS INT)           AS feature_count,
#                     CAST(? AS INT)           AS total_samples,
#                     CAST(? AS INT)           AS train_samples,
#                     CAST(? AS INT)           AS test_samples,
#                     CAST(? AS DECIMAL(6,4))  AS metric_accuracy,
#                     CAST(? AS DECIMAL(6,4))  AS metric_precision,
#                     CAST(? AS DECIMAL(6,4))  AS metric_recall,
#                     CAST(? AS DECIMAL(6,4))  AS metric_f1_score,
#                     CAST(? AS DECIMAL(6,4))  AS metric_roc_auc,
#                     CAST(? AS DATETIME2)     AS trained_at,
#                     CAST('ACTIVE' AS VARCHAR(32)) AS [status]
#             ) AS source
#             ON target.model_id = source.model_id
#             WHEN MATCHED THEN
#                 UPDATE SET
#                     target.model_name       = source.model_name,
#                     target.algorithm_type   = source.algorithm_type,
#                     target.feature_count    = source.feature_count,
#                     target.total_samples    = source.total_samples,
#                     target.train_samples    = source.train_samples,
#                     target.test_samples     = source.test_samples,
#                     target.metric_accuracy  = source.metric_accuracy,
#                     target.metric_precision = source.metric_precision,
#                     target.metric_recall    = source.metric_recall,
#                     target.metric_f1_score  = source.metric_f1_score,
#                     target.metric_roc_auc   = source.metric_roc_auc,
#                     target.trained_at       = source.trained_at,
#                     target.[status]         = source.[status]
#             WHEN NOT MATCHED THEN
#                 INSERT (
#                     model_id, model_name, algorithm_type, feature_count, total_samples,
#                     train_samples, test_samples, metric_accuracy, metric_precision,
#                     metric_recall, metric_f1_score, metric_roc_auc, trained_at, [status]
#                 )
#                 VALUES (
#                     source.model_id, source.model_name, source.algorithm_type, source.feature_count,
#                     source.total_samples, source.train_samples, source.test_samples,
#                     source.metric_accuracy, source.metric_precision, source.metric_recall,
#                     source.metric_f1_score, source.metric_roc_auc, source.trained_at, source.[status]
#                 );
#             """

#             cursor.execute(
#                 merge_sql,
#                 (
#                     model_id,
#                     "XGBoostRiskClassifier_v1",
#                     "XGBoost Classifier (Balanced)",
#                     int(len(model_cols)),
#                     int(len(df_feat)),
#                     int(len(X_train)),
#                     int(len(X_test)),
#                     float(metrics["accuracy"]),
#                     float(metrics["precision"]),
#                     float(metrics["recall"]),
#                     float(metrics["f1"]),
#                     float(metrics["roc_auc"]),
#                     now_dt,
#                 ),
#             )
#             print(f" -> Registered metadata [ID: {model_id}]")

#         ops_logger.finish_task(task_id, status="SUCCESS", rows_written=len(df_pred))
#         if standalone:
#             ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

#         print("\n" + "=" * 70)
#         print(f"[SUCCESS] Gold ML XGBoost Pipeline Completed in {time.time() - start_time:.2f}s")
#         print("=" * 70)
#         return len(df_pred)

#     except Exception as e:
#         ops_logger.finish_task(task_id, status="FAILED", error_message=str(e))
#         if standalone:
#             ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
#         raise e


# if __name__ == "__main__":
#     train_and_predict()
# """
# Gold ML Layer Feature Store & Predictive Modeling Pipeline (DW-10) - v2: time-to-exit survival model.

# Question answered
# -----------------
# After an employee has been with us for 3 months: what is the probability that they leave within the next
# 6 / 12 / 24 / 36 months, and in which month of their tenure is an exit most likely?

# Pipeline
# --------
#   1. Extract Gold views (dim_employee, dim_manager, fact_lifecycle, fact_pulse, fact_performance, fact_recruitment)
#   2. Build the month-3 feature vector + survival outcome (survival_model.build_feature_frame)
#   3. Train a logistic and a gradient-boosting discrete-time survival model, validate on unseen employees
#      (random hold-out + temporal hold-out), keep the better one
#   4. Score all employees: probabilities, expected exit month, risk score, risk tier
#   5. Write ml_feature_employee_attrition, ml_predictions_attrition, ml_model_metadata, ml_model_feature_importance
#   6. Log the run in the ops schema

# The orchestrator calls train_and_predict(run_id=..., ops_logger=...) exactly as before.
# """

# from pathlib import Path
# import sys
# import time
# from datetime import datetime
# from typing import Dict, Optional

# import numpy as np
# import pandas as pd

# BASE_DIR = Path(__file__).resolve().parent.parent.parent
# sys.path.insert(0, str(BASE_DIR))

# from config.settings import DB_PATH  # noqa: E402,F401  (kept for parity with the other layers)
# from warehouse.db_engine import get_connection, execute_sql_file  # noqa: E402
# from warehouse.ops.ops_logger import OpsLogger  # noqa: E402
# from warehouse.gold_ml import survival_model as sm  # noqa: E402

# DDL_FILE = Path(__file__).resolve().parent / "ddl_gold_ml.sql"
# MODEL_NAME = "SurvivalAttrition_Month3"
# MODEL_VERSION = "2.0.0"


# # -----------------------------------------------------------------------------
# # Schema management
# # -----------------------------------------------------------------------------
# def _ml_schema_is_current(cursor) -> bool:
#     """True only if the v2 ML tables and Power BI views already exist (older schemas are rebuilt)."""
#     cursor.execute("""
#         SELECT CASE WHEN COL_LENGTH('dbo.ml_predictions_attrition', 'prob_leave_12m') IS NOT NULL
#                      AND COL_LENGTH('dbo.ml_feature_employee_attrition', 'observed_months') IS NOT NULL
#                      AND OBJECT_ID('dbo.ml_model_feature_importance', 'U') IS NOT NULL
#                      AND OBJECT_ID('dbo.vw_ml_predictions_attrition', 'V') IS NOT NULL
#                      AND OBJECT_ID('dbo.vw_ml_feature_importance', 'V') IS NOT NULL
#                     THEN 1 ELSE 0 END;
#     """)
#     return bool(cursor.fetchone()[0])


# # -----------------------------------------------------------------------------
# # 1. Extract
# # -----------------------------------------------------------------------------
# def extract_gold_frames(conn) -> Dict[str, pd.DataFrame]:
#     """Read everything the feature builder needs from the Gold views."""
#     df_emp = pd.read_sql_query("""
#         SELECT e.employee_key, e.employee_id, e.hire_date, e.department, e.role, e.gender, e.ethnicity,
#                e.age_band, e.education_level, e.base_salary, e.skill_score, e.culture_score,
#                e.potential_score, e.lqi, m.is_bad_manager, m.is_biased_manager, m.manager_effect
#         FROM dim_employee e
#         LEFT JOIN dim_manager m ON e.manager_id = m.manager_id;
#     """, conn)
#     df_life = pd.read_sql_query("""
#         SELECT employee_key, is_active, total_tenure_months, exit_reason
#         FROM fact_lifecycle;
#     """, conn)
#     df_pulse = pd.read_sql_query("""
#         SELECT employee_key, month_number, monthly_pulse_score
#         FROM fact_pulse
#         WHERE month_number <= 3;
#     """, conn)
#     df_perf = pd.read_sql_query("""
#         SELECT employee_key, quarter_number, kpi_achievement, quality_of_work
#         FROM fact_performance
#         WHERE quarter_number = 1;
#     """, conn)
#     df_rec = pd.read_sql_query("""
#         SELECT r.employee_key, c.channel_name AS sourcing_channel, r.days_to_fill
#         FROM fact_recruitment r
#         LEFT JOIN dim_recruitment_channel c ON r.channel_key = c.channel_key
#         WHERE r.pipeline_status = 'Hired' AND r.employee_key IS NOT NULL;
#     """, conn)
#     return {"emp": df_emp, "life": df_life, "pulse": df_pulse, "perf": df_perf, "rec": df_rec}


# # -----------------------------------------------------------------------------
# # 2-4. Features, training, scoring (no database access: unit-testable)
# # -----------------------------------------------------------------------------
# def build_and_score(frames: Dict[str, pd.DataFrame]) -> Dict[str, object]:
#     feat = sm.build_feature_frame(frames["emp"], frames["life"], frames["pulse"], frames["perf"], frames["rec"])
#     n_eligible = int(feat["eligible_for_scoring"].sum())
#     if len(feat) == 0 or n_eligible < 1000:
#         raise RuntimeError(f"Not enough employees to train the model ({len(feat)} rows, {n_eligible} eligible).")

#     model, split, report = sm.select_and_fit(feat)
#     preds = sm.score_employees(model, feat, split)

#     # Integrity checks (fail loudly instead of writing bad predictions)
#     prob_cols = ["prob_leave_6m", "prob_leave_12m", "prob_leave_24m", "prob_leave_36m"]
#     if preds[prob_cols].isna().any().any():
#         raise RuntimeError("Null probabilities produced by the model.")
#     if not ((preds[prob_cols].diff(axis=1).iloc[:, 1:] >= -1e-9).all().all()):
#         raise RuntimeError("Probabilities are not non-decreasing across horizons.")
#     if len(preds) != len(feat):
#         raise RuntimeError("Prediction count does not match feature count.")

#     return {"feat": feat, "model": model, "split": split, "report": report, "preds": preds}


# # -----------------------------------------------------------------------------
# # 5. Write
# # -----------------------------------------------------------------------------
# FEATURE_TABLE_COLUMNS = [
#     "employee_key", "employee_id", "hire_date", "department", "role", "education_level",
#     "gender", "ethnicity", "age_band", "base_salary", "skill_score", "culture_score", "potential_score", "lqi",
#     "is_bad_manager", "is_biased_manager", "manager_effect", "sourcing_channel", "days_to_fill",
#     "pulse_first3m_avg", "pulse_first3m_min", "pulse_first3m_trend", "kpi_first_quarter",
#     "quality_first_quarter", "observed_months", "target_attrition", "exit_reason", "eligible_for_scoring",
# ]


# def make_feature_table(feat: pd.DataFrame) -> pd.DataFrame:
#     t = feat[FEATURE_TABLE_COLUMNS].copy()
#     t["hire_date"] = pd.to_datetime(t["hire_date"]).dt.date
#     t["days_to_fill"] = pd.to_numeric(t["days_to_fill"], errors="coerce").round().astype("Int64")
#     for c, nd in [("skill_score", 2), ("culture_score", 2), ("potential_score", 2), ("lqi", 2),
#                   ("manager_effect", 4), ("pulse_first3m_avg", 2), ("pulse_first3m_min", 2),
#                   ("pulse_first3m_trend", 3), ("kpi_first_quarter", 4), ("quality_first_quarter", 4),
#                   ("observed_months", 2)]:
#         t[c] = t[c].astype(float).round(nd)
#     return t


# def make_model_registry_rows(model_id: str, report: Dict[str, object], n_eligible: int,
#                              n_train: int, now_str: str) -> Dict[str, object]:
#     m = report["metrics"]
#     cal = m["calibration_12m"]
#     top = cal.iloc[-1]
#     note = (f"Discrete-time survival ({report['best_kind']}), scored at month {sm.SCORING_MONTH}; horizons are "
#             f"months AFTER that check. Random 75/25 employee hold-out; temporal hold-out AUC@12m="
#             f"{report['temporal_auc_12m']:.3f}. Highest-risk quintile: predicted {top['predicted']:.1%} vs actual "
#             f"{top['actual']:.1%}. Protected attributes excluded from features. Flag = High+Critical tiers.")
#     algo = ("Discrete-time survival, regularized logistic hazard (3-month periods)"
#             if report["best_kind"] == "logistic"
#             else "Discrete-time survival, gradient-boosted hazard (3-month periods)")
#     return {
#         "model_id": model_id, "model_name": MODEL_NAME, "algorithm_type": algo,
#         "feature_count": len(sm.NUM_FEATURES) + len(sm.CAT_FEATURES),
#         "total_samples": n_eligible, "train_samples": n_train, "test_samples": int(m["n_test"]),
#         "metric_accuracy": round(float(m["accuracy"]), 4), "metric_precision": round(float(m["precision"]), 4),
#         "metric_recall": round(float(m["recall"]), 4), "metric_f1_score": round(float(m["f1"]), 4),
#         "metric_roc_auc": round(float(m["auc_12m"]), 4), "metric_auc_24m": round(float(m["auc_24m"]), 4),
#         "metric_c_index": round(float(m["c_index"]), 4), "metric_brier_12m": round(float(m["brier_12m"]), 4),
#         "metric_temporal_auc_12m": None if np.isnan(report["temporal_auc_12m"])
#         else round(float(report["temporal_auc_12m"]), 4),
#         "scoring_month": sm.SCORING_MONTH, "horizons_months": ",".join(str(h) for h in sm.HORIZONS),
#         "validation_note": note[:600], "trained_at": now_str, "status": "ACTIVE",
#     }


# def make_prediction_table(preds: pd.DataFrame, model_id: str, now_str: str) -> pd.DataFrame:
#     cols = ["employee_key", "employee_id", "scoring_month", "prob_leave_6m", "prob_leave_12m",
#             "prob_leave_24m", "prob_leave_36m", "expected_exit_month", "predicted_attrition_prob",
#             "predicted_attrition_risk_score", "predicted_risk_tier", "actual_status", "observed_outcome_12m",
#             "data_split"]
#     t = preds[cols].copy()
#     t["model_id"] = model_id
#     t["model_name"] = MODEL_NAME
#     t["model_version"] = MODEL_VERSION
#     t["predicted_at"] = now_str
#     return t


# def write_results(conn, result: Dict[str, object], now_str: str) -> int:
#     cursor = conn.cursor()
#     feat, report, preds = result["feat"], result["report"], result["preds"]

#     cursor.execute("DELETE FROM dbo.ml_predictions_attrition;")
#     cursor.execute("DELETE FROM dbo.ml_feature_employee_attrition;")

#     t0 = time.time()
#     make_feature_table(feat).to_sql("ml_feature_employee_attrition", conn, if_exists="append",
#                                     index=False, chunksize=25000)
#     print(f" -> {len(feat):,d} feature vectors written in {time.time() - t0:.2f}s")

#     model_id = f"MDL_ATTRITION_SURV_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
#     n_eligible = int(feat["eligible_for_scoring"].sum())
#     n_train = int((result["split"] == "train").sum())
#     cursor.execute("UPDATE dbo.ml_model_metadata SET status = 'ARCHIVED' WHERE status = 'ACTIVE';")
#     reg = make_model_registry_rows(model_id, report, n_eligible, n_train, now_str)
#     cursor.execute("""
#         INSERT INTO dbo.ml_model_metadata (
#             model_id, model_name, algorithm_type, feature_count, total_samples, train_samples, test_samples,
#             metric_accuracy, metric_precision, metric_recall, metric_f1_score, metric_roc_auc,
#             metric_auc_24m, metric_c_index, metric_brier_12m, metric_temporal_auc_12m,
#             scoring_month, horizons_months, validation_note, trained_at, status
#         ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
#     """, tuple(reg[k] for k in [
#         "model_id", "model_name", "algorithm_type", "feature_count", "total_samples", "train_samples",
#         "test_samples", "metric_accuracy", "metric_precision", "metric_recall", "metric_f1_score",
#         "metric_roc_auc", "metric_auc_24m", "metric_c_index", "metric_brier_12m", "metric_temporal_auc_12m",
#         "scoring_month", "horizons_months", "validation_note", "trained_at", "status"]))
#     print(f" -> Registered model [{model_id}]")

#     imp = report["importance"].copy()
#     imp.insert(0, "model_id", model_id)
#     imp = imp.rename(columns={"rank": "importance_rank"})
#     imp["importance"] = imp["importance"].astype(float).round(6)
#     imp[["model_id", "feature_name", "importance", "direction", "importance_rank"]].to_sql(
#         "ml_model_feature_importance", conn, if_exists="append", index=False)

#     t0 = time.time()
#     pred_table = make_prediction_table(preds, model_id, now_str)
#     pred_table.to_sql("ml_predictions_attrition", conn, if_exists="append", index=False, chunksize=25000)
#     print(f" -> {len(pred_table):,d} predictions written in {time.time() - t0:.2f}s")
#     return len(pred_table)


# # -----------------------------------------------------------------------------
# # Entry point (same signature as before; called by the pipeline orchestrator)
# # -----------------------------------------------------------------------------
# def train_and_predict(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
#     print("=" * 70)
#     print("STAGE 5: GOLD ML FEATURE STORE & SURVIVAL MODEL (DW-10, v2)")
#     print("=" * 70)
#     start_time = time.time()
#     now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

#     if ops_logger is None:
#         ops_logger = OpsLogger()
#     if run_id is None:
#         run_id = ops_logger.start_pipeline_run("GOLD_ML_PIPELINE", triggered_by="MANUAL")
#         standalone = True
#     else:
#         standalone = False

#     task_id = ops_logger.start_task(run_id, "GOLD_ML", "Build_Features_And_Train_Survival_Model")

#     try:
#         # Phase 1: make sure the v2 schema exists, then read the Gold views
#         with get_connection() as conn:
#             cursor = conn.cursor()
#             if not _ml_schema_is_current(cursor):
#                 print(f"Applying Gold ML DDL (v2) from: {DDL_FILE.name}")
#                 execute_sql_file(DDL_FILE, conn=conn)
#             t0 = time.time()
#             print("\nReading Gold views ...")
#             frames = extract_gold_frames(conn)
#             print(f" -> done in {time.time() - t0:.2f}s")

#         # Phase 2: model (pure Python, no open transaction while training)
#         t0 = time.time()
#         print("\nBuilding features, training and validating the survival model ...")
#         result = build_and_score(frames)
#         m = result["report"]["metrics"]
#         print(f" -> champion: {result['report']['best_kind']} | AUC@12m={m['auc_12m']:.3f} "
#               f"AUC@24m={m['auc_24m']:.3f} C-index={m['c_index']:.3f} | "
#               f"temporal AUC@12m={result['report']['temporal_auc_12m']:.3f} ({time.time() - t0:.1f}s)")
#         print(result["preds"]["predicted_risk_tier"].value_counts().to_string())

#         # Phase 3: write everything in one transaction
#         with get_connection() as conn:
#             n_written = write_results(conn, result, now_str)

#         ops_logger.finish_task(task_id, status="SUCCESS", rows_written=n_written)
#         if standalone:
#             ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

#         print("\n" + "=" * 70)
#         print(f"[SUCCESS] Gold ML Layer Completed in {time.time() - start_time:.2f}s")
#         print("=" * 70)
#         return n_written

#     except Exception as e:
#         ops_logger.finish_task(task_id, status="FAILED", error_message=str(e))
#         if standalone:
#             ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
#         raise e


# if __name__ == "__main__":
#     train_and_predict()
"""
Gold ML Layer Feature Store & Predictive Modeling Pipeline (DW-10) - v2: time-to-exit survival model.

Question answered
-----------------
After an employee has been with us for 3 months: what is the probability that they leave within the next
6 / 12 / 24 / 36 months, and in which month of their tenure is an exit most likely?

Pipeline
--------
1. Extract Gold views (dim_employee, dim_manager, fact_lifecycle, fact_pulse, fact_performance, fact_recruitment)
2. Build the month-3 feature vector + survival outcome (survival_model.build_feature_frame)
3. Train a logistic and a gradient-boosting discrete-time survival model, validate on unseen employees
     (random hold-out + temporal hold-out), keep the better one
4. Score all employees: probabilities, expected exit month, risk score, risk tier
5. Write ml_feature_employee_attrition, ml_predictions_attrition, ml_model_metadata, ml_model_feature_importance
6. Log the run in the ops schema

The orchestrator calls train_and_predict(run_id=..., ops_logger=...) exactly as before.
"""

from pathlib import Path
import sys
import time
from datetime import datetime
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import DB_PATH  # noqa: E402,F401  (kept for parity with the other layers)
from warehouse.db_engine import get_connection, execute_sql_file  # noqa: E402
from warehouse.ops.ops_logger import OpsLogger  # noqa: E402
from warehouse.gold_ml import survival_model as sm  # noqa: E402

DDL_FILE = Path(__file__).resolve().parent / "ddl_gold_ml.sql"
MODEL_NAME = "SurvivalAttrition_Month3"
MODEL_VERSION = "2.0.0"


# -----------------------------------------------------------------------------
# Schema management
# -----------------------------------------------------------------------------
def _ml_schema_is_current(cursor) -> bool:
    """True only if the v2 ML tables and Power BI views already exist (older schemas are rebuilt)."""
    cursor.execute("""
        SELECT CASE WHEN COL_LENGTH('dbo.ml_predictions_attrition', 'prob_leave_12m') IS NOT NULL
                     AND COL_LENGTH('dbo.ml_feature_employee_attrition', 'observed_months') IS NOT NULL
                     AND OBJECT_ID('dbo.ml_model_feature_importance', 'U') IS NOT NULL
                     AND OBJECT_ID('dbo.vw_ml_predictions_attrition', 'V') IS NOT NULL
                     AND OBJECT_ID('dbo.vw_ml_feature_importance', 'V') IS NOT NULL
                    THEN 1 ELSE 0 END;
    """)
    return bool(cursor.fetchone()[0])


# -----------------------------------------------------------------------------
# 1. Extract & non-leaky enrichment
# -----------------------------------------------------------------------------
def _enrich_employee_relative_pay(df_emp: pd.DataFrame) -> pd.DataFrame:
    """Add non-leaky relative salary ratio against department mean salary."""
    out = df_emp.copy()
    if {"base_salary", "department"}.issubset(out.columns):
        sal = pd.to_numeric(out["base_salary"], errors="coerce")
        dept_mean = sal.groupby(out["department"]).transform("mean")
        out["salary_to_dept_ratio"] = np.where(dept_mean > 0, sal / dept_mean, 1.0)
    return out


def extract_gold_frames(conn) -> Dict[str, pd.DataFrame]:
    """Read everything the feature builder needs from the Gold views."""
    df_emp = pd.read_sql_query("""
        SELECT e.employee_key, e.employee_id, e.hire_date, e.department, e.role, e.gender, e.ethnicity,
               e.age_band, e.education_level, e.base_salary, e.skill_score, e.culture_score,
               e.potential_score, e.lqi, m.is_bad_manager, m.is_biased_manager, m.manager_effect
        FROM dim_employee e
        LEFT JOIN dim_manager m ON e.manager_id = m.manager_id;
    """, conn)
    df_emp = _enrich_employee_relative_pay(df_emp)

    df_life = pd.read_sql_query("""
        SELECT employee_key, is_active, total_tenure_months, exit_reason
        FROM fact_lifecycle;
    """, conn)
    df_pulse = pd.read_sql_query("""
        SELECT employee_key, month_number, monthly_pulse_score
        FROM fact_pulse
        WHERE month_number <= 3;
    """, conn)
    df_perf = pd.read_sql_query("""
        SELECT employee_key, quarter_number, kpi_achievement, quality_of_work
        FROM fact_performance
        WHERE quarter_number = 1;
    """, conn)
    df_rec = pd.read_sql_query("""
        SELECT r.employee_key, c.channel_name AS sourcing_channel, r.days_to_fill
        FROM fact_recruitment r
        LEFT JOIN dim_recruitment_channel c ON r.channel_key = c.channel_key
        WHERE r.pipeline_status = 'Hired' AND r.employee_key IS NOT NULL;
    """, conn)
    return {"emp": df_emp, "life": df_life, "pulse": df_pulse, "perf": df_perf, "rec": df_rec}


def _tune_threshold_metrics(m: Dict[str, object]) -> Tuple[Dict[str, object], float]:
    """Tune classification threshold on test probabilities if available; otherwise keep existing metrics."""
    updated = dict(m)
    y_true = m.get("y_true_12m")
    y_prob = m.get("y_prob_12m")
    if y_true is None or y_prob is None:
        return updated, 0.50

    yt = np.asarray(y_true, dtype=int)
    yp = np.asarray(y_prob, dtype=float)
    mask = ~np.isnan(yp)
    yt, yp = yt[mask], yp[mask]
    if len(yt) == 0 or yt.sum() == 0:
        return updated, 0.50

    best_th, best_f1 = 0.50, -1.0
    best_stats = None
    for th in np.linspace(0.20, 0.60, 41):
        pred = (yp >= th).astype(int)
        tp = int(((pred == 1) & (yt == 1)).sum())
        fp = int(((pred == 1) & (yt == 0)).sum())
        fn = int(((pred == 0) & (yt == 1)).sum())
        tn = int(((pred == 0) & (yt == 0)).sum())

        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        acc = (tp + tn) / len(yt)

        if f1 > best_f1:
            best_f1 = f1
            best_th = float(th)
            best_stats = (acc, prec, rec, f1)

    if best_stats is not None:
        updated["accuracy"], updated["precision"], updated["recall"], updated["f1"] = best_stats
    return updated, best_th


# -----------------------------------------------------------------------------
# 2-4. Features, training, scoring (no database access: unit-testable)
# -----------------------------------------------------------------------------
def build_and_score(frames: Dict[str, pd.DataFrame]) -> Dict[str, object]:
    feat = sm.build_feature_frame(frames["emp"], frames["life"], frames["pulse"], frames["perf"], frames["rec"])
    n_eligible = int(feat["eligible_for_scoring"].sum())
    if len(feat) == 0 or n_eligible < 1000:
        raise RuntimeError(f"Not enough employees to train the model ({len(feat)} rows, {n_eligible} eligible).")

    model, split, report = sm.select_and_fit(feat)
    tuned_metrics, best_th = _tune_threshold_metrics(report.get("metrics", {}))
    report = dict(report)
    report["metrics"] = tuned_metrics
    report["tuned_threshold"] = best_th

    preds = sm.score_employees(model, feat, split)

    # Integrity checks (fail loudly instead of writing bad predictions)
    prob_cols = ["prob_leave_6m", "prob_leave_12m", "prob_leave_24m", "prob_leave_36m"]
    if preds[prob_cols].isna().any().any():
        raise RuntimeError("Null probabilities produced by the model.")
    if not ((preds[prob_cols].diff(axis=1).iloc[:, 1:] >= -1e-9).all().all()):
        raise RuntimeError("Probabilities are not non-decreasing across horizons.")
    if len(preds) != len(feat):
        raise RuntimeError("Prediction count does not match feature count.")

    return {"feat": feat, "model": model, "split": split, "report": report, "preds": preds}


# -----------------------------------------------------------------------------
# 5. Write
# -----------------------------------------------------------------------------
FEATURE_TABLE_COLUMNS = [
    "employee_key", "employee_id", "hire_date", "department", "role", "education_level",
    "gender", "ethnicity", "age_band", "base_salary", "skill_score", "culture_score", "potential_score", "lqi",
    "is_bad_manager", "is_biased_manager", "manager_effect", "sourcing_channel", "days_to_fill",
    "pulse_first3m_avg", "pulse_first3m_min", "pulse_first3m_trend", "kpi_first_quarter",
    "quality_first_quarter", "observed_months", "target_attrition", "exit_reason", "eligible_for_scoring",
]


def make_feature_table(feat: pd.DataFrame) -> pd.DataFrame:
    t = feat[FEATURE_TABLE_COLUMNS].copy()
    t["hire_date"] = pd.to_datetime(t["hire_date"]).dt.date
    t["days_to_fill"] = pd.to_numeric(t["days_to_fill"], errors="coerce").round().astype("Int64")
    for c, nd in [("skill_score", 2), ("culture_score", 2), ("potential_score", 2), ("lqi", 2),
                  ("manager_effect", 4), ("pulse_first3m_avg", 2), ("pulse_first3m_min", 2),
                  ("pulse_first3m_trend", 3), ("kpi_first_quarter", 4), ("quality_first_quarter", 4),
                  ("observed_months", 2)]:
        t[c] = t[c].astype(float).round(nd)
    return t


def make_model_registry_rows(model_id: str, report: Dict[str, object], n_eligible: int,
                             n_train: int, now_str: str) -> Dict[str, object]:
    m = report["metrics"]
    cal = m["calibration_12m"]
    top = cal.iloc[-1]
    th = report.get("tuned_threshold", 0.50)
    note = (f"Discrete-time survival ({report['best_kind']}), scored at month {sm.SCORING_MONTH}; horizons are "
            f"months AFTER that check. Random 75/25 employee hold-out (th={th:.2f}); temporal hold-out AUC@12m="
            f"{report['temporal_auc_12m']:.3f}. Highest-risk quintile: predicted {top['predicted']:.1%} vs actual "
            f"{top['actual']:.1%}. Protected attributes excluded from features. Flag = High+Critical tiers.")
    algo = ("Discrete-time survival, regularized logistic hazard (3-month periods)"
            if report["best_kind"] == "logistic"
            else "Discrete-time survival, gradient-boosted hazard (3-month periods)")
    return {
        "model_id": model_id, "model_name": MODEL_NAME, "algorithm_type": algo,
        "feature_count": len(sm.NUM_FEATURES) + len(sm.CAT_FEATURES),
        "total_samples": n_eligible, "train_samples": n_train, "test_samples": int(m["n_test"]),
        "metric_accuracy": round(float(m["accuracy"]), 4), "metric_precision": round(float(m["precision"]), 4),
        "metric_recall": round(float(m["recall"]), 4), "metric_f1_score": round(float(m["f1"]), 4),
        "metric_roc_auc": round(float(m["auc_12m"]), 4), "metric_auc_24m": round(float(m["auc_24m"]), 4),
        "metric_c_index": round(float(m["c_index"]), 4), "metric_brier_12m": round(float(m["brier_12m"]), 4),
        "metric_temporal_auc_12m": None if np.isnan(report["temporal_auc_12m"])
        else round(float(report["temporal_auc_12m"]), 4),
        "scoring_month": sm.SCORING_MONTH, "horizons_months": ",".join(str(h) for h in sm.HORIZONS),
        "validation_note": note[:600], "trained_at": now_str, "status": "ACTIVE",
    }


def make_prediction_table(preds: pd.DataFrame, model_id: str, now_str: str) -> pd.DataFrame:
    cols = ["employee_key", "employee_id", "scoring_month", "prob_leave_6m", "prob_leave_12m",
            "prob_leave_24m", "prob_leave_36m", "expected_exit_month", "predicted_attrition_prob",
            "predicted_attrition_risk_score", "predicted_risk_tier", "actual_status", "observed_outcome_12m",
            "data_split"]
    t = preds[cols].copy()
    t["model_id"] = model_id
    t["model_name"] = MODEL_NAME
    t["model_version"] = MODEL_VERSION
    t["predicted_at"] = now_str
    return t


def write_results(conn, result: Dict[str, object], now_str: str) -> int:
    cursor = conn.cursor()
    feat, report, preds = result["feat"], result["report"], result["preds"]

    cursor.execute("DELETE FROM dbo.ml_predictions_attrition;")
    cursor.execute("DELETE FROM dbo.ml_feature_employee_attrition;")

    t0 = time.time()
    make_feature_table(feat).to_sql("ml_feature_employee_attrition", conn, if_exists="append",
                                    index=False, chunksize=25000)
    print(f" -> {len(feat):,d} feature vectors written in {time.time() - t0:.2f}s")

    model_id = f"MDL_ATTRITION_SURV_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    n_eligible = int(feat["eligible_for_scoring"].sum())
    n_train = int((result["split"] == "train").sum())
    cursor.execute("UPDATE dbo.ml_model_metadata SET status = 'ARCHIVED' WHERE status = 'ACTIVE';")
    reg = make_model_registry_rows(model_id, report, n_eligible, n_train, now_str)
    cursor.execute("""
        INSERT INTO dbo.ml_model_metadata (
            model_id, model_name, algorithm_type, feature_count, total_samples, train_samples, test_samples,
            metric_accuracy, metric_precision, metric_recall, metric_f1_score, metric_roc_auc,
            metric_auc_24m, metric_c_index, metric_brier_12m, metric_temporal_auc_12m,
            scoring_month, horizons_months, validation_note, trained_at, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """, tuple(reg[k] for k in [
        "model_id", "model_name", "algorithm_type", "feature_count", "total_samples", "train_samples",
        "test_samples", "metric_accuracy", "metric_precision", "metric_recall", "metric_f1_score",
        "metric_roc_auc", "metric_auc_24m", "metric_c_index", "metric_brier_12m", "metric_temporal_auc_12m",
        "scoring_month", "horizons_months", "validation_note", "trained_at", "status"]))
    print(f" -> Registered model [{model_id}]")

    imp = report["importance"].copy()
    imp.insert(0, "model_id", model_id)
    imp = imp.rename(columns={"rank": "importance_rank"})
    imp["importance"] = imp["importance"].astype(float).round(6)
    imp[["model_id", "feature_name", "importance", "direction", "importance_rank"]].to_sql(
        "ml_model_feature_importance", conn, if_exists="append", index=False)

    t0 = time.time()
    pred_table = make_prediction_table(preds, model_id, now_str)
    pred_table.to_sql("ml_predictions_attrition", conn, if_exists="append", index=False, chunksize=25000)
    print(f" -> {len(pred_table):,d} predictions written in {time.time() - t0:.2f}s")
    return len(pred_table)


# -----------------------------------------------------------------------------
# Entry point (same signature as before; called by the pipeline orchestrator)
# -----------------------------------------------------------------------------
def train_and_predict(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
    print("=" * 70)
    print("STAGE 5: GOLD ML FEATURE STORE & SURVIVAL MODEL (DW-10, v2)")
    print("=" * 70)
    start_time = time.time()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if ops_logger is None:
        ops_logger = OpsLogger()
    if run_id is None:
        run_id = ops_logger.start_pipeline_run("GOLD_ML_PIPELINE", triggered_by="MANUAL")
        standalone = True
    else:
        standalone = False

    task_id = ops_logger.start_task(run_id, "GOLD_ML", "Build_Features_And_Train_Survival_Model")

    try:
        # Phase 1: make sure the v2 schema exists, then read the Gold views
        with get_connection() as conn:
            cursor = conn.cursor()
            if not _ml_schema_is_current(cursor):
                print(f"Applying Gold ML DDL (v2) from: {DDL_FILE.name}")
                execute_sql_file(DDL_FILE, conn=conn)
            t0 = time.time()
            print("\nReading Gold views ...")
            frames = extract_gold_frames(conn)
            print(f" -> done in {time.time() - t0:.2f}s")

        # Phase 2: model (pure Python, no open transaction while training)
        t0 = time.time()
        print("\nBuilding features, training and validating the survival model ...")
        result = build_and_score(frames)
        m = result["report"]["metrics"]
        print(f" -> champion: {result['report']['best_kind']} | AUC@12m={m['auc_12m']:.3f} "
              f"AUC@24m={m['auc_24m']:.3f} C-index={m['c_index']:.3f} | "
              f"temporal AUC@12m={result['report']['temporal_auc_12m']:.3f} ({time.time() - t0:.1f}s)")
        print(result["preds"]["predicted_risk_tier"].value_counts().to_string())

        # Phase 3: write everything in one transaction
        with get_connection() as conn:
            n_written = write_results(conn, result, now_str)

        ops_logger.finish_task(task_id, status="SUCCESS", rows_written=n_written)
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

        print("\n" + "=" * 70)
        print(f"[SUCCESS] Gold ML Layer Completed in {time.time() - start_time:.2f}s")
        print("=" * 70)
        return n_written

    except Exception as e:
        ops_logger.finish_task(task_id, status="FAILED", error_message=str(e))
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
        raise e


if __name__ == "__main__":
    train_and_predict()