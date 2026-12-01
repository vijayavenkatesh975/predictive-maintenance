"""Train binary failure prediction models, calibrate probabilities, and save artifacts."""
from datetime import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import joblib
import pandas as pd
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import brier_score_loss, fbeta_score, make_scorer
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict, train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

from config import DATA_CLEAN, FEATURES, MODEL_VERSION, MODELS, RANDOM_STATE, SMOTE_RATIO
from evaluate import evaluate_binary_classifier, evaluate_calibration
from preprocessing import compute_data_hash, compute_training_stats, encode_type


def build_pipe(clf):
    """Leak-free imblearn pipeline: scaler -> SMOTE(0.25) -> classifier."""
    return Pipeline([
        ("scale", StandardScaler()),
        ("smote", SMOTE(sampling_strategy=SMOTE_RATIO, random_state=RANDOM_STATE)),
        ("clf", clf),
    ])


def main():
    MODELS.mkdir(exist_ok=True)
    if not DATA_CLEAN.exists():
        raise FileNotFoundError(f"Cleaned dataset not found at {DATA_CLEAN}. Run ml/preprocessing.py first.")

    raw_df = pd.read_csv(DATA_CLEAN)
    df = encode_type(raw_df)

    # Ensure zero target leakage
    assert "Failure Type" not in FEATURES, "Target leakage: Failure Type must not be in FEATURES!"
    assert "Target" not in FEATURES, "Target leakage: Target must not be in FEATURES!"

    X, y = df[FEATURES], df["Target"]

    # 1) Stratified 80/20 split BEFORE any scaling, SMOTE, or tuning
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=RANDOM_STATE
    )
    print(f"Dataset total: {len(df)} rows | Train: {len(X_tr)} ({y_tr.mean():.4%} fail) | Test: {len(X_te)} ({y_te.mean():.4%} fail)")

    # 2) Compute and save training_stats.json purely from X_tr
    train_stats = compute_training_stats(X_tr)
    training_stats_payload = {
        "dataset": "UCI AI4I 2020 Predictive Maintenance (Synthetic)",
        "cleaned_rows": int(len(df)),
        "train_rows": int(len(X_tr)),
        "test_rows": int(len(X_te)),
        "test_failure_rate": round(float(y_te.mean()), 4),
        "features": train_stats,
        "type_note": "Type L/M/H represent product quality variants in the AI4I 2020 dataset, not machine categories.",
        "computed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(MODELS / "training_stats.json", "w") as f:
        json.dump(training_stats_payload, f, indent=2)

    # 3) GridSearchCV (cv=5, scoring F2) across 4 models
    searches = {
        "KNN": (KNeighborsClassifier(), {"clf__n_neighbors": [3, 5, 7, 11]}),
        "SVC": (
            SVC(probability=True, random_state=RANDOM_STATE),
            {"clf__C": [1, 10], "clf__kernel": ["rbf"], "clf__gamma": ["scale", 0.1]},
        ),
        "RFC": (
            RandomForestClassifier(random_state=RANDOM_STATE),
            {"clf__n_estimators": [100, 300], "clf__max_depth": [None, 10, 20]},
        ),
        "XGB": (
            XGBClassifier(eval_metric="logloss", random_state=RANDOM_STATE),
            {
                "clf__learning_rate": [0.05, 0.1],
                "clf__max_depth": [3, 5, 7],
                "clf__n_estimators": [100, 300],
            },
        ),
    }

    f2_scorer = make_scorer(fbeta_score, beta=2)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)

    metrics = {}
    importance = {}
    fitted_models = {}

    for name, (clf, grid) in searches.items():
        print(f"\n=== Training {name} ===")
        pipe = build_pipe(clf)
        gs = GridSearchCV(pipe, grid, scoring=f2_scorer, cv=cv, n_jobs=-1)
        gs.fit(X_tr, y_tr)

        best_est = gs.best_estimator_
        y_pred = best_est.predict(X_te)
        y_proba = best_est.predict_proba(X_te)[:, 1]

        model_eval = evaluate_binary_classifier(y_te, y_pred, y_proba)
        model_eval["cv_mean_f2"] = round(float(gs.cv_results_["mean_test_score"][gs.best_index_]), 4)
        model_eval["cv_std_f2"] = round(float(gs.cv_results_["std_test_score"][gs.best_index_]), 4)
        model_eval["best_params"] = {k: str(v) for k, v in gs.best_params_.items()}
        metrics[name] = model_eval
        print(f"{name} -> ACC={model_eval['ACC']}, Precision={model_eval['Precision']}, "
              f"Recall={model_eval['Recall']}, F1={model_eval['F1']}, F2={model_eval['F2']}, "
              f"ROC-AUC={model_eval['AUC']}, PR-AUC={model_eval['PR_AUC']}")

        # Permutation importance on untouched test set (F2, normalized to sum 1)
        pi = permutation_importance(
            best_est, X_te, y_te, scoring=f2_scorer, n_repeats=5, random_state=RANDOM_STATE
        ).importances_mean.clip(min=0)
        pi_sum = float(pi.sum())
        norm_pi = (pi / pi_sum).round(4).tolist() if pi_sum > 0 else [round(1.0 / len(FEATURES), 4)] * len(FEATURES)
        importance[name] = dict(zip(FEATURES, norm_pi))

        joblib.dump(best_est, MODELS / f"{name.lower()}.pkl")
        fitted_models[name] = best_est

    # 4) Select winner by F2 (failure recall-focused metric, NOT accuracy alone)
    winner = max(metrics, key=lambda k: metrics[k]["F2"])
    best_pipe = fitted_models[winner]
    joblib.dump(best_pipe, MODELS / "best_model.pkl")
    print(f"\nSelected best model by F2: {winner} (F2={metrics[winner]['F2']}, Recall={metrics[winner]['Recall']})")

    # 5) Probability calibration check on training data (via 5-fold CV) and held-out evaluation
    # Compare raw OOF Brier vs sigmoid/isotonic CV calibration inside X_tr (never touching X_te)
    print("\n=== Checking Probability Calibration ===")
    oof_raw = cross_val_predict(clone(best_pipe), X_tr, y_tr, cv=cv, method="predict_proba", n_jobs=-1)[:, 1]
    oof_raw_brier = brier_score_loss(y_tr, oof_raw)

    cal_candidates = {}
    for method in ["sigmoid", "isotonic"]:
        cal_cv = CalibratedClassifierCV(clone(best_pipe), method=method, cv=cv)
        oof_cal = cross_val_predict(cal_cv, X_tr, y_tr, cv=cv, method="predict_proba", n_jobs=-1)[:, 1]
        cal_candidates[method] = brier_score_loss(y_tr, oof_cal)
        print(f"  CV Calibration ({method}) OOF Brier score: {cal_candidates[method]:.5f} (raw OOF Brier: {oof_raw_brier:.5f})")

    chosen_method = min(cal_candidates, key=cal_candidates.get)
    cal_model = CalibratedClassifierCV(clone(best_pipe), method=chosen_method, cv=cv)
    cal_model.fit(X_tr, y_tr)
    joblib.dump(cal_model, MODELS / "calibrated_model.pkl")

    # Evaluate calibration honestly on untouched test set X_te
    test_raw_proba = best_pipe.predict_proba(X_te)[:, 1]
    test_cal_proba = cal_model.predict_proba(X_te)[:, 1]
    calibration_report = evaluate_calibration(y_te, test_raw_proba, test_cal_proba, n_bins=8)
    calibration_report["method"] = chosen_method
    calibration_report["note"] = (
        "SMOTE oversampling during training shifts class priors from ~3.3% to 20%, inflating raw probabilities. "
        f"Probability calibration ({chosen_method}) rescales model scores back toward real dataset priors."
    )
    print(f"  Test Brier raw={calibration_report['brier_raw']} -> calibrated={calibration_report['brier_calibrated']} ({chosen_method})")

    # 6) Save metrics.json, feature_importance.json, model_version.json
    trained_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data_hash = compute_data_hash(DATA_CLEAN)

    existing_modes = {}
    metrics_file = MODELS / "metrics.json"
    if metrics_file.exists():
        try:
            existing_modes = json.load(open(metrics_file)).get("failure_mode_models", {})
        except Exception:
            pass

    metrics_payload = {
        "model_version": MODEL_VERSION,
        "trained_at": trained_at,
        "dataset": f"UCI AI4I 2020 Predictive Maintenance (Synthetic, {len(df):,} cleaned rows)",
        "train_rows": int(len(X_tr)),
        "test_rows": int(len(X_te)),
        "test_failure_rate": round(float(y_te.mean()), 4),
        "selection_criterion": "F2 score (beta=2, prioritizing recall to minimize missed failures)",
        "models": metrics,
        "best": winner,
        "calibration": calibration_report,
        "failure_mode_models": existing_modes,
    }
    with open(metrics_file, "w") as f:
        json.dump(metrics_payload, f, indent=2)

    with open(MODELS / "feature_importance.json", "w") as f:
        json.dump(importance, f, indent=2)

    version_payload = {
        "model_version": MODEL_VERSION,
        "trained_at": trained_at,
        "selected_model": winner,
        "calibration_method": chosen_method,
        "data_hash": data_hash,
        "features": FEATURES,
        "smote_ratio": SMOTE_RATIO,
        "random_state": RANDOM_STATE,
    }
    with open(MODELS / "model_version.json", "w") as f:
        json.dump(version_payload, f, indent=2)

    print(f"\nSaved metrics.json, feature_importance.json, training_stats.json, model_version.json, and models to {MODELS}")


if __name__ == "__main__":
    main()
