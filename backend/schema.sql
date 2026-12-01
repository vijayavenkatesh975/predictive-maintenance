-- Simplified relational schema for machine checks
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS checks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    machine_name TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('L', 'M', 'H')),
    air_temp REAL NOT NULL,
    process_temp REAL NOT NULL,
    rpm REAL NOT NULL,
    torque REAL NOT NULL,
    tool_wear REAL NOT NULL,
    input_temp_unit TEXT NOT NULL DEFAULT 'K',
    risk_percent INTEGER NOT NULL,
    level TEXT NOT NULL CHECK (level IN ('safe', 'watch', 'danger')),
    headline TEXT NOT NULL,
    main_problem TEXT NOT NULL,
    likely_causes_json TEXT NOT NULL,
    top_factors_json TEXT NOT NULL,
    disclaimer TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_checks_created ON checks(id DESC);
CREATE INDEX IF NOT EXISTS idx_checks_level ON checks(level);
CREATE INDEX IF NOT EXISTS idx_checks_name ON checks(machine_name);
