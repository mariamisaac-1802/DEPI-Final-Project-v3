"""
Gold ML Layer Feature Store & Predictive Modeling Pipeline (DW-10).
Architecture: Medallion Data Warehouse - Machine Learning Layer
Features:
  1. Aggregates multi-source feature vector into ml_feature_employee_attrition
  2. Trains attrition risk classifier with train/test validation
  3. Computes accuracy, precision, recall, F1, and ROC-AUC
  4. Generates predictions into ml_predictions_attrition
  5. Registers model version and evaluation metrics into ml_model_metadata
Ops Integration: Emits run metrics into ops logging schema.
"""

from pathlib import Path
import sys
import time
from datetime import datetime
from typing import Optional, Tuple
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import DB_PATH
from warehouse.db_engine import get_connection, execute_sql_file
from warehouse.ops.ops_logger import OpsLogger

DDL_FILE = Path(__file__).resolve().parent / "ddl_gold_ml.sql"

def sigmoid(z):
    """Numerically stable sigmoid function."""
    return np.where(z >= 0, 1 / (1 + np.exp(-z)), np.exp(z) / (1 + np.exp(z)))

def compute_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict:
    """Calculate accuracy, precision, recall, F1, and approximate ROC-AUC."""
    y_pred = (y_prob >= threshold).astype(int)
    
    tp = np.sum((y_true == 1) & (y_pred == 1))
    fp = np.sum((y_true == 0) & (y_pred == 1))
    fn = np.sum((y_true == 1) & (y_pred == 0))
    tn = np.sum((y_true == 0) & (y_pred == 0))
    
    accuracy = (tp + tn) / len(y_true) if len(y_true) > 0 else 0.0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
    
    # Calculate ROC-AUC via rank-order (Wilcoxon-Mann-Whitney statistic)
    pos_mask = (y_true == 1)
    neg_mask = (y_true == 0)
    n_pos = np.sum(pos_mask)
    n_neg = np.sum(neg_mask)
    if n_pos > 0 and n_neg > 0:
        ranks = pd.Series(y_prob).rank().values
        sum_pos_ranks = np.sum(ranks[pos_mask])
        auc = (sum_pos_ranks - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)
    else:
        auc = 0.5
        
    return {
        'accuracy': round(float(accuracy), 4),
        'precision': round(float(precision), 4),
        'recall': round(float(recall), 4),
        'f1': round(float(f1), 4),
        'roc_auc': round(float(auc), 4)
    }

