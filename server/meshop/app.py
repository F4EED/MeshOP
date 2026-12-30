"""Application web locale MeshOP."""

from __future__ import annotations

import asyncio
import hmac
import json
import os
import secrets
import socket
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from meshop import __version__
from meshop.bootstrap import load_secrets
from meshop.extract import Extractor
from meshop.maps import list_maps, range_response, resolve_map
from meshop.meshtastic_tcp import MeshtasticGateway, list_serial_ports
from meshop.signalements import catalog as signalement_catalog
from meshop.signalements import clear_text as signalement_clear_text
from meshop.signalements import decorate as decorate_signalement
from meshop.signalements import encode as encode_signalement
from meshop.signalements import local_id_from_waypoint
from meshop.signalements import parse as parse_signalement
from meshop.signalements import parse_clear as parse_signalement_clear
from meshop.signalements import validate as validate_signalement
from meshop.signalements import waypoint_id as signalement_waypoint_id
from meshop.signalements import waypoint_name as signalement_waypoint_name
from meshop.courante import Courante
from meshop.courante_api import build_router
from meshop.store import Store

ROOT = Path(__file__).resolve().parents[2]
WEB = Path(os.environ.get("MESHOP_WEB", ROOT / "web"))
DATA = Path(os.environ.get("MESHOP_DATA", ROOT / "data"))

store = Store(DATA)
courante = Courante(store)
store.courante = courante
courante.import_journal()
courante.backfill_messages()
extractor = Extractor(DATA)
listeners: set[asyncio.Queue] = set()
loop: asyncio.AbstractEventLoop | None = None
_clear_echo_lock = threading.Lock()
_clear_echo_at: dict[int, float] = {}


def emit(kind: str, payload: dict[str, Any]) -> None:
    if loop is None:
        return
    event = {"kind": kind, "payload": payload}
    for queue in list(listeners):
        loop.call_soon_threadsafe(queue.put_nowait, event)


def send_signalement_waypoint(row: dict[str, Any]) -> dict[str, Any]:
    if not int(row.get("active", 1)):
        raise ValueError("Le signalement est désactivé.")
    radio_text = (row.get("radio_text") or encode_signalement(row)).strip()
    try:
        gateway.send_waypoint(
            signalement_waypoint_id(row["id"]),
            row["latitude"],
            row["longitude"],
            signalement_waypoint_name(row),
            radio_text,
            expire=int(time.time()) + 12 * 3600,
        )
    except ValueError:
        store.set_signalement_waypoint(row["id"], "failed")
        raise
    return decorate_signalement(store.set_signalement_waypoint(row["id"], "sent"))


def emit_waypoint_delete(row: dict[str, Any]) -> None:
    radio_text = (row.get("radio_text") or encode_signalement(row)).strip()
    gateway.send_waypoint(
        signalement_waypoint_id(row["id"]),
        row["latitude"],
        row["longitude"],
        signalement_waypoint_name(row),
        radio_text,
        expire=1,
    )


def schedule_waypoint_delete_repeat(signalement_id: int, delay: float = 5.0) -> None:
    def run() -> None:
        time.sleep(delay)
        try:
            row = store.get_signalement(signalement_id)
        except ValueError:
            return
        if int(row.get("active", 1)):
            return
        try:
            emit_waypoint_delete(row)
        except ValueError:
            store.set_signalement_clear(signalement_id, "failed")

    threading.Thread(target=run, name=f"meshop-clear-{signalement_id}", daemon=True).start()


def request_inactive_waypoint_clear(signalement_id: int) -> None:
    now = time.time()
    with _clear_echo_lock:
        last = _clear_echo_at.get(signalement_id, 0.0)
        if now - last < 8:
            return
        _clear_echo_at[signalement_id] = now
    try:
        row = store.get_signalement(signalement_id)
    except ValueError:
        return
    if int(row.get("active", 1)):
        return
    try:
        emit_waypoint_delete(row)
        store.set_signalement_clear(signalement_id, "sent")
    except ValueError:
        store.set_signalement_clear(signalement_id, "failed")


