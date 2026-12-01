-- Relational schema for Industrial Predictive Maintenance System
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS machines (
    machine_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('L', 'M', 'H')),
    location TEXT DEFAULT 'Shop Floor',
    profile TEXT NOT NULL DEFAULT 'healthy',
    status TEXT NOT NULL DEFAULT 'active',
    is_simulated INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sensor_readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    machine_id TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('L', 'M', 'H')),
    air_temp REAL NOT NULL,
    process_temp REAL NOT NULL,
    rotational_speed REAL NOT NULL,
    torque REAL NOT NULL,
    tool_wear REAL NOT NULL,
    input_temp_unit TEXT NOT NULL DEFAULT 'K',
    is_simulated INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (machine_id) REFERENCES machines(machine_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reading_id INTEGER NOT NULL,
    machine_id TEXT NOT NULL,
    raw_score REAL NOT NULL,
    calibrated_prob REAL NOT NULL,
    predicted_label INTEGER NOT NULL,
    health_status TEXT NOT NULL CHECK (health_status IN ('HEALTHY', 'WARNING', 'CRITICAL')),
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    data_quality_status TEXT NOT NULL,
    quality_warnings_json TEXT NOT NULL,
    explanation_json TEXT NOT NULL,
    mode_probs_json TEXT NOT NULL,
    recommendations_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (reading_id) REFERENCES sensor_readings(id) ON DELETE CASCADE,
    FOREIGN KEY (machine_id) REFERENCES machines(machine_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    machine_id TEXT NOT NULL,
    reading_id INTEGER,
    severity TEXT NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'CRITICAL')),
    condition TEXT NOT NULL,
    message TEXT NOT NULL,
    sensor_snapshot_json TEXT,
    probability REAL,
    recommended_action TEXT,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acknowledged', 'resolved')),
    created_at TEXT NOT NULL,
    acknowledged_at TEXT,
    resolved_at TEXT,
    FOREIGN KEY (machine_id) REFERENCES machines(machine_id) ON DELETE CASCADE,
    FOREIGN KEY (reading_id) REFERENCES sensor_readings(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS model_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    is_selected INTEGER NOT NULL DEFAULT 0,
    recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS maintenance_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    machine_id TEXT NOT NULL,
    action_taken TEXT NOT NULL,
    notes TEXT DEFAULT '',
    performed_by TEXT DEFAULT 'Operator',
    created_at TEXT NOT NULL,
    FOREIGN KEY (machine_id) REFERENCES machines(machine_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS model_versions (
    version TEXT PRIMARY KEY,
    selected_model TEXT NOT NULL,
    calibration_method TEXT,
    data_hash TEXT,
    trained_at TEXT NOT NULL,
    notes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_readings_machine_time ON sensor_readings(machine_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_predictions_reading ON predictions(reading_id);
CREATE INDEX IF NOT EXISTS idx_predictions_machine_time ON predictions(machine_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status, id DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_machine_cond ON alerts(machine_id, condition, status);
