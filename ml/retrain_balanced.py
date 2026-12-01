"""Retrain with class_weight='balanced' and probability calibration, keeping old model as fallback."""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import joblib
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import brier_score_loss, fbeta_score, make_scorer
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from config import DATA_CLEAN, FEATURES, MODELS, RANDOM_STATE
from evaluate import evaluate_binary_classifier, evaluate_calibration
from preprocessing import encode_type


def main():
    MODELS.mkdir(exist_ok=True)
    # Keep old model as fallback
    if (MODELS / "best_model.pkl").exists() and not (MODELS / "best_model_fallback.pkl").exists():
        shutil.copy2(MODELS / "best_model.pkl", MODELS / "best_model_fallback.pkl")
    if (MODELS / "calibrated_model.pkl").exists() and not (MODELS / "calibrated_model_fallback.pkl").exists():
        shutil.copy2(MODELS / "calibrated_model.pkl", MODELS / "calibrated_model_fallback.pkl")

    df = encode_type(pd.read_csv(DATA_CLEAN))
    X, y = df[FEATURES], df["Target"]
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=RANDOM_STATE
    )

    # Evaluate BEFORE (fallback)
    old_model = joblib.load(MODELS / "best_model_fallback.pkl")
    old_cal = joblib.load(MODELS / "calibrated_model_fallback.pkl")
    before_raw = evaluate_binary_classifier(y_te, old_model.predict(X_te), old_model.predict_proba(X_te)[:, 1])
    before_cal = evaluate_binary_classifier(y_te, old_cal.predict(X_te), old_cal.predict_proba(X_te)[:, 1])
    print(f"BEFORE (SMOTE-RFC raw): Precision={before_raw['Precision']}, Recall={before_raw['Recall']}, F2={before_raw['F2']}, AUC={before_raw['AUC']}")
    print(f"BEFORE (SMOTE-RFC cal): Precision={before_cal['Precision']}, Recall={before_cal['Recall']}, F2={before_cal['F2']}, Brier={brier_score_loss(y_te, old_cal.predict_proba(X_te)[:,1]):.4f}")

    neg_count = int((y_tr == 0).sum())
    pos_count = int((y_tr == 1).sum())
    pos_weight = round(neg_count / max(pos_count, 1), 2)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    f2_scorer = make_scorer(fbeta_score, beta=2)

    candidates = {
        "RFC_BALANCED": (
            Pipeline([("scale", StandardScaler()), ("clf", RandomForestClassifier(class_weight="balanced", random_state=RANDOM_STATE))]),
            {"clf__n_estimators": [150, 300], "clf__max_depth": [10, 15, None], "clf__min_samples_leaf": [1, 2, 4]},
        ),
        "XGB_BALANCED": (
            Pipeline([("scale", StandardScaler()), ("clf", XGBClassifier(scale_pos_weight=pos_weight, eval_metric="logloss", random_state=RANDOM_STATE))]),
            {"clf__learning_rate": [0.05, 0.1], "clf__max_depth": [3, 5], "clf__n_estimators": [150, 300]},
        ),
    }

    best_name, best_pipe, best_eval = None, None, None
    for name, (pipe, grid) in candidates.items():
        gs = GridSearchCV(pipe, grid, scoring=f2_scorer, cv=cv, n_jobs=-1).fit(X_tr, y_tr)
        est = gs.best_estimator_
        ev = evaluate_binary_classifier(y_te, est.predict(X_te), est.predict_proba(X_te)[:, 1])
        print(f"AFTER candidate {name}: Precision={ev['Precision']}, Recall={ev['Recall']}, F1={ev['F1']}, F2={ev['F2']}, AUC={ev['AUC']}")
        if best_eval is None or ev["F2"] > best_eval["F2"]:
            best_name, best_pipe, best_eval = name, est, ev

    # Calibrate winning class-balanced pipeline (choose sigmoid vs isotonic by OOF Brier)
    cal_scores = {}
    for method in ["sigmoid", "isotonic"]:
        cal_cv = CalibratedClassifierCV(clone(best_pipe), method=method, cv=cv)
        oof = cross_val_predict(cal_cv, X_tr, y_tr, cv=cv, method="predict_proba", n_jobs=-1)[:, 1]
        cal_scores[method] = brier_score_loss(y_tr, oof)
    chosen_method = min(cal_scores, key=cal_scores.get)

    cal_final = CalibratedClassifierCV(clone(best_pipe), method=chosen_method, cv=cv).fit(X_tr, y_tr)
    after_cal_proba = cal_final.predict_proba(X_te)[:, 1]
    after_cal_pred = (after_cal_proba >= 0.5).astype(int)
    after_cal_eval = evaluate_binary_classifier(y_te, after_cal_pred, after_cal_proba)
    cal_report = evaluate_calibration(y_te, best_pipe.predict_proba(X_te)[:, 1], after_cal_proba, n_bins=8)
    cal_report["method"] = chosen_method

    print(f"\nSELECTED AFTER MODEL: {best_name} (cal={chosen_method})")
    print(f"AFTER (raw balanced): Precision={best_eval['Precision']}, Recall={best_eval['Recall']}, F1={best_eval['F1']}, F2={best_eval['F2']}, AUC={best_eval['AUC']}")
    print(f"AFTER (calibrated {chosen_method}): Precision={after_cal_eval['Precision']}, Recall={after_cal_eval['Recall']}, F1={after_cal_eval['F1']}, F2={after_cal_eval['F2']}, Brier={cal_report['brier_calibrated']}")

    joblib.dump(best_pipe, MODELS / "best_model.pkl")
    joblib.dump(cal_final, MODELS / "calibrated_model.pkl")

    # Update metrics.json cleanly while preserving all 4 benchmark models
    metrics_path = MODELS / "metrics.json"
    mdata = json.loads(metrics_path.read_text(encoding="utf-8"))
    mdata["balanced_retrain"] = {
        "selected": best_name,
        "before_smote_raw": {k: before_raw[k] for k in ["Precision", "Recall", "F1", "F2", "AUC"]},
        "before_smote_cal": {k: before_cal[k] for k in ["Precision", "Recall", "F1", "F2", "AUC"]},
        "after_balanced_raw": {k: best_eval[k] for k in ["Precision", "Recall", "F1", "F2", "AUC"]},
        "after_balanced_cal": {k: after_cal_eval[k] for k in ["Precision", "Recall", "F1", "F2", "AUC"]},
        "brier_calibrated": cal_report["brier_calibrated"],
        "calibration_method": chosen_method,
    }
    mdata["calibration"] = cal_report
    with open(metrics_path, "w") as f:
        json.dump(mdata, f, indent=2)


if __name__ == "__main__":
    main()
