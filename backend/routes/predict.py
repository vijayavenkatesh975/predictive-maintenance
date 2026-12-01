"""Prediction, ranges, labels, sweep curve, and CSV batch check routes."""
import csv
import io
from flask import Blueprint, Response, current_app, jsonify, request

from config import LABELS, MAX_BATCH_FILE_BYTES, MAX_BATCH_ROWS

predict_bp = Blueprint("predict", __name__, url_prefix="/api")


@predict_bp.route("/labels", methods=["GET"])
def labels():
    """Shared dictionary of friendly + original bracketed names."""
    return jsonify(LABELS), 200


@predict_bp.route("/ranges", methods=["GET"])
def ranges():
    predictor = current_app.extensions["predictor"]
    return jsonify(predictor.get_ranges()), 200


@predict_bp.route("/predict", methods=["POST"])
def predict():
    """Instant prediction endpoint (does NOT write to database)."""
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"error": "Please send valid JSON sensor values."}), 400
    predictor = current_app.extensions["predictor"]
    res, code = predictor.predict(payload)
    return jsonify(res), code


@predict_bp.route("/sweep", methods=["GET"])
def sweep():
    """40-point risk curve across one input's slider range while holding others fixed."""
    input_key = str(request.args.get("input", "tool_wear")).strip()
    payload = {
        "type": request.args.get("type", "M"),
        "temp_unit": request.args.get("temp_unit", "K"),
        "air_temp": request.args.get("air_temp", 299.5),
        "process_temp": request.args.get("process_temp", 310.5),
        "rpm": request.args.get("rpm", 1540),
        "torque": request.args.get("torque", 39.5),
        "tool_wear": request.args.get("tool_wear", 60),
    }
    predictor = current_app.extensions["predictor"]
    res, code = predictor.sweep_input(input_key, payload, points_count=40)
    return jsonify(res), code


@predict_bp.route("/batch/template.csv", methods=["GET"])
def batch_template():
    """Downloadable CSV template with friendly + bracketed original column descriptions."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["machine_name", "type", "air_temp", "process_temp", "rpm", "torque", "tool_wear", "temp_unit"])
    writer.writerow(["Healthy example", "M", "299.5", "310.5", "1540", "39.5", "60", "K"])
    writer.writerow(["Overheating example", "L", "301.2", "310.8", "1460", "42.0", "100", "K"])
    writer.writerow(["Worn tool example", "L", "300.5", "310.8", "1290", "65.0", "230", "K"])
    return Response(
        out.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=machine_check_template.csv"},
    )


@predict_bp.route("/batch", methods=["POST"])
def batch_predict():
    if "file" not in request.files:
        return jsonify({"error": "Please choose a CSV file to upload."}), 400

    f = request.files["file"]
    raw_bytes = f.read(MAX_BATCH_FILE_BYTES + 1)
    if len(raw_bytes) > MAX_BATCH_FILE_BYTES:
        return jsonify({"error": "File is too large. Please keep CSV uploads under 2 MB."}), 400

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return jsonify({"error": "Could not read file. Please upload a UTF-8 CSV file."}), 400

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return jsonify({"error": "The CSV file appears empty."}), 400

    required_cols = {"type", "air_temp", "process_temp", "rpm", "torque", "tool_wear"}
    normalized_fields = {c.strip().lower() for c in reader.fieldnames if c}
    if not required_cols.issubset(normalized_fields):
        missing = sorted(required_cols - normalized_fields)
        return jsonify({"error": f"CSV is missing required columns: {', '.join(missing)}"}), 400

    predictor = current_app.extensions["predictor"]
    rows_out = []
    summary = {"total": 0, "safe": 0, "watch": 0, "danger": 0, "errors": 0}

    for idx, row in enumerate(reader, start=1):
        if idx > MAX_BATCH_ROWS:
            return jsonify({"error": f"Too many rows. Maximum allowed per batch is {MAX_BATCH_ROWS}."}), 400

        clean_row = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
        payload = {
            "machine_name": clean_row.get("machine_name") or f"Row #{idx}",
            "type": clean_row.get("type", ""),
            "air_temp": clean_row.get("air_temp", ""),
            "process_temp": clean_row.get("process_temp", ""),
            "rpm": clean_row.get("rpm", ""),
            "torque": clean_row.get("torque", ""),
            "tool_wear": clean_row.get("tool_wear", ""),
            "temp_unit": clean_row.get("temp_unit") or "K",
        }
        res, code = predictor.predict(payload)
        summary["total"] += 1
        if code != 200:
            summary["errors"] += 1
            rows_out.append({
                "row": idx,
                "machine_name": payload["machine_name"],
                "status": "ERROR",
                "risk_percent": None,
                "main_problem": res.get("error", "Invalid row"),
                "action": "Fix the values in this row and retry.",
            })
        else:
            lvl = res["level"]
            summary[lvl] += 1
            main_prob = res["likely_causes"][0]["full_name"] if res["likely_causes"] else "No specific problem detected"
            action = res["likely_causes"][0]["action"] if res["likely_causes"] else res["headline"]
            rows_out.append({
                "row": idx,
                "machine_name": res["inputs"]["machine_name"],
                "type": res["inputs"]["type"],
                "air_temp": res["inputs"]["air_temp"],
                "process_temp": res["inputs"]["process_temp"],
                "rpm": res["inputs"]["rpm"],
                "torque": res["inputs"]["torque"],
                "tool_wear": res["inputs"]["tool_wear"],
                "status": res["status_label"],
                "level": lvl,
                "risk_percent": res["risk_percent"],
                "main_problem": main_prob,
                "action": action,
            })

    return jsonify({"rows": rows_out, "summary": summary}), 200
