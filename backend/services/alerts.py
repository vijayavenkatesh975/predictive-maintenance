"""Alert generation, de-duplication, acknowledgment, and resolution service."""
import json
from pathlib import Path

from config import DB_PATH
from db import ensure_machine, get_connection, now_iso


def _create_alert_if_not_open(
    conn,
    machine_id: str,
    reading_id: int | None,
    severity: str,
    condition: str,
    message: str,
    sensor_snapshot: dict,
    probability: float | None,
    recommended_action: str,
) -> int | None:
    """Create a new alert only if there is no active 'open' alert for the same machine + condition."""
    existing = conn.execute(
        """
        SELECT id FROM alerts
        WHERE machine_id = ? AND condition = ? AND status = 'open'
        LIMIT 1
        """,
        (machine_id, condition),
    ).fetchone()
    if existing:
        return None

    cur = conn.execute(
        """
        INSERT INTO alerts (
            machine_id, reading_id, severity, condition, message,
            sensor_snapshot_json, probability, recommended_action, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)
        """,
        (
            machine_id,
            reading_id,
            severity,
            condition,
            message,
            json.dumps(sensor_snapshot),
            probability,
            recommended_action,
            now_iso(),
        ),
    )
    return cur.lastrowid


def evaluate_and_create_alerts(
    conn,
    machine_id: str,
    reading_id: int,
    prev_health_status: str | None,
    new_health_status: str,
    calibrated_prob: float,
    warning_threshold_pct: float,
    quality_status: str,
    quality_warnings: list[str],
    sensor_snapshot: dict,
    recommended_action: str,
) -> list[dict]:
    """Check transition, threshold crossing, and OOD conditions and emit de-duplicated alerts."""
    created = []
    prob_pct = calibrated_prob * 100.0

    # 1. Status transition: Healthy -> Warning
    if prev_health_status == "HEALTHY" and new_health_status == "WARNING":
        aid = _create_alert_if_not_open(
            conn,
            machine_id,
            reading_id,
            "WARNING",
            "TRANSITION_HEALTHY_TO_WARNING",
            f"{machine_id} transitioned from HEALTHY to WARNING ({prob_pct:.1f}% failure probability).",
            sensor_snapshot,
            calibrated_prob,
            recommended_action,
        )
        if aid:
            created.append({"id": aid, "condition": "TRANSITION_HEALTHY_TO_WARNING", "severity": "WARNING"})

    # 2. Status transition: Warning/Healthy -> Critical
    if new_health_status == "CRITICAL" and prev_health_status in ("HEALTHY", "WARNING", None):
        cond = "TRANSITION_WARNING_TO_CRITICAL" if prev_health_status == "WARNING" else "CRITICAL_THRESHOLD_CROSSED"
        aid = _create_alert_if_not_open(
            conn,
            machine_id,
            reading_id,
            "CRITICAL",
            cond,
            f"{machine_id} reached CRITICAL threshold ({prob_pct:.1f}% failure probability).",
            sensor_snapshot,
            calibrated_prob,
            recommended_action,
        )
        if aid:
            created.append({"id": aid, "condition": cond, "severity": "CRITICAL"})

    # 3. General threshold crossing above warning threshold (when not already logged by transition)
    if prob_pct > warning_threshold_pct and new_health_status == "WARNING" and prev_health_status != "HEALTHY":
        aid = _create_alert_if_not_open(
            conn,
            machine_id,
            reading_id,
            "WARNING",
            "WARNING_THRESHOLD_CROSSED",
            f"{machine_id} exceeds warning threshold ({prob_pct:.1f}% > {warning_threshold_pct:.0f}%).",
            sensor_snapshot,
            calibrated_prob,
            recommended_action,
        )
        if aid:
            created.append({"id": aid, "condition": "WARNING_THRESHOLD_CROSSED", "severity": "WARNING"})

    # 4. Out-of-distribution sensor reading
    if quality_status == "Outside Training Distribution":
        detail = quality_warnings[0] if quality_warnings else "Sensor values lie outside training range."
        aid = _create_alert_if_not_open(
            conn,
            machine_id,
            reading_id,
            "WARNING",
            "OUT_OF_TRAINING_DISTRIBUTION",
            f"{machine_id} reported out-of-distribution reading: {detail}",
            sensor_snapshot,
            calibrated_prob,
            "Verify sensor calibration; model extrapolation outside training bounds may be unreliable.",
        )
        if aid:
            created.append({"id": aid, "condition": "OUT_OF_TRAINING_DISTRIBUTION", "severity": "WARNING"})

    return created


def log_invalid_reading_alert(
    machine_id: str,
    errors: list[str],
    raw_payload: dict,
    db_path: Path = DB_PATH,
) -> int | None:
    """Create an alert when an incoming sensor/API reading is invalid or unavailable."""
    mid = str(machine_id or "UNKNOWN").strip() or "UNKNOWN"
    mtype = str(raw_payload.get("type", "M")).upper()
    if mtype not in ("L", "M", "H"):
        mtype = "M"
    with get_connection(db_path) as conn:
        ensure_machine(conn, mid, mtype, is_simulated=0)
        aid = _create_alert_if_not_open(
            conn,
            mid,
            None,
            "WARNING",
            "INVALID_OR_UNAVAILABLE_READING",
            f"{mid} submitted invalid/unavailable sensor reading: {'; '.join(errors)}",
            raw_payload if isinstance(raw_payload, dict) else {},
            None,
            "Inspect PLC/sensor payload formatting and sensor connectivity.",
        )
        conn.commit()
        return aid


def list_alerts(severity: str | None = None, status: str | None = None, machine_id: str | None = None, db_path: Path = DB_PATH) -> list[dict]:
    query = "SELECT * FROM alerts WHERE 1=1"
    params = []
    if severity:
        query += " AND severity = ?"
        params.append(severity.upper())
    if status:
        query += " AND status = ?"
        params.append(status.lower())
    if machine_id:
        query += " AND machine_id = ?"
        params.append(machine_id)
    query += " ORDER BY id DESC LIMIT 200"

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["sensor_snapshot"] = json.loads(d.pop("sensor_snapshot_json") or "{}")
            except Exception:
                d["sensor_snapshot"] = {}
            out.append(d)
        return out


def acknowledge_alert(alert_id: int, db_path: Path = DB_PATH) -> dict | None:
    ts = now_iso()
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        if not row:
            return None
        if row["status"] == "open":
            conn.execute(
                "UPDATE alerts SET status = 'acknowledged', acknowledged_at = ? WHERE id = ?",
                (ts, alert_id),
            )
            conn.commit()
        updated = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        return dict(updated)


def resolve_alert(alert_id: int, db_path: Path = DB_PATH) -> dict | None:
    ts = now_iso()
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        if not row:
            return None
        conn.execute(
            """
            UPDATE alerts
            SET status = 'resolved',
                acknowledged_at = COALESCE(acknowledged_at, ?),
                resolved_at = ?
            WHERE id = ?
            """,
            (ts, ts, alert_id),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        return dict(updated)
