"""Per-prediction SHAP explainability service using TreeExplainer."""
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import shap

from config import FEATURE_UNITS, FEATURES, MODELS_DIR


class ShapExplainerService:
    """Computes per-prediction signed SHAP contributions for tree-based pipelines."""

    def __init__(self, models_dir: Path = MODELS_DIR):
        self.models_dir = models_dir
        self._explainer = None
        self._scaler = None
        self._explained_model_name = None
        self._note = ""

    def _init_if_needed(self):
        if self._explainer is not None:
            return

        version_file = self.models_dir / "model_version.json"
        selected_name = "RFC"
        if version_file.exists():
            selected_name = json.loads(version_file.read_text(encoding="utf-8")).get("selected_model", "RFC")

        pipe = joblib.load(self.models_dir / "best_model.pkl")
        clf = pipe.named_steps.get("clf") if hasattr(pipe, "named_steps") else None
        clf_cls_name = type(clf).__name__ if clf is not None else ""

        if "RandomForest" in clf_cls_name or "XGB" in clf_cls_name:
            target_pipe = pipe
            self._explained_model_name = selected_name
            self._note = f"SHAP TreeExplainer computed directly on the deployed {selected_name} tree ensemble."
        else:
            # Fallback to best available tree-based pipeline if selected model is non-tree (e.g. KNN/SVC)
            for candidate_name, fname in [("RFC", "rfc.pkl"), ("XGB", "xgb.pkl")]:
                p = self.models_dir / fname
                if p.exists():
                    target_pipe = joblib.load(p)
                    self._explained_model_name = candidate_name
                    self._note = (
                        f"Deployed model ({selected_name}) is not tree-based; "
                        f"SHAP TreeExplainer explanations are computed from the {candidate_name} tree ensemble."
                    )
                    break
            else:
                raise RuntimeError("No tree-based model found for SHAP TreeExplainer.")

        self._scaler = target_pipe.named_steps["scale"]
        self._explainer = shap.TreeExplainer(target_pipe.named_steps["clf"])

    def explain(self, row_df: pd.DataFrame, raw_values: dict) -> dict:
        """Compute signed SHAP values for one observation DataFrame (columns=FEATURES)."""
        self._init_if_needed()

        X_scaled = self._scaler.transform(row_df[FEATURES])
        shap_raw = self._explainer.shap_values(X_scaled)

        # Normalize SHAP output across RandomForest (3D/list) and XGBoost (2D)
        if isinstance(shap_raw, list):
            vals = np.asarray(shap_raw[1])[0]
        else:
            arr = np.asarray(shap_raw)
            if arr.ndim == 3:
                vals = arr[0, :, 1]
            elif arr.ndim == 2:
                vals = arr[0, :]
            else:
                vals = arr.flatten()

        items = []
        abs_sum = float(np.sum(np.abs(vals))) or 1.0
        for feat, sv in zip(FEATURES, vals):
            sv_float = float(sv)
            direction = "increases" if sv_float > 0.0005 else ("decreases" if sv_float < -0.0005 else "neutral")
            share_pct = round(abs(sv_float) / abs_sum * 100.0, 1)
            unit = FEATURE_UNITS.get(feat, "")
            val_display = raw_values.get(feat, "")

            if direction == "increases":
                sentence = f"{feat} ({val_display} {unit}) pushes predicted failure risk UP (SHAP {sv_float:+.3f}, {share_pct}% share)."
            elif direction == "decreases":
                sentence = f"{feat} ({val_display} {unit}) pulls predicted failure risk DOWN (SHAP {sv_float:+.3f}, {share_pct}% share)."
            else:
                sentence = f"{feat} ({val_display} {unit}) has minimal influence on this prediction (SHAP {sv_float:+.3f})."

            items.append({
                "feature": feat,
                "value": val_display,
                "unit": unit,
                "contribution": round(sv_float, 4),
                "abs_share_pct": share_pct,
                "direction": direction,
                "sentence": sentence,
            })

        items.sort(key=lambda x: abs(x["contribution"]), reverse=True)
        top_drivers = [x["feature"] for x in items[:3]]
        summary = (
            f"Primary drivers influencing this prediction ({self._explained_model_name}): "
            f"{', '.join(top_drivers)}."
        )

        return {
            "method": "SHAP TreeExplainer",
            "explained_by_model": self._explained_model_name,
            "note": self._note,
            "summary": summary,
            "top_features": items,
        }
