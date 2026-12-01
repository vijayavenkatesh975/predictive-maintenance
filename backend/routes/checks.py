"""Saved machine check CRUD and CSV export routes."""
import csv
import io
import json
from flask import Blueprint, Response, current_app, jsonify, request

from db import get_connection, now_iso

checks_bp = Blueprint("checks", __name__, url_prefix="/api/checks")


@checks_bp.route("", methods=["POST"])
def save_check():
    """Run predictor on inputs and save an explicit check record in SQLite."""
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"error": "Please send valid JSON sensor values."}), 400

    predictor = current_app.extensions["predictor"]
    res, code = predictor.predict(payload)
    if code != 200:
        return jsonify(res), code

    inp = res["inputs"]
    causes = res["likely_causes"]
    main_problem = causes[0]["plain_name"] if causes else (
        "No specific problem detected" if res["level"] == "safe" else "Elevated wear or load"
    )
    ts = now_iso()
    db_path = current_app.config["DB_PATH"]

    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO checks (
                created_at, machine_name, type, air_temp, process_temp, rpm, torque,
                tool_wear, input_temp_unit, risk_percent, level, headline, main_problem,
                likely_causes_json, top_factors_json, disclaimer
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ts,
                inp["machine_name"],
                inp["type"],
                inp["air_temp"],
                inp["process_temp"],
                inp["rpm"],
                inp["torque"],
                inp["tool_wear"],
                inp["temp_unit"],
                res["risk_percent"],
                res["level"],
                res["headline"],
                main_problem,
                json.dumps(causes),
                json.dumps(res["top_factors"]),
                res["disclaimer"],
            ),
        )
        conn.commit()
        check_id = cur.lastrowid

    res["id"] = check_id
    res["created_at"] = ts
    res["main_problem"] = main_problem
    return jsonify(res), 201


@checks_bp.route("", methods=["GET"])
def list_checks():
    """List saved checks with search, level filter, and pagination."""
    q = str(request.args.get("q", "")).strip()
    level = str(request.args.get("level", "")).strip().lower()
    try:
        limit = min(max(int(request.args.get("limit", 50)), 1), 200)
        offset = max(int(request.args.get("offset", 0)), 0)
    except ValueError:
        return jsonify({"error": "Invalid pagination parameters."}), 400

    where = ["1=1"]
    params = []
    if q:
        where.append("(machine_name LIKE ? OR main_problem LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%"])
    if level in ("safe", "watch", "danger"):
        where.append("level = ?")
        params.append(level)

    where_sql = " AND ".join(where)
    db_path = current_app.config["DB_PATH"]

    with get_connection(db_path) as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM checks WHERE {where_sql}", params).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT id, created_at, machine_name, type, air_temp, process_temp, rpm, torque,
                   tool_wear, input_temp_unit, risk_percent, level, headline, main_problem
            FROM checks
            WHERE {where_sql}
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            params + [limit, offset],
        ).fetchall()

        return jsonify({
            "total": int(total),
            "limit": limit,
            "offset": offset,
            "checks": [dict(r) for r in rows],
        }), 200


@checks_bp.route("/<int:check_id>", methods=["GET"])
def get_check(check_id: int):
    db_path = current_app.config["DB_PATH"]
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM checks WHERE id = ?", (check_id,)).fetchone()
        if not row:
            return jsonify({"error": "Check record not found."}), 404
        r = dict(row)
        return jsonify({
            "id": r["id"],
            "created_at": r["created_at"],
            "risk_percent": r["risk_percent"],
            "level": r["level"],
            "status_label": r["level"].upper(),
            "headline": r["headline"],
            "main_problem": r["main_problem"],
            "likely_causes": json.loads(r["likely_causes_json"]),
            "top_factors": json.loads(r["top_factors_json"]),
            "disclaimer": r["disclaimer"],
            "inputs": {
                "machine_name": r["machine_name"],
                "type": r["type"],
                "air_temp": r["air_temp"],
                "process_temp": r["process_temp"],
                "rpm": r["rpm"],
                "torque": r["torque"],
                "tool_wear": r["tool_wear"],
                "temp_unit": r["input_temp_unit"],
            },
        }), 200


@checks_bp.route("", methods=["DELETE"])
def clear_checks():
    db_path = current_app.config["DB_PATH"]
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM checks")
        conn.commit()
    return jsonify({"ok": True}), 200


@checks_bp.route("/export.csv", methods=["GET"])
def export_checks_csv():
    db_path = current_app.config["DB_PATH"]
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, machine_name, type, air_temp, process_temp, rpm, torque,
                   tool_wear, risk_percent, level, headline, main_problem
            FROM checks
            ORDER BY id DESC
            """
        ).fetchall()

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([
        "id",
        "date",
        "machine_name",
        "Machine quality grade (Type [L/M/H])",
        "Room temperature around the machine (Air temperature [K])",
        "Machine's working temperature (Process temperature [K])",
        "How fast the machine is spinning (Rotational speed [rpm])",
        "How hard the machine is working (Torque [Nm])",
        "How long the tool has been used (Tool wear [min])",
        "risk_percent",
        "status",
        "headline",
        "main_problem",
    ])
    for r in rows:
        writer.writerow([
            r["id"], r["created_at"], r["machine_name"], r["type"],
            r["air_temp"], r["process_temp"], r["rpm"], r["torque"], r["tool_wear"],
            r["risk_percent"], r["level"].upper(), r["headline"], r["main_problem"]
        ])

    return Response(
        out.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=machine_check_history.csv"},
    )
