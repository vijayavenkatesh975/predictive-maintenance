"""Unified prediction service shared by manual UI, simulator, and external sensor API."""
import json
from pathlib import Path
import joblib
import pandas as pd

from config import DB_PATH, FEATURES, MODELS_DIR, TYPE_MAP
from db import ensure_machine, get_connection, get_settings, now_iso
from services.alerts import evaluate_and_create_alerts, log_invalid_reading_alert
from services.data_quality import validate_and_assess_quality
from services.explain import ShapExplainerService
from services.recommendations import generate_recommendations


class PredictionService:
    """Single deterministic prediction pipeline for all input channels."""

    def __init__(self, models_dir: Path = MODELS_DIR, db_path: Path = DB_PATH):
        self.models_dir = models_dir
        self.db_path = db_path
        self._raw_model = None
        self._cal_model = None
        self._mode_models = {}
        self._metrics_meta = None
        self._version_meta = None
        self._explainer = ShapExplainerService(models_dir)

    def _load_artifacts(self):
        if self._raw_model is not None:
            return

        best_path = self.models_dir / "best_model.pkl"
        cal_path = self.models_dir / "calibrated_model.pkl"
        if not best_path.exists():
            raise FileNotFoundError(f"Missing model file {best_path}. Run ml/train.py first.")

        self._raw_model = joblib.load(best_path)
        self._cal_model = joblib.load(cal_path) if cal_path.exists() else None

        metrics_path = self.models_dir / "metrics.json"
        self._metrics_meta = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else {}

        version_path = self.models_dir / "model_version.json"
        self._version_meta = json.loads(version_path.read_text(encoding="utf-8")) if version_path.exists() else {}

        # Load ONLY failure mode classifiers marked reliable=True
        modes_meta = self._metrics_meta.get("failure_mode_models", {})
        for code, info in modes_meta.items():
            if info.get("trained") and info.get("reliable") and info.get("model_file"):
                mfile = self.models_dir / info["model_file"]
                if mfile.exists():
                    self._mode_models[code] = {
                        "name": info["name"],
                        "model": joblib.load(mfile),
                        "metrics": info,
                    }

    def analyze_and_store(
        self,
        payload: dict,
        is_simulated: bool = False,
        source: str = "manual",
        persist: bool = True,
    ) -> tuple[dict, int]:
        """Validate -> Convert C->K -> Data Quality -> Predict -> Calibrate -> SHAP -> Recommend -> Store -> Alerts."""
        self._load_artifacts()

        dq = validate_and_assess_quality(payload, self.models_dir)
        if not dq["valid"]:
            mid = payload.get("machine_id", "UNKNOWN") if isinstance(payload, dict) else "UNKNOWN"
            if persist and mid and mid != "MANUAL":
                log_invalid_reading_alert(str(mid), dq["errors"], payload if isinstance(payload, dict) else {}, self.db_path)
            return {
                "error": "; ".join(dq["errors"]),
                "errors": dq["errors"],
                "data_quality_status": "Invalid",
            }, 400

        conv = dq["converted"]
        machine_id = conv["machine_id"]
        mtype = conv["type"]

        row_values = [
            TYPE_MAP[mtype],
            conv["air_temp"],
            conv["process_temp"],
            conv["rotational_speed"],
            conv["torque"],
            conv["tool_wear"],
        ]
        row_df = pd.DataFrame([row_values], columns=FEATURES)

        # Raw model score and calibrated probability
        raw_score = round(float(self._raw_model.predict_proba(row_df)[0][1]), 4)
        if self._cal_model is not None:
            calibrated_prob = round(float(self._cal_model.predict_proba(row_df)[0][1]), 4)
        else:
            calibrated_prob = raw_score

        # Configurable thresholds from settings table
        settings = get_settings(self.db_path)
        healthy_max = float(settings.get("healthy_max_pct", 30))
        warning_max = float(settings.get("warning_max_pct", 60))

        prob_pct = calibrated_prob * 100.0
        if prob_pct > warning_max:
            health_status = "CRITICAL"
        elif prob_pct > healthy_max:
            health_status = "WARNING"
        else:
            health_status = "HEALTHY"

        predicted_label = 1 if prob_pct > healthy_max else 0
        predicted_result = "Potential Failure" if predicted_label == 1 else "Normal Operation"

        # SHAP explanation
        raw_feature_dict = {
            "Type": mtype,
            "Air temperature": conv["air_temp"],
            "Process temperature": conv["process_temp"],
            "Rotational speed": conv["rotational_speed"],
            "Torque": conv["torque"],
            "Tool wear": conv["tool_wear"],
        }
        shap_expl = self._explainer.explain(row_df, raw_feature_dict)

        # Per-mode probabilities ONLY for reliable modes; explain skipped/unreliable ones
        modes_meta = self._metrics_meta.get("failure_mode_models", {})
        mode_predictions = {}
        for code, info in modes_meta.items():
            if code in self._mode_models:
                m_prob = round(float(self._mode_models[code]["model"].predict_proba(row_df)[0][1]), 4)
                mode_predictions[code] = {
                    "name": info["name"],
                    "reliable": True,
                    "probability": m_prob,
                    "pr_auc": info.get("PR_AUC"),
                    "recall": info.get("Recall"),
                }
            else:
                mode_predictions[code] = {
                    "name": info.get("name", code),
                    "reliable": False,
                    "probability": None,
                    "reason": info.get("reason", "Insufficient support or test reliability."),
                }

        # Recommendations
        recs = generate_recommendations(
            conv, health_status, calibrated_prob, shap_expl, dq["status"]
        )

        model_name = self._version_meta.get("selected_model", self._metrics_meta.get("best", "RFC"))
        model_version = self._version_meta.get("model_version", "3.0.0")
        cal_method = self._version_meta.get("calibration_method", "sigmoid")
        ts = now_iso()

        reading_id = None
        prediction_id = None
        emitted_alerts = []

        if persist:
            with get_connection(self.db_path) as conn:
                ensure_machine(conn, machine_id, mtype, is_simulated=1 if is_simulated else 0)

                # Fetch previous health status for transition alerts
                prev_row = conn.execute(
                    "SELECT health_status FROM predictions WHERE machine_id = ? ORDER BY id DESC LIMIT 1",
                    (machine_id,),
                ).fetchone()
                prev_status = prev_row["health_status"] if prev_row else None

                cur_r = conn.execute(
                    """
                    INSERT INTO sensor_readings (
                        machine_id, type, air_temp, process_temp, rotational_speed,
                        torque, tool_wear, input_temp_unit, is_simulated, source, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        machine_id,
                        mtype,
                        conv["air_temp"],
                        conv["process_temp"],
                        conv["rotational_speed"],
                        conv["torque"],
                        conv["tool_wear"],
                        conv["temp_unit"],
                        1 if is_simulated else 0,
                        source,
                        ts,
                    ),
                )
                reading_id = cur_r.lastrowid

                cur_p = conn.execute(
                    """
                    INSERT INTO predictions (
                        reading_id, machine_id, raw_score, calibrated_prob, predicted_label,
                        health_status, model_name, model_version, data_quality_status,
                        quality_warnings_json, explanation_json, mode_probs_json,
                        recommendations_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        reading_id,
                        machine_id,
                        raw_score,
                        calibrated_prob,
                        predicted_label,
                        health_status,
                        model_name,
                        model_version,
                        dq["status"],
                        json.dumps(dq["warnings"]),
                        json.dumps(shap_expl),
                        json.dumps(mode_predictions),
                        json.dumps(recs),
                        ts,
                    ),
                )
                prediction_id = cur_p.lastrowid

                conn.execute(
                    "UPDATE machines SET type = ?, updated_at = ? WHERE machine_id = ?",
                    (mtype, ts, machine_id),
                )

                snapshot = {
                    "type": mtype,
                    "air_temp_k": conv["air_temp"],
                    "process_temp_k": conv["process_temp"],
                    "rotational_speed_rpm": conv["rotational_speed"],
                    "torque_nm": conv["torque"],
                    "tool_wear_min": conv["tool_wear"],
                }
                primary_action = recs["actions"][0] if recs["actions"] else "Inspect machine."
                emitted_alerts = evaluate_and_create_alerts(
                    conn=conn,
                    machine_id=machine_id,
                    reading_id=reading_id,
                    prev_health_status=prev_status,
                    new_health_status=health_status,
                    calibrated_prob=calibrated_prob,
                    warning_threshold_pct=healthy_max,
                    quality_status=dq["status"],
                    quality_warnings=dq["warnings"],
                    sensor_snapshot=snapshot,
                    recommended_action=primary_action,
                )
                conn.commit()

        response = {
            "prediction_id": prediction_id,
            "reading_id": reading_id,
            "timestamp": ts,
            "machine_id": machine_id,
            "type": mtype,
            "is_simulated": bool(is_simulated),
            "source": source,
            "inputs": conv,
            "raw_score": raw_score,
            "calibrated_probability": calibrated_prob,
            "failure_probability_pct": round(prob_pct, 2),
            "calibration_note": (
                f"Calibrated probability ({cal_method}) rescales SMOTE-inflated raw model output ({raw_score * 100:.1f}%) "
                f"to reflect real ~3.3% AI4I failure priors. This is an estimate from synthetic data, not a guaranteed breakdown."
            ),
            "predicted_label": predicted_label,
            "predicted_result": predicted_result,
            "health_status": health_status,
            "thresholds_used": {
                "healthy_max_pct": healthy_max,
                "warning_max_pct": warning_max,
                "note": "Application-level demonstration thresholds (editable in Settings), not universal industrial safety limits.",
            },
            "model_info": {
                "selected_model": model_name,
                "model_version": model_version,
                "calibration_method": cal_method,
            },
            "data_quality": {
                "status": dq["status"],
                "warnings": dq["warnings"],
                "sensor_analysis": dq["sensor_analysis"],
            },
            "explanation": shap_expl,
            "failure_modes": mode_predictions,
            "recommendations": recs,
            "alerts_triggered": emitted_alerts,
        }
        return response, 200