def send_signalement_clear(row: dict[str, Any], repeat: bool = True) -> dict[str, Any]:
    radio_error = None
    try:
        emit_waypoint_delete(row)
        gateway.send_text(signalement_clear_text(row["id"]), channel=gateway.radio_channel_index())
        store.add_message("out", signalement_clear_text(row["id"]), gateway.snapshot().get("my_node_id"), "^all")
    except ValueError as exc:
        radio_error = str(exc)
        store.set_signalement_clear(row["id"], "failed")
        saved = decorate_signalement(store.get_signalement(row["id"]))
        saved["radio_error"] = radio_error
        return saved
    saved = decorate_signalement(store.set_signalement_clear(row["id"], "sent"))
    if repeat:
        schedule_waypoint_delete_repeat(int(row["id"]))
    return saved


def disable_signalement(signalement_id: int, reason: str, announce: bool = True) -> dict[str, Any]:
    try:
        row = store.get_signalement(signalement_id)
    except ValueError as exc:
        raise ValueError("Signalement introuvable") from exc
    already = not int(row.get("active", 1))
    saved = store.disable_signalement(signalement_id, reason)
    if announce and (not already or (saved.get("clear_state") or "") != "sent"):
        saved = send_signalement_clear(saved)
    else:
        saved = decorate_signalement(saved)
    if not already:
        label = {"faux": "faux", "obsolete": "obsolète", "autre": "autre"}.get(reason, reason)
        journal = f"Signalement {saved['id']} désactivé ({label})"
        if saved.get("radio_error"):
            journal += f" · {saved['radio_error']}"
        store.add_journal(journal, "signalement")
    emit("signalement", saved)
    return saved


def send_pending_waypoints(force: bool = False) -> dict[str, Any]:
    sent = 0
    failed = 0
    skipped = 0
    cleared = 0
    rows = list(reversed(store.list_signalements(500)))
    for row in rows:
        if not int(row.get("active", 1)):
            if force or (row.get("clear_state") or "") != "sent":
                result = send_signalement_clear(row, repeat=False)
                if result.get("radio_error"):
                    failed += 1
                else:
                    cleared += 1
                time.sleep(2)
            else:
                skipped += 1
            continue
        state = row.get("waypoint_state") or "pending"
        if not force and state in {"sent", "received"}:
            skipped += 1
            continue
        try:
            send_signalement_waypoint(row)
            sent += 1
        except ValueError:
            failed += 1
        time.sleep(2)
    if sent or failed or cleared:
        store.add_journal(
            f"Waypoints de signalement : {sent} envoyé{'s' if sent > 1 else ''}"
            + (f", {cleared} suppression{'s' if cleared > 1 else ''}" if cleared else "")
            + (f", {failed} en échec" if failed else ""),
            "signalement",
        )
    return {"sent": sent, "failed": failed, "skipped": skipped, "cleared": cleared}


def catch_up_waypoints() -> None:
    for _ in range(30):
        if gateway.snapshot().get("state") == "connected":
            send_pending_waypoints(False)
            return
        time.sleep(2)


def ingest_signalement_clear(text: str) -> dict[str, Any] | None:
    signalement_id = parse_signalement_clear(text)
    if signalement_id is None:
        return None
    try:
        row = store.get_signalement(signalement_id)
    except ValueError:
        return None
    if not int(row.get("active", 1)):
        return None
    return disable_signalement(signalement_id, row.get("disable_reason") or "autre", announce=False)


