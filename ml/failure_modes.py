"""Train per-failure-mode binary classifiers (TWF, HDF, PWF, OSF, RNF) using the same leak-free split."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import joblib
import pandas as pd
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline
from sklearn.metrics import average_precision_score, f1_score, fbeta_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from config import (
    DATA_CLEAN,
    FAILURE_MODE_MIN_PR_AUC,
    FAILURE_MODE_MIN_RECALL,
    FAILURE_MODE_MIN_SUPPORT,
    FAILURE_MODES,
    FEATURES,
    MODELS,
    RANDOM_STATE,
    SMOTE_RATIO,
)
from preprocessing import encode_type


def main():
    MODELS.mkdir(exist_ok=True)
    if not DATA_CLEAN.exists():
        raise FileNotFoundError(f"Cleaned dataset not found at {DATA_CLEAN}. Run ml/preprocessing.py first.")

    raw_df = pd.read_csv(DATA_CLEAN)
    df = encode_type(raw_df)
    X = df[FEATURES]
    y_target = df["Target"]

    # Use the EXACT same stratified 80/20 split indices as train.py
    X_tr, X_te, y_tr_idx, y_te_idx = train_test_split(
        X, df.index, test_size=0.20, stratify=y_target, random_state=RANDOM_STATE
    )

    mode_results = {}
    for code, label in FAILURE_MODES.items():
        y_mode = (df["Failure Type"] == label).astype(int)
        y_tr = y_mode.loc[y_tr_idx.index] if hasattr(y_tr_idx, "index") else y_mode.iloc[X_tr.index]
        y_te = y_mode.iloc[X_te.index]

        train_pos = int(y_tr.sum())
        test_pos = int(y_te.sum())
        model_filename = f"mode_{code.lower()}.pkl"

        if train_pos < 6 or test_pos < 1:
            mode_results[code] = {
                "name": label,
                "trained": False,
                "reliable": False,
                "model_file": None,
                "train_support": train_pos,
                "test_support": test_pos,
                "reason": (
                    f"Insufficient positive samples after cleaning (train={train_pos}, test={test_pos}). "
                    f"Minimum 6 training positives and 1 test positive required."
                ),
            }
            print(f"[{code}] Skipped training: train={train_pos}, test={test_pos}")
            continue

        # StandardScaler -> SMOTE -> XGBClassifier inside imblearn Pipeline
        # Adjust SMOTE sampling_strategy if minority/majority < 0.15 still stays valid
        k_neighbors = min(5, train_pos - 1)
        pipe = Pipeline([
            ("scale", StandardScaler()),
            ("smote", SMOTE(sampling_strategy=SMOTE_RATIO, k_neighbors=k_neighbors, random_state=RANDOM_STATE)),
            ("clf", XGBClassifier(
                n_estimators=200,
                max_depth=4,
                learning_rate=0.05,
                eval_metric="logloss",
                random_state=RANDOM_STATE,
            )),
        ])
        pipe.fit(X_tr, y_tr)
        joblib.dump(pipe, MODELS / model_filename)

        y_pred = pipe.predict(X_te)
        y_proba = pipe.predict_proba(X_te)[:, 1]

        rec = float(recall_score(y_te, y_pred, zero_division=0))
        prec = float(precision_score(y_te, y_pred, zero_division=0))
        f1 = float(f1_score(y_te, y_pred, zero_division=0))
        f2 = float(fbeta_score(y_te, y_pred, beta=2, zero_division=0))
        roc_auc = float(roc_auc_score(y_te, y_proba))
        pr_auc = float(average_precision_score(y_te, y_proba))

        is_reliable = (
            test_pos >= FAILURE_MODE_MIN_SUPPORT
            and rec >= FAILURE_MODE_MIN_RECALL
            and pr_auc >= FAILURE_MODE_MIN_PR_AUC
        )

        reason = (
            f"Reliable for display (test_support={test_pos} >= {FAILURE_MODE_MIN_SUPPORT}, "
            f"Recall={rec:.2f} >= {FAILURE_MODE_MIN_RECALL}, PR-AUC={pr_auc:.2f} >= {FAILURE_MODE_MIN_PR_AUC})."
            if is_reliable
            else f"Unreliable for individual prediction (test_support={test_pos}, Recall={rec:.2f}, PR-AUC={pr_auc:.2f}; "
                 f"requires support>={FAILURE_MODE_MIN_SUPPORT}, Recall>={FAILURE_MODE_MIN_RECALL}, PR-AUC>={FAILURE_MODE_MIN_PR_AUC})."
        )

        mode_results[code] = {
            "name": label,
            "trained": True,
            "reliable": is_reliable,
            "model_file": model_filename,
            "train_support": train_pos,
            "test_support": test_pos,
            "Precision": round(prec, 4),
            "Recall": round(rec, 4),
            "F1": round(f1, 4),
            "F2": round(f2, 4),
            "ROC_AUC": round(roc_auc, 4),
            "PR_AUC": round(pr_auc, 4),
            "reason": reason,
        }
        print(f"[{code}] {label}: reliable={is_reliable} | support(tr={train_pos}, te={test_pos}) | "
              f"Recall={rec:.3f} | PR-AUC={pr_auc:.3f} | F2={f2:.3f}")

    # Update metrics.json with failure_mode_models
    metrics_file = MODELS / "metrics.json"
    metrics_data = json.load(open(metrics_file)) if metrics_file.exists() else {}
    metrics_data["failure_mode_models"] = mode_results
    metrics_data["failure_mode_criteria"] = {
        "min_test_support": FAILURE_MODE_MIN_SUPPORT,
        "min_recall": FAILURE_MODE_MIN_RECALL,
        "min_pr_auc": FAILURE_MODE_MIN_PR_AUC,
    }
    with open(metrics_file, "w") as f:
        json.dump(metrics_data, f, indent=2)

    print("Saved per-mode classifiers and updated metrics.json.")


if __name__ == "__main__":
    main()
