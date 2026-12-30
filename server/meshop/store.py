"""Persistance locale : configuration, nœuds, messages, signalements et main courante."""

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
        self._lock = threading.RLock()
        self.courante = None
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
            "gateway_link": "tcp",
            "gateway_serial": "",
            "radio_channel_name": "MeshOP-sign",
        }

    def read_config(self) -> dict[str, Any]:
        with self._lock:
            if not self.config_path.exists():
                return self.default_config()
            saved = json.loads(self.config_path.read_text(encoding="utf-8"))
            merged = self.default_config()
            merged.update(saved)
            merged["gateway_link"] = "usb" if str(merged.get("gateway_link") or "").strip().lower() == "usb" else "tcp"
            merged["gateway_serial"] = str(merged.get("gateway_serial") or "").strip()
            return merged

    def write_config(self, config: dict[str, Any]) -> dict[str, Any]:
        merged = self.default_config()
        merged.update({key: config[key] for key in merged if key in config})
        merged["gateway_link"] = "usb" if str(merged.get("gateway_link") or "").strip().lower() == "usb" else "tcp"
        merged["gateway_serial"] = str(merged.get("gateway_serial") or "").strip()
        merged["gateway_model"] = "Nœud Meshtastic" if merged["gateway_link"] == "usb" else "Elecrow ThinkNode M7"
        merged["gateway_port"] = int(merged.get("gateway_port") or 4403)
        merged["gateway_host"] = str(merged.get("gateway_host") or "").strip()
        merged["operation_name"] = str(merged.get("operation_name") or "Dispositif").strip() or "Dispositif"
        merged["radio_channel_name"] = str(merged.get("radio_channel_name") or "MeshOP-sign").strip() or "MeshOP-sign"
        with self._lock:
            self.config_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
        return merged

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA journal_mode = WAL")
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
                CREATE TABLE IF NOT EXISTS teams (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    node_id TEXT UNIQUE,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            self._migrate_team_nodes(conn)
            self._migrate_team_position(conn)
            self._migrate_signalements(conn)
            from meshop.courante_schema import apply_migrations

            operation_name = "Dispositif"
            if self.config_path.exists():
                try:
                    operation_name = str(json.loads(self.config_path.read_text(encoding="utf-8")).get("operation_name") or "Dispositif")
                except (OSError, json.JSONDecodeError, AttributeError):
                    operation_name = "Dispositif"
            apply_migrations(conn, operation_name)

    def _migrate_team_nodes(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS team_nodes (
                team_id INTEGER NOT NULL,
                node_id TEXT NOT NULL UNIQUE,
                PRIMARY KEY (team_id, node_id)
            )
            """
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(teams)")}
        if "node_id" in columns:
            conn.execute(
                """
                INSERT OR IGNORE INTO team_nodes (team_id, node_id)
                SELECT id, node_id FROM teams
                WHERE node_id IS NOT NULL AND TRIM(node_id) != ''
                """
            )
            conn.execute("UPDATE teams SET node_id = NULL WHERE node_id IS NOT NULL")

    def _migrate_team_position(self, conn: sqlite3.Connection) -> None:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(teams)")}
        if "latitude" not in columns:
            conn.execute("ALTER TABLE teams ADD COLUMN latitude REAL")
        if "longitude" not in columns:
            conn.execute("ALTER TABLE teams ADD COLUMN longitude REAL")

    def _migrate_signalements(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS signalements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                family TEXT NOT NULL,
                type TEXT NOT NULL,
                gravity INTEGER NOT NULL,
                callsign TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                from_id TEXT,
                radio_id INTEGER,
                radio_text TEXT,
                direction TEXT NOT NULL,
                radio_state TEXT NOT NULL,
                origin TEXT NOT NULL
            )
            """
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(signalements)")}
        if "waypoint_state" not in columns:
            conn.execute("ALTER TABLE signalements ADD COLUMN waypoint_state TEXT NOT NULL DEFAULT 'pending'")
        if "active" not in columns:
            conn.execute("ALTER TABLE signalements ADD COLUMN active INTEGER NOT NULL DEFAULT 1")
        if "disabled_at" not in columns:
            conn.execute("ALTER TABLE signalements ADD COLUMN disabled_at TEXT")
        if "disable_reason" not in columns:
            conn.execute("ALTER TABLE signalements ADD COLUMN disable_reason TEXT")
        if "clear_state" not in columns:
            conn.execute("ALTER TABLE signalements ADD COLUMN clear_state TEXT NOT NULL DEFAULT ''")

    TEAM_STATUSES = ("disponible", "en route", "sur zone", "besoin d'aide", "intervention")

    def add_journal(self, message: str, kind: str = "note") -> dict[str, Any]:
        created = utc_now()
        with self._lock, self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO journal (created_at, kind, message) VALUES (?, ?, ?)",
                (created, kind, message),
            )
            row_id = cursor.lastrowid
        saved = {"id": row_id, "created_at": created, "kind": kind, "message": message}
        if self.courante is not None:
            self.courante.record_journal(row_id, created, kind, message)
        return saved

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
                SELECT nodes.node_id, nodes.node_num, nodes.short_name, nodes.long_name,
                       nodes.latitude, nodes.longitude, nodes.altitude, nodes.snr, nodes.hops,
                       nodes.last_heard, nodes.updated_at, nodes.source,
                       teams.id AS team_id, teams.name AS team_name, teams.status AS team_status,
                       (SELECT COUNT(*) FROM team_nodes AS members WHERE members.team_id = teams.id) AS team_size
                FROM nodes
                LEFT JOIN team_nodes ON team_nodes.node_id = nodes.node_id
                LEFT JOIN teams ON teams.id = team_nodes.team_id
                ORDER BY COALESCE(teams.name, nodes.short_name, nodes.long_name, nodes.node_id)
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def list_teams(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, name, status, latitude, longitude, created_at, updated_at
                FROM teams
                ORDER BY name
                """
            ).fetchall()
            members = conn.execute(
                """
                SELECT team_nodes.team_id, team_nodes.node_id,
                       nodes.short_name, nodes.long_name, nodes.latitude, nodes.longitude,
                       nodes.last_heard
                FROM team_nodes
                LEFT JOIN nodes ON nodes.node_id = team_nodes.node_id
                ORDER BY COALESCE(nodes.short_name, nodes.long_name, team_nodes.node_id)
                """
            ).fetchall()
        grouped: dict[int, list[dict[str, Any]]] = {}
        for member in members:
            grouped.setdefault(int(member["team_id"]), []).append(
                {
                    "node_id": member["node_id"],
                    "short_name": member["short_name"],
                    "long_name": member["long_name"],
                    "latitude": member["latitude"],
                    "longitude": member["longitude"],
                    "last_heard": member["last_heard"],
                }
            )
        teams = []
        for row in rows:
            team = dict(row)
            nodes = grouped.get(int(team["id"]), [])
            heard = [node["last_heard"] for node in nodes if node.get("last_heard")]
            team["nodes"] = nodes
            team["node_ids"] = [node["node_id"] for node in nodes]
            team["last_heard"] = max(heard) if heard else None
            teams.append(team)
        return teams

    @staticmethod
    def _node_ids(node_ids: list[str] | None) -> list[str]:
        cleaned: list[str] = []
        for item in node_ids or []:
            value = str(item or "").strip()
            if value and value not in cleaned:
                cleaned.append(value)
        return cleaned

    def _assert_nodes_free(self, conn: sqlite3.Connection, node_ids: list[str], team_id: int | None) -> None:
        for node_id in node_ids:
            known = conn.execute("SELECT node_id FROM nodes WHERE node_id = ?", (node_id,)).fetchone()
            if not known:
                raise ValueError("Nœud inconnu")
            taken = conn.execute(
                """
                SELECT teams.name
                FROM team_nodes
                JOIN teams ON teams.id = team_nodes.team_id
                WHERE team_nodes.node_id = ? AND team_nodes.team_id != ?
                """,
                (node_id, team_id or 0),
            ).fetchone()
            if taken:
                raise ValueError(f"Ce nœud est déjà affecté à {taken['name']}")

    def _replace_team_nodes(self, conn: sqlite3.Connection, team_id: int, node_ids: list[str]) -> None:
        conn.execute("DELETE FROM team_nodes WHERE team_id = ?", (team_id,))
        for node_id in node_ids:
            conn.execute(
                "INSERT INTO team_nodes (team_id, node_id) VALUES (?, ?)",
                (team_id, node_id),
            )

    @staticmethod
    def _team_position(latitude: float | None, longitude: float | None) -> tuple[float | None, float | None]:
        if latitude is None and longitude is None:
            return None, None
        if latitude is None or longitude is None:
            raise ValueError("La position de l'équipe demande une latitude et une longitude")
        lat = float(latitude)
        lon = float(longitude)
        if lat < -90 or lat > 90 or lon < -180 or lon > 180:
            raise ValueError("Position d'équipe hors limites")
        return lat, lon

    def save_team(
        self,
        name: str,
        status: str,
        node_ids: list[str] | None,
        team_id: int | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
    ) -> dict[str, Any]:
        name = name.strip()
        status = status.strip()
        chosen = None if node_ids is None else self._node_ids(node_ids)
        lat, lon = self._team_position(latitude, longitude)
        if not name:
            raise ValueError("Le nom de l'équipe est requis")
        if status not in self.TEAM_STATUSES:
            raise ValueError("Statut d'équipe inconnu")
        now = utc_now()
        with self._lock, self._connect() as conn:
            if chosen is not None:
                self._assert_nodes_free(conn, chosen, team_id)
            try:
                if team_id is None:
                    cursor = conn.execute(
                        """
                        INSERT INTO teams (name, status, latitude, longitude, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (name, status, lat, lon, now, now),
                    )
                    team_id = int(cursor.lastrowid)
                    self._replace_team_nodes(conn, team_id, chosen or [])
                else:
                    cursor = conn.execute(
                        """
                        UPDATE teams
                        SET name = ?, status = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (name, status, now, team_id),
                    )
                    if cursor.rowcount == 0:
                        raise ValueError("Équipe introuvable")
                    if chosen is not None:
                        self._replace_team_nodes(conn, team_id, chosen)
            except sqlite3.IntegrityError as exc:
                raise ValueError("Une équipe porte déjà ce nom") from exc
        return next(team for team in self.list_teams() if team["id"] == team_id)

    def add_team_node(self, team_id: int, node_id: str) -> dict[str, Any]:
        node_id = (node_id or "").strip()
        if not node_id:
            raise ValueError("Nœud inconnu")
        with self._lock, self._connect() as conn:
            team = conn.execute("SELECT id FROM teams WHERE id = ?", (team_id,)).fetchone()
            if not team:
                raise ValueError("Équipe introuvable")
            self._assert_nodes_free(conn, [node_id], team_id)
            conn.execute(
                "INSERT OR IGNORE INTO team_nodes (team_id, node_id) VALUES (?, ?)",
                (team_id, node_id),
            )
            conn.execute("UPDATE teams SET updated_at = ? WHERE id = ?", (utc_now(), team_id))
        return next(team for team in self.list_teams() if team["id"] == team_id)

    def remove_team_node(self, team_id: int, node_id: str) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            team = conn.execute("SELECT id FROM teams WHERE id = ?", (team_id,)).fetchone()
            if not team:
                raise ValueError("Équipe introuvable")
            conn.execute(
                "DELETE FROM team_nodes WHERE team_id = ? AND node_id = ?",
                (team_id, node_id),
            )
            conn.execute("UPDATE teams SET updated_at = ? WHERE id = ?", (utc_now(), team_id))
        return next(team for team in self.list_teams() if team["id"] == team_id)

    def delete_team(self, team_id: int) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM team_nodes WHERE team_id = ?", (team_id,))
            try:
                cursor = conn.execute("DELETE FROM teams WHERE id = ?", (team_id,))
            except sqlite3.IntegrityError as exc:
                raise ValueError("Cette équipe est encore liée à une mission ou une intervention") from exc
            if cursor.rowcount == 0:
                raise ValueError("Équipe introuvable")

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
        saved = {
            "id": row_id,
            "created_at": created,
            "direction": direction,
            "from_id": from_id,
            "to_id": to_id,
            "text": text,
        }
        if self.courante is not None:
            self.courante.record_message(saved)
        return saved

    def node_fix(self, node_id: str | None) -> tuple[float, float] | None:
        if not node_id:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT latitude, longitude FROM nodes WHERE node_id = ?",
                (node_id,),
            ).fetchone()
        if not row or row["latitude"] is None or row["longitude"] is None:
            return None
        return float(row["latitude"]), float(row["longitude"])

    def add_signalement(
        self,
        family: str,
        type_code: str,
        gravity: int,
        callsign: str,
        latitude: float,
        longitude: float,
        from_id: str | None,
        direction: str,
        radio_state: str,
        origin: str,
        radio_id: int | None = None,
        radio_text: str | None = None,
    ) -> dict[str, Any]:
        created = utc_now()
        with self._lock, self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO signalements (
                    created_at, family, type, gravity, callsign, latitude, longitude,
                    from_id, radio_id, radio_text, direction, radio_state, origin, waypoint_state
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created,
                    family,
                    type_code,
                    gravity,
                    callsign,
                    latitude,
                    longitude,
                    from_id,
                    radio_id,
                    radio_text,
                    direction,
                    radio_state,
                    origin,
                    "pending",
                ),
            )
            row_id = cursor.lastrowid
        saved = self.get_signalement(int(row_id))
        if self.courante is not None:
            self.courante.record_signalement(saved, "cree")
        return saved

    SIGNALEMENT_COLUMNS = (
        "id, created_at, family, type, gravity, callsign, latitude, longitude, "
        "from_id, radio_id, radio_text, direction, radio_state, origin, waypoint_state, "
        "active, disabled_at, disable_reason, clear_state"
    )

    def set_signalement_waypoint(self, signalement_id: int, waypoint_state: str) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE signalements SET waypoint_state = ? WHERE id = ?",
                (waypoint_state, signalement_id),
            )
        return self.get_signalement(signalement_id)

    def set_signalement_radio(self, signalement_id: int, radio_text: str, radio_state: str, radio_id: int | None = None) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE signalements
                SET radio_text = ?, radio_state = ?, radio_id = COALESCE(?, radio_id)
                WHERE id = ?
                """,
                (radio_text, radio_state, radio_id, signalement_id),
            )
        return self.get_signalement(signalement_id)

    def get_signalement(self, signalement_id: int) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                f"""
                SELECT {self.SIGNALEMENT_COLUMNS}
                FROM signalements
                WHERE id = ?
                """,
                (signalement_id,),
            ).fetchone()
        if not row:
            raise ValueError("Signalement introuvable")
        return dict(row)

    def find_signalement_by_radio(self, radio_text: str) -> dict[str, Any] | None:
        text = (radio_text or "").strip()
        if not text:
            return None
        with self._connect() as conn:
            row = conn.execute(
                f"""
                SELECT {self.SIGNALEMENT_COLUMNS}
                FROM signalements
                WHERE radio_text = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (text,),
            ).fetchone()
        return dict(row) if row else None

    def list_signalements(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT {self.SIGNALEMENT_COLUMNS}
                FROM signalements
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def disable_signalement(self, signalement_id: int, reason: str) -> dict[str, Any]:
        current = self.get_signalement(signalement_id)
        if not int(current.get("active", 1)):
            return current
        disabled_at = utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE signalements
                SET active = 0, disabled_at = ?, disable_reason = ?, clear_state = 'pending'
                WHERE id = ?
                """,
                (disabled_at, reason, signalement_id),
            )
        saved = self.get_signalement(signalement_id)
        if self.courante is not None:
            self.courante.record_signalement(saved, "desactive")
        return saved

    def set_signalement_clear(self, signalement_id: int, clear_state: str) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE signalements SET clear_state = ? WHERE id = ?",
                (clear_state, signalement_id),
            )
        return self.get_signalement(signalement_id)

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