def ingest_signalement(message: dict[str, Any], waypoint_received: bool = False) -> dict[str, Any] | None:
    text = (message.get("text") or "").strip()
    cleared = ingest_signalement_clear(text)
    if cleared:
        return cleared
    parsed = parse_signalement(text)
    if not parsed:
        return None
    if store.find_signalement_by_radio(text):
        return None
    latitude = parsed["latitude"]
    longitude = parsed["longitude"]
    if message.get("latitude") is not None and message.get("longitude") is not None:
        latitude = float(message["latitude"])
        longitude = float(message["longitude"])
    if latitude is None or longitude is None:
        fix = store.node_fix(message.get("from_id"))
        if not fix:
            saved_journal = store.add_journal(
                f"Signalement reçu sans position de {message.get('from_id') or 'radio'}",
                "signalement",
            )
            courante.record_signalement_sans_position(int(saved_journal["id"]), saved_journal["message"])
            return None
        latitude, longitude = fix
    saved = store.add_signalement(
        parsed["family"],
        parsed["type"],
        parsed["gravity"],
        parsed["callsign"],
        latitude,
        longitude,
        message.get("from_id"),
        "in",
        "received",
        "radio",
        radio_id=parsed["radio_id"],
        radio_text=text,
    )
    saved = decorate_signalement(saved)
    if waypoint_received:
        saved = decorate_signalement(store.set_signalement_waypoint(saved["id"], "received"))
    else:
        try:
            saved = send_signalement_waypoint(saved)
        except ValueError:
            saved = decorate_signalement(store.get_signalement(saved["id"]))
    store.add_journal(
        f"Signalement reçu {saved['id']} : {saved['family']} {saved['type']} · {saved['gravity_label']} · {saved['callsign']}",
        "signalement",
    )
    return saved


def publish(kind: str, payload: dict[str, Any]) -> None:
    signalement = None
    if kind == "node":
        store.upsert_node(payload)
    elif kind == "message" and payload.get("direction") == "in":
        saved = store.add_message("in", payload["text"], payload.get("from_id"), payload.get("to_id"))
        payload = saved
        store.add_journal(f"Message reçu de {saved.get('from_id')}: {saved['text']}", "message")
        signalement = ingest_signalement(saved)
    elif kind == "waypoint":
        description = (payload.get("description") or "").strip()
        local_id = local_id_from_waypoint(int(payload.get("waypoint_id") or 0))
        if payload.get("expire") == 1:
            if local_id is not None:
                try:
                    row = store.get_signalement(local_id)
                except ValueError:
                    row = None
                if row and int(row.get("active", 1)):
                    signalement = disable_signalement(local_id, "autre", announce=False)
        else:
            row = None
            if local_id is not None:
                try:
                    row = store.get_signalement(local_id)
                except ValueError:
                    row = None
            if row is not None and not int(row.get("active", 1)):
                request_inactive_waypoint_clear(local_id)
            else:
                signalement = ingest_signalement(
                    {
                        "text": description,
                        "from_id": payload.get("from_id"),
                        "latitude": payload.get("latitude"),
                        "longitude": payload.get("longitude"),
                    },
                    waypoint_received=True,
                )
            if (
                signalement is None
                and description
                and not parse_signalement(description)
            ):
                store.add_journal(
                    f"Waypoint reçu de {payload.get('from_id') or 'radio'} : {payload.get('name') or description}",
                    "signalement",
                )
    emit(kind, payload)
    if signalement:
        emit("signalement", signalement)
        emit("journal", {"kind": "signalement"})


gateway = MeshtasticGateway(publish)
app = FastAPI(title="MeshOP", version=__version__)
app.include_router(build_router(courante, emit))
sessions: set[str] = set()
PUBLIC_PATHS = {"/login", "/login.html", "/css/app.css", "/js/theme.js", "/api/login"}


def auth_required() -> bool:
    return bool(os.environ.get("MESHOP_WEB_PASSWORD", "").strip())


def _same(left: str, right: str) -> bool:
    left_b = left.encode("utf-8")
    right_b = right.encode("utf-8")
    if len(left_b) != len(right_b):
        return False
    return hmac.compare_digest(left_b, right_b)


def broker_status() -> dict[str, Any]:
    host = os.environ.get("MESHOP_MQTT_HOST", "127.0.0.1")
    port = int(os.environ.get("MESHOP_MQTT_INTERNAL_PORT", "1883"))
    try:
        with socket.create_connection((host, port), timeout=1):
            state = "up"
            detail = f"Broker MQTT local joignable sur le port {port}"
    except OSError:
        state = "down"
        detail = "Broker MQTT local injoignable"
    return {
        "state": state,
        "detail": detail,
        "host_port": int(os.environ.get("MESHOP_MQTT_PORT", "1884")),
        "user": os.environ.get("MESHOP_MQTT_USER", "meshop"),
    }


