"""Client Meshtastic : TCP vers la passerelle Ethernet, ou USB vers un nœud.

Le ThinkNode M7 expose l'API téléphone sur Ethernet, port 4403.
Un nœud Meshtastic branché en USB expose la même trame, à 115200 bauds.
Un seul client peut tenir la liaison à la fois.
"""

from __future__ import annotations

import socket
import struct
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable

from meshop.node_admin import (
    ADMIN_APP,
    admin_message,
    admin_session_passkey,
    build_channel,
    build_device,
    build_lora,
    build_mqtt,
    build_network,
    build_owner,
    build_position,
    channel_public,
    config_section,
    module_section,
    parse_channel,
    parse_device,
    parse_lora,
    parse_mqtt,
    parse_network,
    parse_position,
    parse_user,
)
from meshop.protobuf_wire import (
    as_fixed32,
    as_float,
    as_int,
    as_int32,
    as_sfixed32,
    as_text,
    decode_fields,
    encode_bool,
    encode_bytes,
    encode_fixed32,
    encode_sfixed32,
    encode_string,
    encode_uint,
    first,
)

START1 = 0x94
START2 = 0xC3
BROADCAST = 0xFFFFFFFF
TEXT_MESSAGE_APP = 1
POSITION_APP = 3
NODEINFO_APP = 4
WAYPOINT_APP = 8
WAYPOINT_ICON = 0x26A0

EventHandler = Callable[[str, dict[str, Any]], None]


def node_id_from_num(num: int) -> str:
    return f"!{num:08x}"


