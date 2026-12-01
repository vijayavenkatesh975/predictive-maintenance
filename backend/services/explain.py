"""Fast plain-language explanation service using SHAP TreeExplainer + dataset reference context."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import shap

from config import FEATURES, MODELS_DIR

TYPE_LABELS = {"L": "Light", "M": "Medium", "H": "Heavy"}


class ExplainService:
    """Explains a single prediction in plain 6th-grade English."""

    def __init__(self, scaler, clf, models_dir: Path = MODELS_DIR):
        self.scaler = scaler
        self.explainer = shap.TreeExplainer(clf)
        stats_path = models_dir / "training_stats.json"
        self.stats = (
            json.loads(stats_path.read_text(encoding="utf-8")).get("features", {})
            if stats_path.exists()
            else {}
        )

    def _plain_factor(self, feat: str, val, direction: str) -> dict:
        if feat == "Tool wear":
            v = int(round(float(val)))
            if direction == "increases":
                msg = f"Tool usage is high ({v} min)" if v >= 180 else f"Tool usage adds wear risk ({v} min)"
            else:
                msg = f"Tool is still fairly fresh ({v} min)"
            return {"label": "Tool usage", "message": msg}

        if feat == "Torque":
            v = round(float(val), 1)
            if direction == "increases":
                msg = f"Machine is working extra hard ({v:g} Nm)" if v >= 52 else f"Work load is a bit low ({v:g} Nm)"
            else:
                msg = f"Work load is in a comfortable range ({v:g} Nm)"
            return {"label": "Work load", "message": msg}

        if feat == "Rotational speed":
            v = int(round(float(val)))
            if direction == "increases":
                msg = f"Spinning speed is unusually low ({v} rpm)" if v < 1380 else f"Spinning speed is very high ({v} rpm)"
            else:
                msg = f"Spinning speed is steady ({v} rpm)"
            return {"label": "Spinning speed", "message": msg}

        if feat == "Process temperature":
            v = round(float(val), 1)
            if direction == "increases":
                msg = f"Working temperature is high ({v:g} K)"
            else:
                msg = f"Working temperature looks normal ({v:g} K)"
            return {"label": "Working temperature", "message": msg}

        if feat == "Air temperature":
            v = round(float(val), 1)
            if direction == "increases":
                msg = f"Room temperature is warm ({v:g} K)"
            else:
                msg = f"Room temperature is normal ({v:g} K)"
            return {"label": "Room temperature", "message": msg}

        # Type
        t_word = TYPE_LABELS.get(str(val), str(val))
        if direction == "increases":
            msg = f"Machine quality grade ({t_word}) sees more wear under heavy loads"
        else:
            msg = f"Machine quality grade ({t_word}) helps keep risk lower"
        return {"label": "Machine type", "message": msg}

    def explain(self, row_df: pd.DataFrame, raw_inputs: dict, level: str) -> list[dict]:
        """Return top 2-3 plain-language factors explaining the prediction."""
        X_scaled = self.scaler.transform(row_df[FEATURES])
        shap_raw = self.explainer.shap_values(X_scaled)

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

        raw_map = {
            "Type": raw_inputs["type"],
            "Air temperature": raw_inputs["air_temp"],
            "Process temperature": raw_inputs["process_temp"],
            "Rotational speed": raw_inputs["rpm"],
            "Torque": raw_inputs["torque"],
            "Tool wear": raw_inputs["tool_wear"],
        }

        scored = []
        for feat, sv in zip(FEATURES, vals):
            sv_f = float(sv)
            direction = "increases" if sv_f > 0.001 else "decreases"
            scored.append((feat, sv_f, direction))

        if level in ("watch", "danger"):
            # Prioritize top factors pushing risk UP
            positives = [s for s in scored if s[1] > 0.001]
            positives.sort(key=lambda x: x[1], reverse=True)
            chosen = positives[:3]
            if not chosen:
                scored.sort(key=lambda x: abs(x[1]), reverse=True)
                chosen = scored[:3]
        else:
            # For SAFE results, show reassuring top factors keeping risk low
            negatives = [s for s in scored if s[1] <= 0.001]
            negatives.sort(key=lambda x: x[1])
            chosen = negatives[:3] if negatives else sorted(scored, key=lambda x: abs(x[1]), reverse=True)[:3]

        return [self._plain_factor(f, raw_map[f], d) for f, _, d in chosen]