UI_ASSETS = (
    "/css/app.css",
    "/vendor/maplibre-gl.css",
    "/vendor/maplibre-gl.js",
    "/vendor/pmtiles.js",
    "/js/cop.js",
    "/js/geo.js",
    "/js/map-view.js",
    "/js/team-menu.js",
    "/js/signal.js",
    "/js/console.js",
    "/js/courante.js",
    "/js/activations.js",
    "/js/structure.js",
    "/js/carte.js",
    "/js/terrain.js",
    "/js/fenetre.js",
    "/js/settings.js",
    "/js/theme.js",
)


def ui_version() -> str:
    latest = 0
    for path in WEB.rglob("*"):
        if path.is_file() and path.suffix in {".js", ".css", ".html"}:
            latest = max(latest, int(path.stat().st_mtime))
    return str(latest or 1)


def html_page(name: str) -> HTMLResponse:
    html = (WEB / name).read_text(encoding="utf-8")
    version = ui_version()
    for asset in UI_ASSETS:
        html = html.replace(f'href="{asset}"', f'href="{asset}?v={version}"')
        html = html.replace(f'src="{asset}"', f'src="{asset}?v={version}"')
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


@app.middleware("http")
async def fresh_ui(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.endswith((".js", ".css", ".html")) or path in {"/", "/carte", "/terrain", "/login", "/settings"} or path.startswith("/fenetre/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.middleware("http")
async def require_login(request: Request, call_next):
    if not auth_required() or request.url.path in PUBLIC_PATHS:
        return await call_next(request)
    token = request.cookies.get("meshop_session")
    if token and token in sessions:
        return await call_next(request)
    if request.url.path.startswith("/api/") or request.url.path.startswith("/maps/"):
        return JSONResponse({"detail": "Authentification requise"}, status_code=401)
    return RedirectResponse("/login", status_code=302)


class JournalIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    kind: str = "note"


class ConfigIn(BaseModel):
    operation_name: str | None = None
    gateway_host: str | None = None
    gateway_port: int | None = None
    gateway_link: str | None = None
    gateway_serial: str | None = None


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=200)


class SignalementIn(BaseModel):
    family: str = Field(min_length=1, max_length=8)
    type: str = Field(min_length=1, max_length=8)
    gravity: int = 1
    callsign: str | None = Field(default=None, max_length=12)
    latitude: float
    longitude: float
    origin: str = "poste"


class SignalementDisableIn(BaseModel):
    reason: str = "autre"


class TeamIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    status: str = "disponible"
    node_id: str | None = None
    node_ids: list[str] | None = None
    latitude: float | None = None
    longitude: float | None = None


class TeamNodeIn(BaseModel):
    node_id: str = Field(min_length=1, max_length=32)


class LoginIn(BaseModel):
    username: str
    password: str


class NodeSettingsIn(BaseModel):
    owner: dict[str, Any] | None = None
    device: dict[str, Any] | None = None
    position: dict[str, Any] | None = None
    network: dict[str, Any] | None = None
    lora: dict[str, Any] | None = None
    channel: dict[str, Any] | None = None
    mqtt: dict[str, Any] | None = None
    radio_channel_name: str | None = None


class ExtractIn(BaseModel):
    name: str
    west: float
    south: float
    east: float
    north: float
    maxzoom: int = 14


@app.on_event("startup")
async def startup() -> None:
    global loop
    loop = asyncio.get_running_loop()
    if auth_required():
        load_secrets()
    config = store.read_config()
    env_host = os.environ.get("MESHOP_GATEWAY_HOST", "").strip()
    if env_host and not config.get("gateway_host"):
        config["gateway_host"] = env_host
        config = store.write_config(config)
    gateway.set_radio_channel_name(str(config.get("radio_channel_name") or "MeshOP-sign"))
    if config.get("gateway_link") == "usb" or config.get("gateway_host"):
        gateway.configure(
            config.get("gateway_host", ""),
            int(config.get("gateway_port") or 4403),
            str(config.get("gateway_link") or "tcp"),
            str(config.get("gateway_serial") or ""),
        )
        threading.Thread(target=catch_up_waypoints, name="meshop-waypoints", daemon=True).start()
    store.add_journal("Poste MeshOP démarré", "system")


@app.on_event("shutdown")
async def shutdown() -> None:
    gateway.stop()


@app.get("/api/status")
def status() -> dict[str, Any]:
    return {
        "version": __version__,
        "config": store.read_config(),
        "gateway": gateway.snapshot(),
        "maps": list_maps(DATA),
        "extract": extractor.status(),
        "broker": broker_status(),
        "operation": _current_operation_status(),
    }


def _current_operation_status() -> dict[str, Any] | None:
    try:
        current = courante.current_operation()
    except ValueError:
        return None
    return {
        "id": current["id"],
        "reference": current["reference"],
        "nom": current["nom"],
        "type_operation": current["type_operation"],
        "statut": current["statut"],
    }


@app.get("/api/node-settings")
def node_settings() -> dict[str, Any]:
    gateway.set_radio_channel_name(str(store.read_config().get("radio_channel_name") or "MeshOP-sign"))
    try:
        return gateway.settings()
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/node-settings")
def save_node_settings(payload: NodeSettingsIn) -> dict[str, Any]:
    data = payload.model_dump(exclude_none=True)
    channel_name = data.pop("radio_channel_name", None)
    details: list[str] = []
    if channel_name is not None:
        saved = store.read_config()
        saved["radio_channel_name"] = str(channel_name).strip() or "MeshOP-sign"
        store.write_config(saved)
        gateway.set_radio_channel_name(saved["radio_channel_name"])
        details.append(f"Canal MeshOP : {saved['radio_channel_name']}")
        store.add_journal(f"Canal MeshOP pour les waypoints et les positions : {saved['radio_channel_name']}", "system")
    if data:
        try:
            result = gateway.apply_settings(data)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        store.add_journal("Réglages du nœud Meshtastic envoyés", "system")
        details.append(result["detail"])
    if not details:
        raise HTTPException(status_code=400, detail="Aucun réglage à enregistrer.")
    return {"ok": True, "detail": " ".join(details)}


@app.get("/settings")
def settings_page() -> HTMLResponse:
    return html_page("settings.html")


@app.get("/carte")
def map_page() -> HTMLResponse:
    return html_page("carte.html")


@app.get("/terrain")
def terrain_page() -> HTMLResponse:
    return html_page("terrain.html")


@app.get("/fenetre/{name}")
def panel_page(name: str) -> HTMLResponse:
    if name not in {"noeuds", "equipes", "messages", "journal", "courante", "activations", "passerelle", "fonds", "signalements", "tableau", "structure"}:
        raise HTTPException(status_code=404, detail="Fenêtre inconnue")
    return html_page("fenetre.html")


@app.get("/login")
def login_page() -> HTMLResponse:
    return html_page("login.html")


@app.post("/api/login")
def login(payload: LoginIn) -> JSONResponse:
    creds = load_secrets() if auth_required() else {"web_user": "", "web_password": ""}
    if not (_same(payload.username, creds["web_user"]) and _same(payload.password, creds["web_password"])):
        raise HTTPException(status_code=401, detail="Identifiant ou mot de passe incorrect.")
    token = secrets.token_urlsafe(32)
    sessions.add(token)
    response = JSONResponse({"ok": True})
    response.set_cookie("meshop_session", token, httponly=True, samesite="lax")
    return response


@app.get("/api/nodes")
def nodes() -> list[dict[str, Any]]:
    return store.list_nodes()


@app.get("/api/teams")
def teams() -> list[dict[str, Any]]:
    return store.list_teams()


def team_node_ids(payload: TeamIn) -> list[str]:
    ids = list(payload.node_ids or [])
    if payload.node_id:
        ids.append(payload.node_id)
    return ids


@app.post("/api/teams")
def create_team(payload: TeamIn) -> dict[str, Any]:
    try:
        saved = store.save_team(
            payload.name,
            payload.status,
            team_node_ids(payload),
            latitude=payload.latitude,
            longitude=payload.longitude,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    store.add_journal(f"Équipe constituée : {saved['name']}", "team")
    publish("team", saved)
    return saved


@app.post("/api/teams/{team_id}")
def update_team(team_id: int, payload: TeamIn) -> dict[str, Any]:
    try:
        node_ids = team_node_ids(payload) if payload.node_ids is not None or payload.node_id else None
        saved = store.save_team(payload.name, payload.status, node_ids, team_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    store.add_journal(f"Équipe {saved['name']} : {saved['status']}", "team")
    publish("team", saved)
    return saved


@app.post("/api/teams/{team_id}/nodes")
def add_team_node(team_id: int, payload: TeamNodeIn) -> dict[str, Any]:
    try:
        saved = store.add_team_node(team_id, payload.node_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    store.add_journal(f"Équipe {saved['name']} : balise ajoutée", "team")
    publish("team", saved)
    return saved


@app.delete("/api/teams/{team_id}/nodes/{node_id}")
def remove_team_node(team_id: int, node_id: str) -> dict[str, Any]:
    try:
        saved = store.remove_team_node(team_id, node_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    store.add_journal(f"Équipe {saved['name']} : balise retirée", "team")
    publish("team", saved)
    return saved


@app.delete("/api/teams/{team_id}")
def delete_team(team_id: int) -> dict[str, Any]:
    try:
        store.delete_team(team_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    store.add_journal("Équipe dissoute", "team")
    publish("team", {"id": team_id, "deleted": True})
    return {"ok": True}


@app.get("/api/messages")
def messages() -> list[dict[str, Any]]:
    return store.list_messages()


@app.get("/api/signalements/catalog")
def signalements_catalog() -> dict[str, Any]:
    return signalement_catalog()


@app.get("/api/signalements")
def signalements() -> list[dict[str, Any]]:
    return [decorate_signalement(row) for row in store.list_signalements()]


@app.post("/api/signalements/{signalement_id}/disable")
def disable_signalement_route(signalement_id: int, payload: SignalementDisableIn) -> dict[str, Any]:
    reason = (payload.reason or "autre").strip().lower()
    if reason not in {"faux", "obsolete", "autre"}:
        raise HTTPException(status_code=400, detail="Le motif doit être faux, obsolete ou autre.")
    try:
        return disable_signalement(signalement_id, reason)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/signalements/waypoints")
def resend_signalement_waypoints() -> dict[str, Any]:
    if gateway.snapshot().get("state") != "connected":
        raise HTTPException(status_code=409, detail="La passerelle M7 n'est pas connectée.")
    return send_pending_waypoints(True)


@app.post("/api/signalements")
def create_signalement(payload: SignalementIn) -> dict[str, Any]:
    origin = "terrain" if payload.origin == "terrain" else "poste"
    try:
        fields = validate_signalement(
            payload.family,
            payload.type,
            payload.gravity,
            payload.callsign,
            payload.latitude,
            payload.longitude,
            "EQ" if origin == "terrain" else "PC",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    saved = store.add_signalement(
        fields["family"],
        fields["type"],
        fields["gravity"],
        fields["callsign"],
        fields["latitude"],
        fields["longitude"],
        gateway.snapshot().get("my_node_id"),
        "out",
        "pending",
        origin,
    )
    radio_text = encode_signalement(saved)
    if len(radio_text.encode("utf-8")) > 200:
        store.set_signalement_radio(saved["id"], radio_text, "failed", saved["id"])
        raise HTTPException(status_code=400, detail="Le signalement dépasse 200 octets.")
    store.set_signalement_radio(saved["id"], radio_text, "pending", saved["id"])
    radio_error = None
    radio_state = "sent"
    try:
        saved = send_signalement_waypoint({**saved, "radio_text": radio_text})
        radio_state = "sent"
    except ValueError as exc:
        radio_state = "failed"
        radio_error = str(exc)
    try:
        gateway.send_text(radio_text, channel=gateway.radio_channel_index())
        store.add_message("out", radio_text, gateway.snapshot().get("my_node_id"), "^all")
    except ValueError as exc:
        if radio_error:
            radio_error = f"{radio_error} ; {exc}"
        else:
            radio_error = f"waypoint envoyé, texte non envoyé ({exc})" if radio_state == "sent" else str(exc)
    saved = decorate_signalement(store.set_signalement_radio(saved["id"], radio_text, radio_state, saved["id"]))
    journal = (
        f"Signalement {saved['id']} : {saved['family']} {saved['type']} · {saved['gravity_label']} · {saved['callsign']}"
        f" · {saved['latitude']:.5f}, {saved['longitude']:.5f}"
    )
    if radio_error:
        journal += f" · {radio_error}"
    store.add_journal(journal, "signalement")
    emit("signalement", saved)
    if radio_error:
        saved["radio_error"] = radio_error
    return saved


@app.get("/api/journal")
def journal() -> list[dict[str, Any]]:
    return store.list_journal()


@app.post("/api/journal")
def add_journal(entry: JournalIn) -> dict[str, Any]:
    saved = store.add_journal(entry.message.strip(), entry.kind)
    publish("journal", saved)
    return saved


@app.get("/api/serial-ports")
def serial_ports() -> list[dict[str, str]]:
    return list_serial_ports()


@app.post("/api/config")
def save_config(payload: ConfigIn) -> dict[str, Any]:
    current = store.read_config()
    incoming = payload.model_dump(exclude_none=True)
    current.update(incoming)
    saved = store.write_config(current)
    courante.sync_current_name(saved.get("operation_name", ""))
    gateway.configure(
        saved.get("gateway_host", ""),
        int(saved.get("gateway_port") or 4403),
        str(saved.get("gateway_link") or "tcp"),
        str(saved.get("gateway_serial") or ""),
    )
    gateway_keys = {"gateway_host", "gateway_port", "gateway_link", "gateway_serial"}
    if gateway_keys.intersection(incoming):
        if saved.get("gateway_link") == "usb":
            detail = saved.get("gateway_serial") or "non configuré"
            store.add_journal(f"Nœud Meshtastic USB : {detail}", "system")
        else:
            store.add_journal(
                f"Passerelle Elecrow ThinkNode M7 : {saved.get('gateway_host') or 'non configurée'}",
                "system",
            )
    return saved


@app.post("/api/messages")
def send_message(payload: MessageIn) -> dict[str, Any]:
    try:
        gateway.send_text(payload.text)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    saved = store.add_message("out", payload.text.strip(), gateway.snapshot().get("my_node_id"), "^all")
    store.add_journal(f"Message envoyé : {saved['text']}", "message")
    emit("message", saved)
    return saved


@app.post("/api/extract")
def start_extract(payload: ExtractIn) -> dict[str, Any]:
    try:
        return extractor.start(
            payload.name,
            payload.west,
            payload.south,
            payload.east,
            payload.north,
            payload.maxzoom,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/extract")
def extract_status() -> dict[str, Any]:
    return extractor.status()


@app.get("/api/events")
async def events(request: Request) -> StreamingResponse:
    queue: asyncio.Queue = asyncio.Queue()
    listeners.add(queue)

    async def stream():
        try:
            yield "event: ready\ndata: {}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield "event: ping\ndata: {}\n\n"
                    continue
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        finally:
            listeners.discard(queue)

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.get("/maps/{kind}/{name}")
def serve_map(kind: str, name: str, request: Request):
    return range_response(resolve_map(kind, name, DATA), request)


@app.get("/")
def index() -> HTMLResponse:
    return html_page("index.html")


app.mount("/", StaticFiles(directory=WEB), name="web")