class MeshtasticGateway:
    def __init__(self, on_event: EventHandler) -> None:
        self.on_event = on_event
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._sock: socket.socket | None = None
        self.host = ""
        self.port = 4403
        self.link = "tcp"
        self.serial_port = ""
        self.state = "idle"
        self.detail = "Passerelle non configurée"
        self.my_node_num: int | None = None
        self.firmware: str | None = None
        self._packet_id = int(time.time()) & 0xFFFFFFFF
        self._heartbeat_nonce = 2
        self._send_lock = threading.Lock()
        self._radio = self._empty_radio()
        self.radio_channel_name = "MeshOP-sign"

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "state": self.state,
                "detail": self.detail,
                "host": self.host,
                "port": self.port,
                "link": self.link,
                "serial_port": self.serial_port,
                "model": "Nœud Meshtastic" if self.link == "usb" else "Elecrow ThinkNode M7",
                "my_node_num": self.my_node_num,
                "my_node_id": node_id_from_num(self.my_node_num) if self.my_node_num is not None else None,
                "firmware": self.firmware,
            }

    @staticmethod
    def _empty_radio() -> dict[str, Any]:
        return {
            "owner": {},
            "device_raw": b"",
            "position_raw": b"",
            "network_raw": b"",
            "lora_raw": b"",
            "mqtt_raw": b"",
            "channel": {},
            "channels": {},
            "session_passkey": b"",
        }

    def set_radio_channel_name(self, name: str) -> None:
        self.radio_channel_name = (name or "").strip() or "MeshOP-sign"

    def channels(self) -> list[dict[str, Any]]:
        with self._lock:
            items = [channel_public(channel) for channel in (self._radio.get("channels") or {}).values()]
        items.sort(key=lambda item: item["index"])
        return items

    def radio_channel_index(self) -> int:
        wanted = (self.radio_channel_name or "MeshOP-sign").strip()
        channels = [channel for channel in self.channels() if channel.get("enabled")]
        for channel in channels:
            if channel.get("name") == wanted:
                return int(channel["index"])
        for channel in channels:
            if (channel.get("name") or "").lower() == wanted.lower():
                return int(channel["index"])
        raise ValueError(f"Le canal {wanted} n'est pas présent sur le M7.")

    def settings(self) -> dict[str, Any]:
        with self._lock:
            if self.state != "connected":
                raise ValueError("La passerelle M7 n'est pas connectée.")
            radio = self._radio
            channel = dict(radio.get("channel") or {})
            channel.pop("settings_raw", None)
            channel.pop("psk_base64", None)
            channels = [channel_public(item) for item in (radio.get("channels") or {}).values()]
        channels.sort(key=lambda item: item["index"])
        try:
            radio_index = self.radio_channel_index()
            radio_error = ""
        except ValueError as exc:
            radio_index = None
            radio_error = str(exc)
        return {
            "node_id": node_id_from_num(self.my_node_num) if self.my_node_num is not None else None,
            "firmware": self.firmware,
            "owner": dict(radio.get("owner") or {}),
            "device": parse_device(radio["device_raw"]) if radio.get("device_raw") else {},
            "position": parse_position(radio["position_raw"]) if radio.get("position_raw") else {},
            "network": parse_network(radio["network_raw"]) if radio.get("network_raw") else {},
            "lora": parse_lora(radio["lora_raw"]) if radio.get("lora_raw") else {},
            "channel": channel,
            "channels": channels,
            "radio_channel_name": self.radio_channel_name,
            "radio_channel_index": radio_index,
            "radio_channel_error": radio_error,
            "mqtt": parse_mqtt(radio["mqtt_raw"]) if radio.get("mqtt_raw") else {},
        }

    def apply_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.state != "connected" or self.my_node_num is None:
            raise ValueError("La passerelle M7 n'est pas connectée.")
        with self._lock:
            radio = {
                "owner": dict(self._radio.get("owner") or {}),
                "device_raw": self._radio.get("device_raw") or b"",
                "position_raw": self._radio.get("position_raw") or b"",
                "network_raw": self._radio.get("network_raw") or b"",
                "lora_raw": self._radio.get("lora_raw") or b"",
                "mqtt_raw": self._radio.get("mqtt_raw") or b"",
                "channel": dict(self._radio.get("channel") or {}),
                "channels": dict(self._radio.get("channels") or {}),
                "session_passkey": self._radio.get("session_passkey") or b"",
            }
        passkey = radio["session_passkey"] or None
        self._send_admin(admin_message(64, flag=True, passkey=passkey))
        if payload.get("owner"):
            owner = payload["owner"]
            self._send_admin(admin_message(32, build_owner(owner.get("long_name", ""), owner.get("short_name", "")), passkey=passkey))
        if payload.get("device"):
            self._send_admin(admin_message(34, build_device(radio["device_raw"], payload["device"]), passkey=passkey))
        if payload.get("position"):
            self._send_admin(admin_message(34, build_position(radio["position_raw"], payload["position"]), passkey=passkey))
        if payload.get("network"):
            self._send_admin(admin_message(34, build_network(radio["network_raw"], payload["network"]), passkey=passkey))
        if payload.get("lora"):
            self._send_admin(admin_message(34, build_lora(radio["lora_raw"], payload["lora"]), passkey=passkey))
        if payload.get("channel"):
            self._send_admin(admin_message(33, build_channel(radio["channel"], payload["channel"]), passkey=passkey))
        if payload.get("mqtt"):
            self._send_admin(admin_message(35, build_mqtt(radio["mqtt_raw"], payload["mqtt"]), passkey=passkey))
        self._send_admin(admin_message(65, flag=True, passkey=passkey))
        time.sleep(0.4)
        return {"ok": True, "detail": "Réglages envoyés au nœud. Il peut redémarrer."}

    def configure(
        self,
        host: str,
        port: int = 4403,
        link: str = "tcp",
        serial_port: str = "",
    ) -> None:
        host = (host or "").strip()
        link = "usb" if str(link or "").strip().lower() == "usb" else "tcp"
        serial_port = (serial_port or "").strip()
        with self._lock:
            changed = (
                host != self.host
                or int(port) != self.port
                or link != self.link
                or serial_port != self.serial_port
            )
            self.host = host
            self.port = int(port) or 4403
            self.link = link
            self.serial_port = serial_port
        if link == "usb":
            if not serial_port:
                self.stop()
                self._set_state("idle", "Indiquez le port USB du nœud Meshtastic")
                return
        elif not host:
            self.stop()
            self._set_state("idle", "Indiquez l'adresse IP de l'Elecrow ThinkNode M7")
            return
        if changed or self._thread is None or not self._thread.is_alive():
            self.start()

    def start(self) -> None:
        self.stop()
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="m7-tcp", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        sock = self._sock
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except (OSError, AttributeError):
                pass
            try:
                sock.close()
            except OSError:
                pass
        thread = self._thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=2)
        self._sock = None

    def send_text(self, text: str, channel: int | None = None) -> None:
        text = text.strip()
        if not text:
            raise ValueError("Le message est vide.")
        if len(text.encode("utf-8")) > 200:
            raise ValueError("Le message dépasse 200 octets.")
        if self.state != "connected":
            raise ValueError("La passerelle M7 n'est pas connectée.")
        self._broadcast(TEXT_MESSAGE_APP, text.encode("utf-8"), channel=0 if channel is None else channel)

    def send_waypoint(
        self,
        waypoint_id: int,
        latitude: float,
        longitude: float,
        name: str,
        description: str,
        expire: int = 0,
        icon: int = WAYPOINT_ICON,
    ) -> None:
        if self.state != "connected":
            raise ValueError("La passerelle M7 n'est pas connectée.")
        waypoint_id = int(waypoint_id) & 0xFFFFFFFF
        if waypoint_id == 0:
            raise ValueError("L'identifiant du waypoint est invalide.")
        name = (name or "").strip()[:30]
        description = (description or "").strip()[:100]
        if not name and int(expire) != 1:
            raise ValueError("Le waypoint demande un nom.")
        # locked_to à 0 : certains clients ignorent toute mise à jour d’un
        # waypoint verrouillé, y compris expire=1, et garderaient le point.
        payload = (
            encode_uint(1, waypoint_id)
            + encode_sfixed32(2, int(round(float(latitude) * 1e7)))
            + encode_sfixed32(3, int(round(float(longitude) * 1e7)))
            + encode_uint(4, int(expire) & 0xFFFFFFFF)
            + encode_uint(5, 0)
            + encode_string(6, name)
            + encode_string(7, description)
            + encode_fixed32(8, int(icon) & 0xFFFFFFFF)
        )
        self._broadcast(WAYPOINT_APP, payload, channel=self.radio_channel_index())

    def send_position(self, latitude: float, longitude: float, channel: int | None = None) -> None:
        if self.state != "connected":
            raise ValueError("La passerelle M7 n'est pas connectée.")
        payload = (
            encode_sfixed32(1, int(round(float(latitude) * 1e7)))
            + encode_sfixed32(2, int(round(float(longitude) * 1e7)))
        )
        target = self.radio_channel_index() if channel is None else int(channel)
        self._broadcast(POSITION_APP, payload, channel=target)

    def _broadcast(self, port: int, payload: bytes, channel: int = 0) -> None:
        self._packet_id = (self._packet_id + 1) & 0xFFFFFFFF or 1
        data = encode_uint(1, port) + encode_bytes(2, payload)
        packet = (
            encode_fixed32(2, BROADCAST)
            + encode_uint(3, int(channel) & 0xFFFFFFFF)
            + encode_bytes(4, data)
            + encode_fixed32(6, self._packet_id)
            + encode_bool(10, True)
        )
        self._send(encode_bytes(1, packet))

    def _send_admin(self, admin: bytes) -> None:
        if self.my_node_num is None:
            raise ValueError("Nœud local inconnu.")
        self._packet_id = (self._packet_id + 1) & 0xFFFFFFFF or 1
        data = encode_uint(1, ADMIN_APP) + encode_bytes(2, admin) + encode_bool(3, True)
        packet = (
            encode_fixed32(2, self.my_node_num)
            + encode_bytes(4, data)
            + encode_fixed32(6, self._packet_id)
            + encode_bool(10, True)
        )
        self._send(encode_bytes(1, packet))

    def _run(self) -> None:
        while not self._stop.is_set():
            link, host, port, serial_port = self.link, self.host, self.port, self.serial_port
            if link == "usb":
                if not serial_port:
                    return
            elif not host:
                return
            try:
                self._session(link, host, port, serial_port)
            except Exception as exc:  # noqa: BLE001 - la boucle doit survivre à une coupure
                if self._stop.is_set():
                    return
                self._set_state("error", f"Connexion au nœud interrompue : {exc}")
                self.on_event("gateway", self.snapshot())
                self._stop.wait(3)

    def _session(self, link: str, host: str, port: int, serial_port: str) -> None:
        if link == "usb":
            self._set_state("connecting", f"Connexion USB à {serial_port}")
        else:
            self._set_state("connecting", f"Connexion à {host}:{port}")
        with self._lock:
            self._radio = self._empty_radio()
        self.on_event("gateway", self.snapshot())
        sock = _open_usb(serial_port) if link == "usb" else socket.create_connection((host, port), timeout=8)
        sock.settimeout(1.0)
        self._sock = sock
        sock.sendall(bytes([START1, START1, START1, START1]))
        self._send(encode_uint(3, 69420))
        stage = 1
        last_heartbeat = time.time()
        buffer = bytearray()
        while not self._stop.is_set():
            if time.time() - last_heartbeat > 30:
                self._send_heartbeat()
                last_heartbeat = time.time()
            try:
                chunk = sock.recv(4096)
            except socket.timeout:
                continue
            if not chunk:
                if link == "usb":
                    continue
                raise ConnectionError("le nœud a fermé la liaison")
            buffer.extend(chunk)
            for payload in _frames(buffer):
                stage = self._handle_from_radio(payload, stage)
        self._send(encode_bool(4, True))

    def _handle_from_radio(self, payload: bytes, stage: int) -> int:
        fields = decode_fields(payload)
        if 3 in fields:
            info = decode_fields(first(fields, 3))
            self.my_node_num = as_int(first(info, 1))
        if 13 in fields:
            meta = decode_fields(first(fields, 13))
            self.firmware = as_text(first(meta, 1))
        if 5 in fields:
            section = config_section(first(fields, 5))
            if section:
                name, raw = section
                with self._lock:
                    self._radio[f"{name}_raw"] = raw
        if 9 in fields:
            section = module_section(first(fields, 9))
            if section:
                _, raw = section
                with self._lock:
                    self._radio["mqtt_raw"] = raw
        if 10 in fields:
            self._remember_channel(parse_channel(first(fields, 10)))
        if 4 in fields:
            self._handle_node_info(first(fields, 4))
        if 2 in fields:
            self._handle_packet(first(fields, 2))
        if as_int(first(fields, 8)):
            raise ConnectionError("le M7 a redémarré")
        complete = as_int(first(fields, 7))
        if complete == 69420 and stage == 1:
            time.sleep(0.1)
            self._send_heartbeat()
            time.sleep(0.1)
            self._send(encode_uint(3, 69421))
            return 2
        if complete == 69421 and stage == 2:
            label = self.firmware or "firmware inconnu"
            cible = self.serial_port if self.link == "usb" else "Elecrow ThinkNode M7"
            self._set_state("connected", f"{cible} connecté, {label}")
            self.on_event("gateway", self.snapshot())
            try:
                self._send_admin(admin_message(3, flag=True))
                self._request_channels()
            except Exception:
                pass
            return 3
        return stage

    def _handle_node_info(self, payload: bytes) -> None:
        fields = decode_fields(payload)
        num = as_int(first(fields, 1))
        if num is None:
            return
        node: dict[str, Any] = {
            "node_num": num,
            "node_id": node_id_from_num(num),
            "snr": as_float(first(fields, 4)),
            "hops": as_int(first(fields, 9)),
            "source": "meshtastic",
        }
        if 2 in fields:
            user = decode_fields(first(fields, 2))
            node["long_name"] = as_text(first(user, 2))
            node["short_name"] = as_text(first(user, 3))
            user_id = as_text(first(user, 1))
            if user_id:
                node["node_id"] = user_id
            if self.my_node_num is not None and num == self.my_node_num:
                with self._lock:
                    self._radio["owner"] = parse_user(first(fields, 2))
        if 3 in fields:
            node.update(_position(first(fields, 3)))
        heard = as_fixed32(first(fields, 5))
        if heard:
            node["last_heard"] = datetime.fromtimestamp(heard, timezone.utc).replace(microsecond=0).isoformat()
        self.on_event("node", node)

    def _handle_packet(self, payload: bytes) -> None:
        fields = decode_fields(payload)
        decoded = first(fields, 4)
        if not isinstance(decoded, (bytes, bytearray)):
            return
        data = decode_fields(decoded)
        port = as_int(first(data, 1), 0) or 0
        body = first(data, 2) or b""
        sender_num = as_fixed32(first(fields, 1))
        if sender_num is None:
            return
        sender = node_id_from_num(sender_num)
        rx_time = as_fixed32(first(fields, 7))
        heard = (
            datetime.fromtimestamp(rx_time, timezone.utc).replace(microsecond=0).isoformat()
            if rx_time
            else datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        )
        if port == POSITION_APP and isinstance(body, (bytes, bytearray)):
            node = {"node_id": sender, "node_num": sender_num, "last_heard": heard, "source": "meshtastic"}
            node.update(_position(body))
            snr = as_float(first(fields, 8))
            if snr is not None:
                node["snr"] = snr
            self.on_event("node", node)
        elif port == NODEINFO_APP and isinstance(body, (bytes, bytearray)):
            user = decode_fields(body)
            self.on_event(
                "node",
                {
                    "node_id": as_text(first(user, 1)) or sender,
                    "node_num": sender_num,
                    "long_name": as_text(first(user, 2)),
                    "short_name": as_text(first(user, 3)),
                    "last_heard": heard,
                    "source": "meshtastic",
                },
            )
        elif port == ADMIN_APP and isinstance(body, (bytes, bytearray)):
            key = admin_session_passkey(body)
            if key:
                with self._lock:
                    known = bool(self._radio.get("session_passkey"))
                    self._radio["session_passkey"] = key
                if not known:
                    try:
                        self._request_channels()
                    except Exception:
                        pass
            admin = decode_fields(body)
            if 4 in admin:
                with self._lock:
                    self._radio["owner"] = parse_user(first(admin, 4))
            if 6 in admin:
                section = config_section(first(admin, 6))
                if section:
                    name, raw = section
                    with self._lock:
                        self._radio[f"{name}_raw"] = raw
            if 2 in admin:
                self._remember_channel(parse_channel(first(admin, 2)))
            if 8 in admin:
                section = module_section(first(admin, 8))
                if section:
                    with self._lock:
                        self._radio["mqtt_raw"] = section[1]
        elif port == TEXT_MESSAGE_APP and isinstance(body, (bytes, bytearray)):
            text = body.decode("utf-8", errors="replace")
            self.on_event(
                "message",
                {
                    "direction": "in",
                    "from_id": sender,
                    "to_id": "^all",
                    "text": text,
                    "created_at": heard,
                },
            )
        elif port == WAYPOINT_APP and isinstance(body, (bytes, bytearray)):
            waypoint = decode_fields(body)
            lat_i = as_sfixed32(first(waypoint, 2))
            lon_i = as_sfixed32(first(waypoint, 3))
            self.on_event(
                "waypoint",
                {
                    "from_id": sender,
                    "waypoint_id": as_int(first(waypoint, 1), 0) or 0,
                    "latitude": None if lat_i is None else lat_i / 1e7,
                    "longitude": None if lon_i is None else lon_i / 1e7,
                    "expire": as_int(first(waypoint, 4), 0) or 0,
                    "name": as_text(first(waypoint, 6)) or "",
                    "description": as_text(first(waypoint, 7)) or "",
                    "created_at": heard,
                },
            )

    def _remember_channel(self, channel: dict[str, Any]) -> None:
        index = int(channel.get("index") or 0)
        with self._lock:
            channels = dict(self._radio.get("channels") or {})
            channels[index] = channel
            self._radio["channels"] = channels
            if channel.get("role") == 1 or index == 0:
                self._radio["channel"] = channel

    def _request_channels(self) -> None:
        with self._lock:
            passkey = self._radio.get("session_passkey") or None
        for index in range(8):
            body = encode_uint(1, index)
            if passkey:
                body += encode_bytes(101, passkey)
            self._send_admin(body)

    def _send_heartbeat(self) -> None:
        self._heartbeat_nonce += 1
        heartbeat = encode_uint(1, self._heartbeat_nonce)
        self._send(encode_bytes(7, heartbeat))

    def _send(self, payload: bytes) -> None:
        sock = self._sock
        if sock is None:
            raise ConnectionError("liaison au nœud absente")
        header = bytes([START1, START2, (len(payload) >> 8) & 0xFF, len(payload) & 0xFF])
        with self._send_lock:
            sock.sendall(header + payload)

    def _set_state(self, state: str, detail: str) -> None:
        with self._lock:
            self.state = state
            self.detail = detail