def train_and_predict(run_id: Optional[str] = None, ops_logger: Optional[OpsLogger] = None):
    print("=" * 70)
    print("STAGE 5: GOLD ML FEATURE STORE & PREDICTIVE MODELING (DW-10)")
    print("=" * 70)
    start_time = time.time()
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    if ops_logger is None:
        ops_logger = OpsLogger()
    if run_id is None:
        run_id = ops_logger.start_pipeline_run("GOLD_ML_PIPELINE", triggered_by="MANUAL")
        standalone = True
    else:
        standalone = False

    task_id = ops_logger.start_task(run_id, "GOLD_ML", "Build_Features_And_Train_Model")

    try:
        with get_connection() as conn:
            cursor = conn.cursor()

            # Step 1: Ensure ML DDL is applied if not already created
            cursor.execute("SELECT 1 FROM sys.tables WHERE name = 'ml_feature_employee_attrition';")
            if not cursor.fetchone():
                print(f"Applying initial Gold ML DDL from: {DDL_FILE.name}")
                execute_sql_file(DDL_FILE, conn=conn)
            else:
                cursor.execute("SELECT 1 FROM sys.views WHERE name = 'vw_ml_predictions_attrition';")
                if not cursor.fetchone():
                    execute_sql_file(DDL_FILE, conn=conn)
            
            cursor.execute("DELETE FROM ml_predictions_attrition;")
            cursor.execute("DELETE FROM ml_feature_employee_attrition;")
            
            # -----------------------------------------------------------------
            # 1. Feature Engineering: Extract & Aggregate Feature Vector
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nBuilding Gold ML feature vector from conformed warehouse tables...")
            
            # Query base attributes
            df_emp = pd.read_sql_query("""
                SELECT 
                    e.employee_key, e.employee_id, e.department, e.role, e.gender, e.ethnicity,
                    e.age_band, e.education_level, e.base_salary, e.skill_score, e.culture_score,
                    e.potential_score, e.lqi, m.is_bad_manager, m.is_biased_manager, m.manager_effect
                FROM dim_employee e
                JOIN dim_manager m ON e.manager_id = m.manager_id;
            """, conn)
            
            df_life = pd.read_sql_query("""
                SELECT 
                    employee_key, is_active, total_tenure_months AS tenure_months,
                    final_salary, salary_growth_pct, comp_vs_market, pay_competitiveness,
                    COALESCE(avg_kpi_career, 0.5) AS avg_kpi_career, promotion_count
                FROM fact_lifecycle;
            """, conn)
            
            df_pulse_agg = pd.read_sql_query("""
                SELECT 
                    employee_key,
                    ROUND(AVG(CAST(monthly_pulse_score AS FLOAT)), 2) AS avg_pulse_score,
                    ROUND(COALESCE(STDEVP(CAST(monthly_pulse_score AS FLOAT)), 0.0), 2) AS pulse_volatility
                FROM fact_pulse
                GROUP BY employee_key;
            """, conn)
            
            df_pulse_latest = pd.read_sql_query("""
                SELECT p.employee_key, p.monthly_pulse_score AS latest_pulse_score
                FROM fact_pulse p
                INNER JOIN (
                    SELECT employee_key, MAX(year_month) AS max_ym
                    FROM fact_pulse
                    GROUP BY employee_key
                ) latest ON p.employee_key = latest.employee_key AND p.year_month = latest.max_ym;
            """, conn)
            
            # Merge into unified feature set
            df_feat = df_emp.merge(df_life, on='employee_key')
            df_feat = df_feat.merge(df_pulse_agg, on='employee_key', how='left')
            df_feat = df_feat.merge(df_pulse_latest, on='employee_key', how='left')
            
            df_feat['avg_pulse_score'] = df_feat['avg_pulse_score'].fillna(70.0)
            df_feat['pulse_volatility'] = df_feat['pulse_volatility'].fillna(5.0)
            df_feat['latest_pulse_score'] = df_feat['latest_pulse_score'].fillna(70.0)
            df_feat['has_been_promoted'] = (df_feat['promotion_count'] > 0).astype(int)
            df_feat['target_attrition'] = (df_feat['is_active'] == 0).astype(int)
            
            feature_cols = [
                'employee_key', 'employee_id', 'department', 'role', 'gender', 'ethnicity',
                'age_band', 'education_level', 'tenure_months', 'base_salary', 'final_salary',
                'salary_growth_pct', 'comp_vs_market', 'pay_competitiveness', 'avg_kpi_career',
                'promotion_count', 'has_been_promoted', 'latest_pulse_score', 'avg_pulse_score',
                'pulse_volatility', 'is_bad_manager', 'is_biased_manager', 'manager_effect',
                'skill_score', 'culture_score', 'potential_score', 'lqi', 'target_attrition'
            ]
            
            df_feat[feature_cols].to_sql("ml_feature_employee_attrition", conn, if_exists='append', index=False, chunksize=25000)
            print(f" -> Generated {len(df_feat):,d} feature vectors into ml_feature_employee_attrition in {time.time() - t0:.2f}s")

            # -----------------------------------------------------------------
            # 2. Train Model & Evaluate Hold-Out Performance
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nTraining attrition risk model...")
            
            # Numerical modeling features
            num_features = [
                'tenure_months', 'salary_growth_pct', 'comp_vs_market', 'avg_kpi_career',
                'promotion_count', 'latest_pulse_score', 'avg_pulse_score', 'pulse_volatility',
                'is_bad_manager', 'is_biased_manager', 'manager_effect', 'skill_score', 'potential_score'
            ]
            
            X_raw = df_feat[num_features].values.astype(float)
            y = df_feat['target_attrition'].values.astype(int)
            
            # Feature normalization (z-score)
            means = np.mean(X_raw, axis=0)
            stds = np.std(X_raw, axis=0)
            stds[stds == 0] = 1.0
            X_norm = (X_raw - means) / stds
            
            # Train / Test split (80% train, 20% test)
            np.random.seed(42)
            n_samples = len(X_norm)
            indices = np.random.permutation(n_samples)
            train_size = int(0.80 * n_samples)
            train_idx, test_idx = indices[:train_size], indices[train_size:]
            
            X_train, y_train = X_norm[train_idx], y[train_idx]
            X_test, y_test = X_norm[test_idx], y[test_idx]
            
            # Train Logistic Regression with L2 Regularization using Gradient Descent
            n_features = X_train.shape[1]
            weights = np.zeros(n_features)
            bias = 0.0
            lr = 0.05
            reg_lambda = 0.01
            epochs = 250
            
            for _ in range(epochs):
                linear = np.dot(X_train, weights) + bias
                y_hat = sigmoid(linear)
                # Gradient computation
                err = y_hat - y_train
                dw = (np.dot(X_train.T, err) / len(y_train)) + (reg_lambda * weights)
                db = np.sum(err) / len(y_train)
                weights -= lr * dw
                bias -= lr * db
                
            # Evaluate test set
            test_probs = sigmoid(np.dot(X_test, weights) + bias)
            metrics = compute_metrics(y_test, test_probs, threshold=0.55)
            
            print(f" -> Model Trained in {time.time() - t0:.2f}s")
            print(f"    Test Metrics: Accuracy={metrics['accuracy']:.4f} | Precision={metrics['precision']:.4f} | Recall={metrics['recall']:.4f} | F1={metrics['f1']:.4f} | ROC-AUC={metrics['roc_auc']:.4f}")

            # -----------------------------------------------------------------
            # 3. Generate Predictions for Entire Workforce
            # -----------------------------------------------------------------
            t0 = time.time()
            print("\nGenerating model inference predictions across all employees...")
            all_probs = sigmoid(np.dot(X_norm, weights) + bias)
            all_risk_scores = np.round(all_probs * 100.0, 2)
            
            # Risk tier classification
            risk_tiers = np.where(all_risk_scores >= 70.0, 'Critical',
                         np.where(all_risk_scores >= 55.0, 'High',
                         np.where(all_risk_scores >= 40.0, 'Moderate', 'Low')))
            
            actual_statuses = np.where(df_feat['target_attrition'] == 1, 'Terminated', 'Active')
            pred_flags = ((all_probs >= 0.55).astype(int) == df_feat['target_attrition'].values).astype(int)
            
            df_pred = pd.DataFrame({
                'employee_key': df_feat['employee_key'],
                'employee_id': df_feat['employee_id'],
                'predicted_attrition_prob': np.round(all_probs, 4),
                'predicted_attrition_risk_score': all_risk_scores,
                'predicted_risk_tier': risk_tiers,
                'actual_status': actual_statuses,
                'prediction_accuracy_flag': pred_flags,
                'model_name': 'LogisticRiskClassifier_v1',
                'model_version': '1.0.0',
                'predicted_at': now_str
            })
            
            df_pred.to_sql("ml_predictions_attrition", conn, if_exists='append', index=False, chunksize=25000)
            print(f" -> Loaded {len(df_pred):,d} predictions into ml_predictions_attrition in {time.time() - t0:.2f}s")

            # -----------------------------------------------------------------
            # 4. Register Model Metadata
            # -----------------------------------------------------------------
            model_id = f"MDL_ATTRITION_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            cursor.execute("DELETE FROM ml_model_metadata WHERE model_id = ?;", (model_id,))
            cursor.execute("""
                INSERT INTO ml_model_metadata (
                    model_id, model_name, algorithm_type, feature_count, total_samples,
                    train_samples, test_samples, metric_accuracy, metric_precision,
                    metric_recall, metric_f1_score, metric_roc_auc, trained_at, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE');
            """, (
                model_id, 'LogisticRiskClassifier_v1', 'Regularized Logistic Regression (L2)',
                len(num_features), len(df_feat), len(X_train), len(X_test),
                metrics['accuracy'], metrics['precision'], metrics['recall'],
                metrics['f1'], metrics['roc_auc'], now_str
            ))
            print(f" -> Registered model metadata [ID: {model_id}]")

        ops_logger.finish_task(task_id, status="SUCCESS", rows_written=len(df_pred))
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="SUCCESS")

        print("\n" + "=" * 70)
        print(f"[SUCCESS] Gold ML Layer Completed in {time.time() - start_time:.2f}s")
        print("=" * 70)
        return len(df_pred)

    except Exception as e:
        ops_logger.finish_task(task_id, status="FAILED", error_message=str(e))
        if standalone:
            ops_logger.finish_pipeline_run(run_id, status="FAILED", error_message=str(e))
        raise e

if __name__ == "__main__":
    train_and_predict()
