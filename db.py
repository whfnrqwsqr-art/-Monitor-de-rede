"""Acesso ao banco SQLite (MVP). Trocar por PostgreSQL/TimescaleDB na etapa 2."""
import os
import sqlite3
import threading
import time

DB_PATH = os.environ.get("MONITOR_DB", "data/monitor.db")

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS devices (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    address     TEXT    NOT NULL UNIQUE,
    lat         REAL    NOT NULL,
    lng         REAL    NOT NULL,
    kind        TEXT    NOT NULL DEFAULT 'router',
    enabled     INTEGER NOT NULL DEFAULT 1,
    created_at  REAL    NOT NULL
);

CREATE TABLE IF NOT EXISTS status (
    device_id   INTEGER PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
    state       TEXT    NOT NULL DEFAULT 'unknown',
    rtt_ms      REAL,
    loss        REAL,
    last_check  REAL,
    last_change REAL
);

CREATE TABLE IF NOT EXISTS history (
    device_id   INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    ts          REAL    NOT NULL,
    rtt_ms      REAL,
    loss        REAL
);
CREATE INDEX IF NOT EXISTS idx_history_dev_ts ON history(device_id, ts);
"""

DEVICE_FIELDS = ("name", "address", "lat", "lng", "kind", "enabled")

_SELECT_DEVICES = """
SELECT d.id, d.name, d.address, d.lat, d.lng, d.kind, d.enabled,
       COALESCE(s.state, 'unknown') AS state, s.rtt_ms, s.loss,
       s.last_check, s.last_change
FROM devices d LEFT JOIN status s ON s.device_id = d.id
"""


def init() -> None:
    global _conn
    folder = os.path.dirname(DB_PATH)
    if folder:
        os.makedirs(folder, exist_ok=True)
    _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    _conn.row_factory = sqlite3.Row
    _conn.execute("PRAGMA journal_mode=WAL")
    _conn.execute("PRAGMA foreign_keys=ON")
    _conn.executescript(SCHEMA)
    _conn.commit()


def _rows(sql: str, params=()) -> list[dict]:
    with _lock:
        return [dict(r) for r in _conn.execute(sql, params).fetchall()]


def _fix(d: dict) -> dict:
    d["enabled"] = bool(d["enabled"])
    return d


def list_devices() -> list[dict]:
    return [_fix(d) for d in _rows(_SELECT_DEVICES + " ORDER BY d.name")]


def get_device(device_id: int) -> dict | None:
    rows = _rows(_SELECT_DEVICES + " WHERE d.id = ?", (device_id,))
    return _fix(rows[0]) if rows else None


def create_device(data: dict) -> int:
    with _lock:
        cur = _conn.execute(
            "INSERT INTO devices (name, address, lat, lng, kind, enabled, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (data["name"], data["address"], data["lat"], data["lng"],
             data.get("kind", "router"), int(data.get("enabled", True)), time.time()),
        )
        _conn.execute("INSERT INTO status (device_id) VALUES (?)", (cur.lastrowid,))
        _conn.commit()
        return cur.lastrowid


def update_device(device_id: int, fields: dict) -> bool:
    fields = {k: v for k, v in fields.items() if k in DEVICE_FIELDS}
    if not fields:
        return get_device(device_id) is not None
    if "enabled" in fields:
        fields["enabled"] = int(fields["enabled"])
    sets = ", ".join(f"{k} = ?" for k in fields)
    with _lock:
        cur = _conn.execute(f"UPDATE devices SET {sets} WHERE id = ?",
                            (*fields.values(), device_id))
        _conn.commit()
        return cur.rowcount > 0


def delete_device(device_id: int) -> bool:
    with _lock:
        cur = _conn.execute("DELETE FROM devices WHERE id = ?", (device_id,))
        _conn.commit()
        return cur.rowcount > 0


def save_results(items: list[dict]) -> None:
    """Grava o estado atual e uma linha de histórico por dispositivo."""
    with _lock:
        _conn.executemany(
            "INSERT INTO status (device_id, state, rtt_ms, loss, last_check, last_change) "
            "VALUES (:id, :state, :rtt_ms, :loss, :last_check, :last_change) "
            "ON CONFLICT(device_id) DO UPDATE SET state = excluded.state, "
            "rtt_ms = excluded.rtt_ms, loss = excluded.loss, "
            "last_check = excluded.last_check, last_change = excluded.last_change",
            items,
        )
        _conn.executemany(
            "INSERT INTO history (device_id, ts, rtt_ms, loss) "
            "VALUES (:id, :last_check, :rtt_ms, :loss)",
            items,
        )
        _conn.commit()


def history(device_id: int, since: float) -> list[dict]:
    return _rows(
        "SELECT ts, rtt_ms, loss FROM history WHERE device_id = ? AND ts >= ? ORDER BY ts",
        (device_id, since),
    )


def prune_history(older_than: float) -> None:
    with _lock:
        _conn.execute("DELETE FROM history WHERE ts < ?", (older_than,))
        _conn.commit()