def _position(payload: bytes) -> dict[str, Any]:
    fields = decode_fields(payload)
    lat_i = as_sfixed32(first(fields, 1))
    lon_i = as_sfixed32(first(fields, 2))
    result: dict[str, Any] = {}
    if lat_i is not None and lon_i is not None and not (lat_i == 0 and lon_i == 0):
        result["latitude"] = lat_i / 1e7
        result["longitude"] = lon_i / 1e7
    altitude = as_int32(first(fields, 3))
    if altitude is not None:
        result["altitude"] = altitude
    return result


class _UsbLink:
    """Port série Meshtastic : même trame que le TCP, 115200 bauds."""

    def __init__(self, port: str) -> None:
        try:
            import serial
        except ImportError as exc:
            raise ConnectionError("La liaison USB demande le module pyserial") from exc
        self._serial = serial.Serial(port=port, baudrate=115200, timeout=1)

    def settimeout(self, _timeout: float) -> None:
        return

    def sendall(self, data: bytes) -> None:
        self._serial.write(data)
        self._serial.flush()

    def recv(self, size: int) -> bytes:
        chunk = self._serial.read(size)
        return chunk or b""

    def shutdown(self, _how: int) -> None:
        return

    def close(self) -> None:
        self._serial.close()


def _open_usb(port: str) -> _UsbLink:
    port = (port or "").strip()
    upper = port.upper()
    linux = port.startswith("/dev/tty") and all(char.isalnum() or char in "/_" for char in port)
    windows = upper.startswith("COM") and upper[3:].isdigit()
    if not (linux or windows):
        raise ConnectionError("Port USB invalide")
    return _UsbLink(port)


def list_serial_ports() -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    try:
        from serial.tools import list_ports

        for item in list_ports.comports():
            device = str(item.device)
            if device in seen:
                continue
            seen.add(device)
            found.append({"device": device, "label": item.description or device})
    except Exception:
        pass
    from glob import glob

    for pattern in ("/dev/ttyUSB*", "/dev/ttyACM*", "/dev/ttyAMA*"):
        for path in sorted(glob(pattern)):
            if path in seen:
                continue
            seen.add(path)
            found.append({"device": path, "label": path})
    return found


def _frames(buffer: bytearray) -> list[bytes]:
    frames: list[bytes] = []
    while True:
        start = buffer.find(bytes([START1, START2]))
        if start < 0:
            if buffer and buffer[-1] == START1:
                del buffer[:-1]
            else:
                buffer.clear()
            break
        if start:
            del buffer[:start]
        if len(buffer) < 4:
            break
        size = (buffer[2] << 8) | buffer[3]
        if size > 8192:
            del buffer[0]
            continue
        if len(buffer) < 4 + size:
            break
        frames.append(bytes(buffer[4 : 4 + size]))
        del buffer[: 4 + size]
    return frames
