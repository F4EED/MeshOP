"""Application web locale MeshOP."""

from __future__ import annotations

import asyncio
import hmac
import json
import os
import secrets
import socket
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from meshop.bootstrap import load_secrets
from meshop.extract import Extractor
from meshop.maps import list_maps, range_response, resolve_map
from meshop.meshtastic_tcp import MeshtasticGateway
from meshop.store import Store

ROOT = Path(__file__).resolve().parents[2]
WEB = Path(os.environ.get("MESHOP_WEB", ROOT / "web"))
DATA = Path(os.environ.get("MESHOP_DATA", ROOT / "data"))

store = Store(DATA)
extractor = Extractor(DATA)
listeners: set[asyncio.Queue] = set()
loop: asyncio.AbstractEventLoop | None = None


def publish(kind: str, payload: dict[str, Any]) -> None:
    if kind == "node":
        store.upsert_node(payload)
    elif kind == "message" and payload.get("direction") == "in":
        saved = store.add_message("in", payload["text"], payload.get("from_id"), payload.get("to_id"))
        payload = saved
        store.add_journal(f"Message reçu de {saved.get('from_id')}: {saved['text']}", "message")
    event = {"kind": kind, "payload": payload}
    if loop is None:
        return
    for queue in list(listeners):
        loop.call_soon_threadsafe(queue.put_nowait, event)


gateway = MeshtasticGateway(publish)
app = FastAPI(title="MeshOP", version="0.1.0")
sessions: set[str] = set()
PUBLIC_PATHS = {"/login", "/login.html", "/css/app.css", "/api/login"}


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


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=200)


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
    if config.get("gateway_host"):
        gateway.configure(config["gateway_host"], int(config.get("gateway_port") or 4403))
    store.add_journal("Poste MeshOP démarré", "system")


@app.on_event("shutdown")
async def shutdown() -> None:
    gateway.stop()


@app.get("/api/status")
def status() -> dict[str, Any]:
    return {
        "config": store.read_config(),
        "gateway": gateway.snapshot(),
        "maps": list_maps(DATA),
        "extract": extractor.status(),
        "broker": broker_status(),
    }


@app.get("/api/node-settings")
def node_settings() -> dict[str, Any]:
    try:
        return gateway.settings()
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/node-settings")
def save_node_settings(payload: NodeSettingsIn) -> dict[str, Any]:
    try:
        result = gateway.apply_settings(payload.model_dump(exclude_none=True))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    store.add_journal("Réglages du nœud Meshtastic envoyés", "system")
    return result


@app.get("/settings")
def settings_page() -> FileResponse:
    return FileResponse(WEB / "settings.html")


@app.get("/carte")
def map_page() -> FileResponse:
    return FileResponse(WEB / "carte.html")


@app.get("/fenetre/{name}")
def panel_page(name: str) -> FileResponse:
    if name not in {"noeuds", "messages", "journal", "passerelle", "fonds"}:
        raise HTTPException(status_code=404, detail="Fenêtre inconnue")
    return FileResponse(WEB / "fenetre.html")


@app.get("/login")
def login_page() -> FileResponse:
    return FileResponse(WEB / "login.html")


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


@app.get("/api/messages")
def messages() -> list[dict[str, Any]]:
    return store.list_messages()


@app.get("/api/journal")
def journal() -> list[dict[str, Any]]:
    return store.list_journal()


@app.post("/api/journal")
def add_journal(entry: JournalIn) -> dict[str, Any]:
    saved = store.add_journal(entry.message.strip(), entry.kind)
    publish("journal", saved)
    return saved


@app.post("/api/config")
def save_config(payload: ConfigIn) -> dict[str, Any]:
    current = store.read_config()
    incoming = payload.model_dump(exclude_none=True)
    current.update(incoming)
    saved = store.write_config(current)
    gateway.configure(saved.get("gateway_host", ""), int(saved.get("gateway_port") or 4403))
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
    publish("message", saved)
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
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/", StaticFiles(directory=WEB), name="web")
