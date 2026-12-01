"""SQLite database connection, schema initialization, seeding, and settings helpers."""
from datetime import datetime
import json
from pathlib import Path
import sqlite3

from config import DATA_DIR, DB_PATH, DEFAULT_SETTINGS, MODELS_DIR, SCHEMA_PATH


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    """Create tables if missing and seed default settings, simulator fleet, and model metadata."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection(db_path) as conn:
        conn.executescript(schema_sql)
        ts = now_iso()

        # Seed default settings if missing
        for k, v in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                (k, v, ts),
            )

        # Seed default 6 simulated fleet machines if machines table is empty
        cnt = conn.execute("SELECT COUNT(*) FROM machines").fetchone()[0]
        if cnt == 0:
            default_machines = [
                ("SIM-M1", "Simulated Mill #1", "L", "Bay A (Simulated)", "healthy", 1),
                ("SIM-M2", "Simulated Mill #2", "L", "Bay A (Simulated)", "wearing_tool", 1),
                ("SIM-M3", "Simulated Mill #3", "M", "Bay B (Simulated)", "healthy", 1),
                ("SIM-M4", "Simulated Mill #4", "L", "Bay B (Simulated)", "overloaded", 1),
                ("SIM-M5", "Simulated Mill #5", "M", "Bay C (Simulated)", "overheating", 1),
                ("SIM-M6", "Simulated Mill #6", "H", "Bay C (Simulated)", "healthy", 1),
            ]
            for mid, name, mtype, loc, prof, is_sim in default_machines:
                conn.execute(
                    """
                    INSERT INTO machines (machine_id, name, type, location, profile, status, is_simulated, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?)
                    """,
                    (mid, name, mtype, loc, prof, is_sim, ts, ts),
                )

        conn.commit()
    sync_model_metadata_to_db(db_path)


def sync_model_metadata_to_db(db_path: Path = DB_PATH) -> None:
    """Record current trained model metrics and version in SQLite if not yet recorded."""
    version_file = MODELS_DIR / "model_version.json"
    metrics_file = MODELS_DIR / "metrics.json"
    if not version_file.exists() or not metrics_file.exists():
        return

    v_data = json.loads(version_file.read_text(encoding="utf-8"))
    m_data = json.loads(metrics_file.read_text(encoding="utf-8"))
    ver = v_data.get("model_version", "3.0.0")
    selected = v_data.get("selected_model", m_data.get("best", "XGB"))
    ts = now_iso()

    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT version FROM model_versions WHERE version = ?", (ver,)).fetchone()
        if not existing:
            conn.execute(
                """
                INSERT INTO model_versions (version, selected_model, calibration_method, data_hash, trained_at, notes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    ver,
                    selected,
                    v_data.get("calibration_method", ""),
                    v_data.get("data_hash", ""),
                    v_data.get("trained_at", ts),
                    "Stratified 80/20 split, leak-free StandardScaler->SMOTE(0.25)->Classifier pipeline.",
                ),
            )
            for name, m_metrics in m_data.get("models", {}).items():
                conn.execute(
                    """
                    INSERT INTO model_metrics (model_name, model_version, metrics_json, is_selected, recorded_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (name, ver, json.dumps(m_metrics), 1 if name == selected else 0, ts),
                )
            conn.commit()


def ensure_machine(conn: sqlite3.Connection, machine_id: str, mtype: str, is_simulated: int = 0) -> None:
    """Ensure a machine row exists before inserting sensor readings (respecting FK constraints)."""
    row = conn.execute("SELECT machine_id FROM machines WHERE machine_id = ?", (machine_id,)).fetchone()
    if not row:
        ts = now_iso()
        label = f"{machine_id} (Simulated)" if is_simulated else f"{machine_id}"
        loc = "Simulator" if is_simulated else "External / Manual"
        conn.execute(
            """
            INSERT INTO machines (machine_id, name, type, location, profile, status, is_simulated, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'healthy', 'active', ?, ?, ?)
            """,
            (machine_id, label, mtype, loc, is_simulated, ts, ts),
        )


def get_settings(db_path: Path = DB_PATH) -> dict:
    """Return all settings as a dictionary."""
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        out = dict(DEFAULT_SETTINGS)
        for r in rows:
            out[r["key"]] = r["value"]
        return out


def update_settings(updates: dict, db_path: Path = DB_PATH) -> dict:
    """Persist validated settings updates to SQLite."""
    ts = now_iso()
    with get_connection(db_path) as conn:
        for k, v in updates.items():
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (str(k), str(v), ts),
            )
        conn.commit()
    return get_settings(db_path)
