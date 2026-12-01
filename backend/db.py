"""SQLite connection, schema initialization, and safe migration from older multi-table schemas."""
from datetime import datetime
import json
from pathlib import Path
import sqlite3

from config import (
    DB_PATH,
    DISCLAIMER,
    FAILURE_CAUSE_TRANSLATIONS,
    LEVEL_COPY,
    SAFE_MAX_PERCENT,
    SCHEMA_PATH,
    WATCH_MAX_PERCENT,
)

OBSOLETE_TABLES = [
    "alerts",
    "predictions",
    "sensor_readings",
    "maintenance_logs",
    "machines",
    "model_metrics",
    "model_versions",
    "settings",
    "app_settings",
    "readings",
]


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    return row is not None


def _migrate_old_checks_if_present(conn: sqlite3.Connection) -> None:
    """Preserve non-simulated historical manual/sensor checks before dropping obsolete tables."""
    if not (_table_exists(conn, "predictions") and _table_exists(conn, "sensor_readings")):
        return

    existing_count = conn.execute("SELECT COUNT(*) FROM checks").fetchone()[0]
    if existing_count > 0:
        return

    rows = conn.execute(
        """
        SELECT p.created_at, p.machine_id, p.calibrated_prob, p.mode_probs_json,
               p.explanation_json, sr.type, sr.air_temp, sr.process_temp,
               sr.rotational_speed, sr.torque, sr.tool_wear, sr.input_temp_unit
        FROM predictions p
        INNER JOIN sensor_readings sr ON p.reading_id = sr.id
        WHERE COALESCE(sr.is_simulated, 0) = 0
        ORDER BY p.id ASC
        """
    ).fetchall()

    for r in rows:
        risk_pct = int(round(float(r["calibrated_prob"]) * 100))
        if risk_pct < SAFE_MAX_PERCENT:
            level = "safe"
        elif risk_pct <= WATCH_MAX_PERCENT:
            level = "watch"
        else:
            level = "danger"

        headline = LEVEL_COPY[level]["headline"]

        causes = []
        try:
            mp = json.loads(r["mode_probs_json"] or "{}")
            for code, info in mp.items():
                if info.get("reliable") and (info.get("probability") or 0) >= 0.4:
                    tr = FAILURE_CAUSE_TRANSLATIONS.get(code, {})
                    causes.append({
                        "code": code,
                        "plain_name": tr.get("plain_name", info.get("name", code)),
                        "action": tr.get("action", "Inspect this machine."),
                    })
        except Exception:
            pass

        main_problem = causes[0]["plain_name"] if causes else ("No specific problem detected" if level == "safe" else "Elevated wear or load")
        factors = []
        try:
            ex = json.loads(r["explanation_json"] or "{}")
            for item in ex.get("top_features", [])[:3]:
                if item.get("direction") == "increases":
                    factors.append({
                        "label": item.get("feature", ""),
                        "message": f"{item.get('feature', '')} ({item.get('value', '')} {item.get('unit', '')}) increased risk",
                    })
        except Exception:
            pass

        conn.execute(
            """
            INSERT INTO checks (
                created_at, machine_name, type, air_temp, process_temp, rpm, torque,
                tool_wear, input_temp_unit, risk_percent, level, headline, main_problem,
                likely_causes_json, top_factors_json, disclaimer
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                r["created_at"],
                r["machine_id"] or "Unnamed machine",
                r["type"],
                r["air_temp"],
                r["process_temp"],
                r["rotational_speed"],
                r["torque"],
                r["tool_wear"],
                r["input_temp_unit"] or "K",
                risk_pct,
                level,
                headline,
                main_problem,
                json.dumps(causes),
                json.dumps(factors),
                DISCLAIMER,
            ),
        )


def init_db(db_path: Path = DB_PATH) -> None:
    """Initialize checks table, migrate any existing non-simulated predictions, and drop obsolete tables."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection(db_path) as conn:
        conn.executescript(schema_sql)
        _migrate_old_checks_if_present(conn)

        # Safely drop obsolete live-monitoring/simulator/alert tables
        conn.execute("PRAGMA foreign_keys = OFF")
        for tbl in OBSOLETE_TABLES:
            conn.execute(f"DROP TABLE IF EXISTS {tbl}")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.commit()
