"""Evaluation helpers: binary metrics, ROC/PR curves, Brier score, ECE, and reliability curves."""
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    fbeta_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def _downsample_curve(x_vals, y_vals, max_points=60):
    """Downsample curve arrays evenly while preserving endpoints for compact JSON storage."""
    n = len(x_vals)
    if n <= max_points:
        return [round(float(v), 4) for v in x_vals], [round(float(v), 4) for v in y_vals]
    idx = np.linspace(0, n - 1, max_points, dtype=int)
    idx = np.unique(np.append(idx, [0, n - 1]))
    return [round(float(x_vals[i]), 4) for i in idx], [round(float(y_vals[i]), 4) for i in idx]


def evaluate_binary_classifier(y_true, y_pred, y_proba) -> dict:
    """Compute complete classification evaluation metrics and curve coordinates."""
    acc = accuracy_score(y_true, y_pred)
    prec = precision_score(y_true, y_pred, zero_division=0)
    rec = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)
    f2 = fbeta_score(y_true, y_pred, beta=2, zero_division=0)
    roc_auc = roc_auc_score(y_true, y_proba) if len(np.unique(y_true)) > 1 else 0.0
    pr_auc = average_precision_score(y_true, y_proba) if len(np.unique(y_true)) > 1 else 0.0
    cm = confusion_matrix(y_true, y_pred).tolist()

    fpr, tpr, _ = roc_curve(y_true, y_proba)
    prec_c, rec_c, _ = precision_recall_curve(y_true, y_proba)
    fpr_ds, tpr_ds = _downsample_curve(fpr, tpr)
    rec_ds, prec_ds = _downsample_curve(rec_c[::-1], prec_c[::-1])

    return {
        "ACC": round(float(acc), 4),
        "Precision": round(float(prec), 4),
        "Recall": round(float(rec), 4),
        "F1": round(float(f1), 4),
        "F2": round(float(f2), 4),
        "AUC": round(float(roc_auc), 4),
        "PR_AUC": round(float(pr_auc), 4),
        "confusion_matrix": cm,
        "roc_curve": {"fpr": fpr_ds, "tpr": tpr_ds},
        "pr_curve": {"recall": rec_ds, "precision": prec_ds},
    }


def expected_calibration_error(y_true, y_proba, n_bins=10) -> float:
    """Compute Expected Calibration Error (ECE) across uniform probability bins."""
    y_true_arr = np.asarray(y_true)
    y_prob_arr = np.asarray(y_proba)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true_arr)
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        if i == n_bins - 1:
            mask = (y_prob_arr >= lo) & (y_prob_arr <= hi)
        else:
            mask = (y_prob_arr >= lo) & (y_prob_arr < hi)
        cnt = int(mask.sum())
        if cnt > 0:
            avg_conf = float(y_prob_arr[mask].mean())
            avg_acc = float(y_true_arr[mask].mean())
            ece += (cnt / n) * abs(avg_acc - avg_conf)
    return round(float(ece), 4)


def evaluate_calibration(y_true, y_raw_proba, y_cal_proba, n_bins=10) -> dict:
    """Compare raw vs calibrated probabilities using Brier score, ECE, and reliability curves."""
    brier_raw = brier_score_loss(y_true, y_raw_proba)
    brier_cal = brier_score_loss(y_true, y_cal_proba)
    ece_raw = expected_calibration_error(y_true, y_raw_proba, n_bins=n_bins)
    ece_cal = expected_calibration_error(y_true, y_cal_proba, n_bins=n_bins)

    frac_raw, mean_raw = calibration_curve(y_true, y_raw_proba, n_bins=n_bins, strategy="uniform")
    frac_cal, mean_cal = calibration_curve(y_true, y_cal_proba, n_bins=n_bins, strategy="uniform")

    return {
        "brier_raw": round(float(brier_raw), 4),
        "brier_calibrated": round(float(brier_cal), 4),
        "ece_raw": ece_raw,
        "ece_calibrated": ece_cal,
        "calibrated_auc": round(float(roc_auc_score(y_true, y_cal_proba)), 4),
        "calibrated_pr_auc": round(float(average_precision_score(y_true, y_cal_proba)), 4),
        "curve_raw": {
            "mean_predicted": [round(float(x), 4) for x in mean_raw],
            "fraction_positive": [round(float(x), 4) for x in frac_raw],
        },
        "curve_calibrated": {
            "mean_predicted": [round(float(x), 4) for x in mean_cal],
            "fraction_positive": [round(float(x), 4) for x in frac_cal],
        },
    }
