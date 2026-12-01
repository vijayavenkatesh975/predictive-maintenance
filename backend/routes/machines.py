"""Machine management, detail telemetry, comparison, and maintenance logs routes."""
import json
from flask import Blueprint, current_app, jsonify, request

from config import TYPE_MAP
from db import get_connection, now_iso
from services.simulator import PROFILES

machines_bp = Blueprint("machines", __name__, url_prefix="/api/machines")


@machines_bp.route("", methods=["GET"])
def list_machines():
    db_path = current_app.config["DB_PATH"]
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT m.*,
                   p.calibrated_prob, p.raw_score, p.health_status, p.data_quality_status,
                   p.created_at AS last_reading_at,
                   sr.air_temp, sr.process_temp, sr.rotational_speed, sr.torque, sr.tool_wear, sr.is_simulated AS reading_simulated,
                   (SELECT COUNT(*) FROM alerts a WHERE a.machine_id = m.machine_id AND a.status = 'open') AS open_alerts
            FROM machines m
            LEFT JOIN predictions p ON p.id = (
                SELECT MAX(id) FROM predictions WHERE machine_id = m.machine_id
            )
            LEFT JOIN sensor_readings sr ON p.reading_id = sr.id
            ORDER BY m.is_simulated DESC, m.machine_id ASC
            """
        ).fetchall()
        return jsonify({"machines": [dict(r) for r in rows]})


@machines_bp.route("", methods=["POST"])
def create_machine():
    data = request.get_json(silent=True) or {}
    mid = str(data.get("machine_id", "")).strip()
    name = str(data.get("name", "")).strip() or mid
    mtype = str(data.get("type", "M")).strip().upper()
    location = str(data.get("location", "Shop Floor")).strip() or "Shop Floor"
    profile = str(data.get("profile", "healthy")).strip()
    is_sim = 1 if data.get("is_simulated") else 0

    if not mid:
        return jsonify({"error": "machine_id is required."}), 400
    if mtype not in TYPE_MAP:
        return jsonify({"error": "type must be L, M, or H."}), 400
    if profile not in PROFILES:
        profile = "healthy"

    ts = now_iso()
    db_path = current_app.config["DB_PATH"]
    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT machine_id FROM machines WHERE machine_id = ?", (mid,)).fetchone()
        if existing:
            return jsonify({"error": f"Machine '{mid}' already exists."}), 409
        conn.execute(
            """
            INSERT INTO machines (machine_id, name, type, location, profile, status, is_simulated, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?)
            """,
            (mid, name, mtype, location, profile, is_sim, ts, ts),
        )
        conn.commit()
    return jsonify({"ok": True, "machine_id": mid}), 201


@machines_bp.route("/<mid>", methods=["PUT"])
def update_machine(mid):
    data = request.get_json(silent=True) or {}
    db_path = current_app.config["DB_PATH"]
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM machines WHERE machine_id = ?", (mid,)).fetchone()
        if not row:
            return jsonify({"error": "Machine not found."}), 404

        name = str(data.get("name", row["name"])).strip() or row["name"]
        mtype = str(data.get("type", row["type"])).strip().upper()
        if mtype not in TYPE_MAP:
            return jsonify({"error": "type must be L, M, or H."}), 400
        location = str(data.get("location", row["location"])).strip() or row["location"]
        profile = str(data.get("profile", row["profile"])).strip()
        if profile not in PROFILES:
            profile = row["profile"]
        status = str(data.get("status", row["status"])).strip()
        if status not in ("active", "inactive", "maintenance"):
            status = row["status"]

        conn.execute(
            """
            UPDATE machines
            SET name = ?, type = ?, location = ?, profile = ?, status = ?, updated_at = ?
            WHERE machine_id = ?
            """,
            (name, mtype, location, profile, status, now_iso(), mid),
        )
        conn.commit()
    return jsonify({"ok": True, "machine_id": mid})


@machines_bp.route("/<mid>", methods=["GET"])
def machine_detail(mid):
    limit = min(max(int(request.args.get("limit", 50)), 5), 200)
    db_path = current_app.config["DB_PATH"]
    with get_connection(db_path) as conn:
        machine = conn.execute("SELECT * FROM machines WHERE machine_id = ?", (mid,)).fetchone()
        if not machine:
            return jsonify({"error": "Machine not found."}), 404

        rows = conn.execute(
            """
            SELECT sr.id AS reading_id, sr.air_temp, sr.process_temp, sr.rotational_speed,
                   sr.torque, sr.tool_wear, sr.is_simulated, sr.source, sr.created_at,
                   p.id AS prediction_id, p.raw_score, p.calibrated_prob, p.health_status,
                   p.data_quality_status, p.recommendations_json
            FROM sensor_readings sr
            LEFT JOIN predictions p ON p.reading_id = sr.id
            WHERE sr.machine_id = ?
            ORDER BY sr.id DESC
            LIMIT ?
            """,
            (mid, limit),
        ).fetchall()
        chronological = [dict(r) for r in reversed(rows)]

        logs = conn.execute(
            "SELECT * FROM maintenance_logs WHERE machine_id = ? ORDER BY id DESC LIMIT 20",
            (mid,),
        ).fetchall()

        alerts = conn.execute(
            "SELECT * FROM alerts WHERE machine_id = ? ORDER BY id DESC LIMIT 20",
            (mid,),
        ).fetchall()

        return jsonify({
            "machine": dict(machine),
            "history": chronological,
            "latest": chronological[-1] if chronological else None,
            "maintenance_logs": [dict(l) for l in logs],
            "alerts": [dict(a) for a in alerts],
        })


@machines_bp.route("/<mid>/maintenance", methods=["POST"])
def add_maintenance_log(mid):
    data = request.get_json(silent=True) or {}
    action = str(data.get("action_taken", "")).strip()
    if not action:
        return jsonify({"error": "action_taken is required."}), 400
    notes = str(data.get("notes", "")).strip()
    by = str(data.get("performed_by", "Operator")).strip() or "Operator"

    db_path = current_app.config["DB_PATH"]
    with get_connection(db_path) as conn:
        m = conn.execute("SELECT machine_id FROM machines WHERE machine_id = ?", (mid,)).fetchone()
        if not m:
            return jsonify({"error": "Machine not found."}), 404
        conn.execute(
            "INSERT INTO maintenance_logs (machine_id, action_taken, notes, performed_by, created_at) VALUES (?, ?, ?, ?, ?)",
            (mid, action, notes, by, now_iso()),
        )
        conn.commit()
    return jsonify({"ok": True}), 201


@machines_bp.route("/compare", methods=["GET"])
def compare_machines():
    ids_raw = request.args.get("ids", "")
    mids = [x.strip() for x in ids_raw.split(",") if x.strip()]
    if len(mids) < 2:
        return jsonify({"error": "Select at least two machine IDs via ?ids=M1,M2."}), 400

    db_path = current_app.config["DB_PATH"]
    items = []
    with get_connection(db_path) as conn:
        for mid in mids:
            machine = conn.execute("SELECT * FROM machines WHERE machine_id = ?", (mid,)).fetchone()
            if not machine:
                continue
            latest = conn.execute(
                """
                SELECT sr.air_temp, sr.process_temp, sr.rotational_speed, sr.torque, sr.tool_wear, sr.created_at,
                       p.calibrated_prob, p.raw_score, p.health_status, p.data_quality_status
                FROM predictions p
                INNER JOIN sensor_readings sr ON p.reading_id = sr.id
                WHERE p.machine_id = ?
                ORDER BY p.id DESC LIMIT 1
                """,
                (mid,),
            ).fetchone()

            counts = conn.execute(
                """
                SELECT COUNT(*) AS total_predictions,
                       SUM(CASE WHEN health_status = 'WARNING' THEN 1 ELSE 0 END) AS warning_count,
                       SUM(CASE WHEN health_status = 'CRITICAL' THEN 1 ELSE 0 END) AS critical_count,
                       AVG(calibrated_prob) AS avg_prob
                FROM predictions WHERE machine_id = ?
                """,
                (mid,),
            ).fetchone()

            alert_counts = conn.execute(
                """
                SELECT COUNT(*) AS total_alerts,
                       SUM(CASE WHEN severity = 'WARNING' THEN 1 ELSE 0 END) AS warning_alerts,
                       SUM(CASE WHEN severity = 'CRITICAL' THEN 1 ELSE 0 END) AS critical_alerts
                FROM alerts WHERE machine_id = ?
                """,
                (mid,),
            ).fetchone()

            trend_rows = conn.execute(
                """
                SELECT p.calibrated_prob, sr.torque, sr.tool_wear, sr.rotational_speed, sr.created_at
                FROM predictions p
                INNER JOIN sensor_readings sr ON p.reading_id = sr.id
                WHERE p.machine_id = ?
                ORDER BY p.id DESC LIMIT 20
                """,
                (mid,),
            ).fetchall()

            items.append({
                "machine": dict(machine),
                "latest": dict(latest) if latest else None,
                "stats": {
                    "total_predictions": int(counts["total_predictions"] or 0),
                    "warning_predictions": int(counts["warning_count"] or 0),
                    "critical_predictions": int(counts["critical_count"] or 0),
                    "avg_probability": round(float(counts["avg_prob"] or 0.0), 4),
                    "warning_alerts": int(alert_counts["warning_alerts"] or 0),
                    "critical_alerts": int(alert_counts["critical_alerts"] or 0),
                },
                "trend": [dict(t) for t in reversed(trend_rows)],
            })

    return jsonify({"comparison": items})
