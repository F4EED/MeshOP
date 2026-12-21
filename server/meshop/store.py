"""Persistance locale : configuration, nœuds, messages et main courante."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _sqlite_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None if value is None else int(value)
    if not isinstance(value, int):
        return None
    if value >= 2**63:
        value -= 2**64
    if value > 2**63 - 1 or value < -(2**63):
        return None
    return value


class Store:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "maps").mkdir(exist_ok=True)
        self.db_path = self.data_dir / "meshop.sqlite"
        self.config_path = self.data_dir / "config.json"
        self._lock = threading.Lock()
        self._init_db()
        if not self.config_path.exists():
            self.write_config(self.default_config())

    @staticmethod
    def default_config() -> dict[str, Any]:
        return {
            "operation_name": "Dispositif",
            "gateway_model": "Elecrow ThinkNode M7",
            "gateway_host": "",
            "gateway_port": 4403,
        }

    def read_config(self) -> dict[str, Any]:
        with self._lock:
            if not self.config_path.exists():
                return self.default_config()
            return json.loads(self.config_path.read_text(encoding="utf-8"))

    def write_config(self, config: dict[str, Any]) -> dict[str, Any]:
        merged = self.default_config()
        merged.update({key: config[key] for key in merged if key in config})
        merged["gateway_model"] = "Elecrow ThinkNode M7"
        merged["gateway_port"] = int(merged.get("gateway_port") or 4403)
        merged["gateway_host"] = str(merged.get("gateway_host") or "").strip()
        merged["operation_name"] = str(merged.get("operation_name") or "Dispositif").strip() or "Dispositif"
        with self._lock:
            self.config_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
        return merged

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS journal (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    message TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS nodes (
                    node_id TEXT PRIMARY KEY,
                    node_num INTEGER,
                    short_name TEXT,
                    long_name TEXT,
                    latitude REAL,
                    longitude REAL,
                    altitude REAL,
                    snr REAL,
                    hops INTEGER,
                    last_heard TEXT,
                    updated_at TEXT NOT NULL,
                    source TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    from_id TEXT,
                    to_id TEXT,
                    text TEXT NOT NULL
                );
                """
            )

    def add_journal(self, message: str, kind: str = "note") -> dict[str, Any]:
        created = utc_now()
        with self._lock, self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO journal (created_at, kind, message) VALUES (?, ?, ?)",
                (created, kind, message),
            )
            row_id = cursor.lastrowid
        return {"id": row_id, "created_at": created, "kind": kind, "message": message}

    def list_journal(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, created_at, kind, message FROM journal ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def upsert_node(self, node: dict[str, Any]) -> None:
        node = dict(node)
        node.setdefault("updated_at", utc_now())
        node.setdefault("source", "meshtastic")
        for key in ("node_num", "altitude", "hops"):
            node[key] = _sqlite_int(node.get(key))
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO nodes (
                    node_id, node_num, short_name, long_name, latitude, longitude,
                    altitude, snr, hops, last_heard, updated_at, source
                ) VALUES (
                    :node_id, :node_num, :short_name, :long_name, :latitude, :longitude,
                    :altitude, :snr, :hops, :last_heard, :updated_at, :source
                )
                ON CONFLICT(node_id) DO UPDATE SET
                    node_num = COALESCE(excluded.node_num, nodes.node_num),
                    short_name = COALESCE(excluded.short_name, nodes.short_name),
                    long_name = COALESCE(excluded.long_name, nodes.long_name),
                    latitude = COALESCE(excluded.latitude, nodes.latitude),
                    longitude = COALESCE(excluded.longitude, nodes.longitude),
                    altitude = COALESCE(excluded.altitude, nodes.altitude),
                    snr = COALESCE(excluded.snr, nodes.snr),
                    hops = COALESCE(excluded.hops, nodes.hops),
                    last_heard = COALESCE(excluded.last_heard, nodes.last_heard),
                    updated_at = excluded.updated_at,
                    source = excluded.source
                """,
                {
                    "node_id": node["node_id"],
                    "node_num": node.get("node_num"),
                    "short_name": node.get("short_name"),
                    "long_name": node.get("long_name"),
                    "latitude": node.get("latitude"),
                    "longitude": node.get("longitude"),
                    "altitude": node.get("altitude"),
                    "snr": node.get("snr"),
                    "hops": node.get("hops"),
                    "last_heard": node.get("last_heard"),
                    "updated_at": node["updated_at"],
                    "source": node["source"],
                },
            )

    def list_nodes(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT node_id, node_num, short_name, long_name, latitude, longitude,
                       altitude, snr, hops, last_heard, updated_at, source
                FROM nodes
                ORDER BY COALESCE(short_name, long_name, node_id)
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def add_message(self, direction: str, text: str, from_id: str | None, to_id: str | None) -> dict[str, Any]:
        created = utc_now()
        with self._lock, self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO messages (created_at, direction, from_id, to_id, text)
                VALUES (?, ?, ?, ?, ?)
                """,
                (created, direction, from_id, to_id, text),
            )
            row_id = cursor.lastrowid
        return {
            "id": row_id,
            "created_at": created,
            "direction": direction,
            "from_id": from_id,
            "to_id": to_id,
            "text": text,
        }

    def list_messages(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, direction, from_id, to_id, text
                FROM messages
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]
