"""Dynamic analytics calculations directly from SQLite records and model metadata."""
import json
from pathlib import Path
import numpy as np

from config import DB_PATH, MODELS_DIR
from db import get_connection


def compute_analytics(db_path: Path = DB_PATH, models_dir: Path = MODELS_DIR) -> dict:
    """Compute summary cards, 10 dynamic chart datasets, and insight sentences from SQLite."""
    with get_connection(db_path) as conn:
        total_machines = conn.execute("SELECT COUNT(*) FROM machines").fetchone()[0]
        total_readings = conn.execute("SELECT COUNT(*) FROM sensor_readings").fetchone()[0]
        total_predictions = conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
        total_pred_failures = conn.execute(
            "SELECT COUNT(*) FROM predictions WHERE predicted_label = 1"
        ).fetchone()[0]
        avg_prob_row = conn.execute("SELECT AVG(calibrated_prob) FROM predictions").fetchone()[0]
        avg_prob = round(float(avg_prob_row or 0.0), 4)
        open_alerts = conn.execute("SELECT COUNT(*) FROM alerts WHERE status = 'open'").fetchone()[0]

        # Latest prediction per machine
        latest_rows = conn.execute(
            """
            SELECT p.machine_id, m.type, m.is_simulated, p.calibrated_prob, p.raw_score,
                   p.health_status, p.data_quality_status, p.mode_probs_json, p.created_at,
                   sr.air_temp, sr.process_temp, sr.rotational_speed, sr.torque, sr.tool_wear
            FROM predictions p
            INNER JOIN (
                SELECT machine_id, MAX(id) AS max_id
                FROM predictions
                GROUP BY machine_id
            ) lp ON p.id = lp.max_id
            INNER JOIN machines m ON p.machine_id = m.machine_id
            INNER JOIN sensor_readings sr ON p.reading_id = sr.id
            ORDER BY p.calibrated_prob DESC
            """
        ).fetchall()

        health_counts = {"HEALTHY": 0, "WARNING": 0, "CRITICAL": 0}
        for r in latest_rows:
            st = r["health_status"]
            if st in health_counts:
                health_counts[st] += 1

        summary = {
            "total_machines": int(total_machines),
            "total_readings": int(total_readings),
            "total_predictions": int(total_predictions),
            "healthy_machines": health_counts["HEALTHY"],
            "warning_machines": health_counts["WARNING"],
            "critical_machines": health_counts["CRITICAL"],
            "total_predicted_failures": int(total_pred_failures),
            "avg_probability": avg_prob,
            "avg_probability_pct": round(avg_prob * 100.0, 2),
            "open_alerts": int(open_alerts),
        }

        # Check sufficiency
        has_enough_data = total_predictions >= 3

        # Chart 1: Health Distribution
        health_distribution = {
            "labels": ["Healthy", "Warning", "Critical"],
            "values": [health_counts["HEALTHY"], health_counts["WARNING"], health_counts["CRITICAL"]],
        }

        # Chart 2: Failure vs Non-Failure Predictions
        normal_preds = int(total_predictions - total_pred_failures)
        failure_vs_non_failure = {
            "labels": ["Normal Operation (0)", "Potential Failure (1)"],
            "values": [normal_preds, int(total_pred_failures)],
        }

        # Chart 3: Failure Probability Distribution (10% bins)
        all_probs = [
            float(r[0]) for r in conn.execute("SELECT calibrated_prob FROM predictions").fetchall()
        ]
        prob_bins = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0001]
        prob_labels = [f"{i*10}-{(i+1)*10}%" for i in range(10)]
        prob_hist = np.histogram(all_probs, bins=prob_bins)[0].tolist() if all_probs else [0] * 10
        probability_distribution = {"labels": prob_labels, "values": [int(v) for v in prob_hist]}

        # Charts 4, 5, 6: Recent sensor trends (last 40 readings chronologically)
        trend_rows = conn.execute(
            """
            SELECT sr.id, sr.machine_id, sr.air_temp, sr.process_temp, sr.rotational_speed,
                   sr.torque, sr.tool_wear, sr.created_at
            FROM sensor_readings sr
            ORDER BY sr.id DESC
            LIMIT 40
            """
        ).fetchall()
        trend_rows = list(reversed(trend_rows))
        trend_labels = [f"{r['created_at'][11:19]} ({r['machine_id']})" for r in trend_rows]

        temperature_trends = {
            "labels": trend_labels,
            "air_temp": [round(float(r["air_temp"]), 2) for r in trend_rows],
            "process_temp": [round(float(r["process_temp"]), 2) for r in trend_rows],
        }
        torque_trends = {
            "labels": trend_labels,
            "torque": [round(float(r["torque"]), 2) for r in trend_rows],
        }
        speed_trends = {
            "labels": trend_labels,
            "rotational_speed": [round(float(r["rotational_speed"]), 1) for r in trend_rows],
        }

        # Chart 7: Tool Wear Distribution
        all_wear = [float(r[0]) for r in conn.execute("SELECT tool_wear FROM sensor_readings").fetchall()]
        wear_bins = [-0.01, 50, 100, 150, 200, 250, 10000]
        wear_labels = ["0–50m", "51–100m", "101–150m", "151–200m", "201–250m", ">250m"]
        wear_hist = np.histogram(all_wear, bins=wear_bins)[0].tolist() if all_wear else [0] * 6
        tool_wear_distribution = {"labels": wear_labels, "values": [int(v) for v in wear_hist]}

        # Chart 8: Machine-wise Risk Comparison
        machine_wise_risk = {
            "labels": [r["machine_id"] for r in latest_rows],
            "values": [round(float(r["calibrated_prob"]) * 100.0, 2) for r in latest_rows],
            "statuses": [r["health_status"] for r in latest_rows],
        }

        # Chart 9: Daily Prediction Activity
        daily_rows = conn.execute(
            """
            SELECT substr(created_at, 1, 10) AS day,
                   COUNT(*) AS total,
                   SUM(predicted_label) AS failures
            FROM predictions
            GROUP BY day
            ORDER BY day ASC
            LIMIT 30
            """
        ).fetchall()
        daily_activity = {
            "labels": [r["day"] for r in daily_rows],
            "total": [int(r["total"]) for r in daily_rows],
            "failures": [int(r["failures"] or 0) for r in daily_rows],
        }

        # Chart 10: Failure Mode Distribution (only reliable modes, computed from SQLite predictions)
        metrics_path = models_dir / "metrics.json"
        reliable_modes = {}
        if metrics_path.exists():
            mdata = json.loads(metrics_path.read_text(encoding="utf-8"))
            for code, info in mdata.get("failure_mode_models", {}).items():
                if info.get("reliable"):
                    reliable_modes[code] = info.get("name", code)

        mode_avg_sums = {code: 0.0 for code in reliable_modes}
        mode_elevated_counts = {code: 0 for code in reliable_modes}
        mode_n = 0
        for row in conn.execute("SELECT mode_probs_json FROM predictions").fetchall():
            try:
                mp = json.loads(row["mode_probs_json"])
                mode_n += 1
                for code in reliable_modes:
                    p_val = mp.get(code, {}).get("probability")
                    if p_val is not None:
                        mode_avg_sums[code] += float(p_val)
                        if float(p_val) >= 0.5:
                            mode_elevated_counts[code] += 1
            except Exception:
                pass

        failure_mode_distribution = {
            "available": bool(reliable_modes and mode_n > 0),
            "labels": [f"{code} ({name})" for code, name in reliable_modes.items()],
            "elevated_counts": [mode_elevated_counts[c] for c in reliable_modes],
            "avg_prob_pct": [round((mode_avg_sums[c] / max(mode_n, 1)) * 100.0, 2) for c in reliable_modes],
            "note": (
                "Showing only failure modes whose classifiers passed test-set reliability criteria (TWF and RNF excluded due to sparse positive support)."
                if reliable_modes
                else "Insufficient reliable failure-mode predictions in SQLite."
            ),
        }

        # Dynamic analytical insights from SQLite
        insights = []
        if not has_enough_data:
            insights.append({
                "type": "info",
                "text": (
                    f"Insufficient historical data ({total_predictions} prediction(s) stored). "
                    "Submit manual readings or run the live simulator to generate trend insights."
                ),
            })
        else:
            if latest_rows:
                top_m = latest_rows[0]
                insights.append({
                    "type": "risk",
                    "text": (
                        f"Machine {top_m['machine_id']} currently carries the highest predicted failure risk "
                        f"at {float(top_m['calibrated_prob']) * 100:.1f}% ({top_m['health_status']})."
                    ),
                })

            need_insp = health_counts["WARNING"] + health_counts["CRITICAL"]
            insights.append({
                "type": "inspection",
                "text": (
                    f"{need_insp} machine(s) currently exceed the Healthy demonstration threshold "
                    f"({health_counts['WARNING']} Warning, {health_counts['CRITICAL']} Critical)."
                ),
            })

            # Detect rising tool wear per machine across its last 5 readings
            machines_rising = []
            for r in latest_rows:
                mid = r["machine_id"]
                w_rows = conn.execute(
                    "SELECT tool_wear FROM sensor_readings WHERE machine_id = ? ORDER BY id DESC LIMIT 5",
                    (mid,),
                ).fetchall()
                if len(w_rows) >= 3:
                    oldest_w = float(w_rows[-1]["tool_wear"])
                    newest_w = float(w_rows[0]["tool_wear"])
                    if newest_w - oldest_w >= 4.0:
                        machines_rising.append(f"{mid} (+{newest_w - oldest_w:.1f} min)")
            if machines_rising:
                insights.append({
                    "type": "wear",
                    "text": f"Tool wear is actively climbing for: {', '.join(machines_rising[:4])}.",
                })

            # Period-over-period probability trend across recent vs prior predictions
            if total_predictions >= 6:
                half = min(total_predictions // 2, 20)
                recent_p = conn.execute(
                    "SELECT AVG(calibrated_prob) FROM (SELECT calibrated_prob FROM predictions ORDER BY id DESC LIMIT ?)",
                    (half,),
                ).fetchone()[0]
                prior_p = conn.execute(
                    """
                    SELECT AVG(calibrated_prob) FROM (
                        SELECT calibrated_prob FROM predictions ORDER BY id DESC LIMIT ? OFFSET ?
                    )
                    """,
                    (half, half),
                ).fetchone()[0]
                if recent_p is not None and prior_p is not None:
                    diff_pct = (float(recent_p) - float(prior_p)) * 100.0
                    direction = "increased" if diff_pct > 0.5 else ("decreased" if diff_pct < -0.5 else "remained stable")
                    insights.append({
                        "type": "trend",
                        "text": (
                            f"Average predicted failure probability {direction} ({float(recent_p)*100:.2f}% over the last {half} "
                            f"readings vs {float(prior_p)*100:.2f}% in the preceding {half} readings)."
                        ),
                    })
            else:
                insights.append({
                    "type": "info",
                    "text": "Insufficient historical depth for period-over-period risk comparison (need at least 6 readings).",
                })

            if open_alerts > 0:
                insights.append({
                    "type": "alert",
                    "text": f"There are currently {open_alerts} open alert(s) awaiting operator acknowledgment or resolution.",
                })

    return {
        "summary": summary,
        "has_enough_data": has_enough_data,
        "charts": {
            "health_distribution": health_distribution,
            "failure_vs_non_failure": failure_vs_non_failure,
            "probability_distribution": probability_distribution,
            "temperature_trends": temperature_trends,
            "torque_trends": torque_trends,
            "speed_trends": speed_trends,
            "tool_wear_distribution": tool_wear_distribution,
            "machine_wise_risk": machine_wise_risk,
            "daily_activity": daily_activity,
            "failure_mode_distribution": failure_mode_distribution,
        },
        "insights": insights,
        "dataset_note": "All figures computed dynamically from SQLite records and trained model evaluations (UCI AI4I 2020 synthetic dataset).",
    }
