"""Lecture et écriture des réglages du nœud Meshtastic local.

Les numéros de champs suivent le protocole public Meshtastic. Aucun fichier
.proto du projet Meshtastic n'est embarqué.
"""

from __future__ import annotations

import base64
from typing import Any

from meshop.protobuf_wire import (
    as_bool,
    as_int,
    as_int32,
    as_text,
    decode_fields,
    encode_bool,
    encode_bytes,
    encode_string,
    encode_uint,
    first,
    patch_message,
)

ADMIN_APP = 6
ROLE_LABELS = {
    0: "Client",
    1: "Client muet",
    2: "Routeur",
    5: "Traceur",
    11: "Routeur tardif",
    12: "Client de base",
}
REGION_LABELS = {0: "Non définie", 3: "Union européenne 868 MHz"}
CHANNEL_ROLE_LABELS = {0: "Désactivé", 1: "Principal", 2: "Secondaire"}
PRESET_LABELS = {
    0: "Longue portée rapide",
    1: "Longue portée lente",
    3: "Moyenne portée lente",
    4: "Moyenne portée rapide",
    5: "Courte portée lente",
    6: "Courte portée rapide",
    7: "Longue portée modérée",
}


def parse_user(payload: bytes) -> dict[str, Any]:
    fields = decode_fields(payload)
    return {
        "id": as_text(first(fields, 1)) or "",
        "long_name": as_text(first(fields, 2)) or "",
        "short_name": as_text(first(fields, 3)) or "",
    }


def parse_device(payload: bytes) -> dict[str, Any]:
    fields = decode_fields(payload)
    role = as_int(first(fields, 1), 0) or 0
    return {
        "role": role,
        "role_label": ROLE_LABELS.get(role, str(role)),
        "rebroadcast_mode": as_int(first(fields, 6), 0) or 0,
        "node_info_broadcast_secs": as_int(first(fields, 7), 0) or 0,
    }


def parse_position(payload: bytes) -> dict[str, Any]:
    fields = decode_fields(payload)
    return {
        "position_broadcast_secs": as_int(first(fields, 1), 0) or 0,
        "position_broadcast_smart_enabled": as_bool(first(fields, 2)),
        "fixed_position": as_bool(first(fields, 3)),
    }


def parse_network(payload: bytes) -> dict[str, Any]:
    fields = decode_fields(payload)
    return {
        "wifi_enabled": as_bool(first(fields, 1)),
        "wifi_ssid": as_text(first(fields, 3)) or "",
        "eth_enabled": as_bool(first(fields, 6)),
        "address_mode": as_int(first(fields, 7), 0) or 0,
        "ntp_server": as_text(first(fields, 5)) or "",
    }


def parse_lora(payload: bytes) -> dict[str, Any]:
    fields = decode_fields(payload)
    region = as_int(first(fields, 7), 0) or 0
    preset = as_int(first(fields, 2), 0) or 0
    return {
        "use_preset": as_bool(first(fields, 1)),
        "modem_preset": preset,
        "modem_preset_label": PRESET_LABELS.get(preset, str(preset)),
        "region": region,
        "region_label": REGION_LABELS.get(region, str(region)),
        "hop_limit": as_int(first(fields, 8), 0) or 0,
        "tx_enabled": as_bool(first(fields, 9)),
        "tx_power": as_int32(first(fields, 10), 0) or 0,
        "channel_num": as_int(first(fields, 11), 0) or 0,
        "ignore_mqtt": as_bool(first(fields, 104)),
        "config_ok_to_mqtt": as_bool(first(fields, 105)),
    }


def parse_channel(payload: bytes) -> dict[str, Any]:
    fields = decode_fields(payload)
    settings_raw = first(fields, 2) or b""
    settings = decode_fields(settings_raw) if settings_raw else {}
    psk = first(settings, 2) or b""
    return {
        "index": as_int(first(fields, 1), 0) or 0,
        "role": as_int(first(fields, 3), 0) or 0,
        "name": as_text(first(settings, 3)) or "",
        "psk_set": bool(psk),
        "psk_base64": base64.b64encode(psk).decode("ascii") if psk else "",
        "uplink_enabled": as_bool(first(settings, 5)),
        "downlink_enabled": as_bool(first(settings, 6)),
        "settings_raw": settings_raw,
        "role_label": CHANNEL_ROLE_LABELS.get(as_int(first(fields, 3), 0) or 0, str(as_int(first(fields, 3), 0) or 0)),
        "enabled": (as_int(first(fields, 3), 0) or 0) != 0,
    }


def channel_public(channel: dict[str, Any]) -> dict[str, Any]:
    role = int(channel.get("role") or 0)
    return {
        "index": int(channel.get("index") or 0),
        "role": role,
        "role_label": CHANNEL_ROLE_LABELS.get(role, str(role)),
        "name": str(channel.get("name") or ""),
        "enabled": role != 0,
        "psk_set": bool(channel.get("psk_set")),
        "uplink_enabled": bool(channel.get("uplink_enabled")),
        "downlink_enabled": bool(channel.get("downlink_enabled")),
    }


def parse_mqtt(payload: bytes) -> dict[str, Any]:
    fields = decode_fields(payload)
    return {
        "enabled": as_bool(first(fields, 1)),
        "address": as_text(first(fields, 2)) or "",
        "username": as_text(first(fields, 3)) or "",
        "password_set": bool(first(fields, 4)),
        "encryption_enabled": as_bool(first(fields, 5)),
        "tls_enabled": as_bool(first(fields, 7)),
        "root": as_text(first(fields, 8)) or "",
        "proxy_to_client_enabled": as_bool(first(fields, 9)),
    }


def config_section(payload: bytes) -> tuple[str, bytes] | None:
    fields = decode_fields(payload)
    mapping = {1: "device", 2: "position", 4: "network", 6: "lora"}
    for field, name in mapping.items():
        raw = first(fields, field)
        if isinstance(raw, (bytes, bytearray)):
            return name, bytes(raw)
    return None


def module_section(payload: bytes) -> tuple[str, bytes] | None:
    fields = decode_fields(payload)
    raw = first(fields, 1)
    if isinstance(raw, (bytes, bytearray)):
        return "mqtt", bytes(raw)
    return None


def admin_session_passkey(payload: bytes) -> bytes | None:
    fields = decode_fields(payload)
    key = first(fields, 101)
    if isinstance(key, (bytes, bytearray)) and key:
        return bytes(key)
    return None


def build_owner(long_name: str, short_name: str) -> bytes:
    long_name = long_name.strip()
    short_name = short_name.strip()
    if not long_name or not short_name:
        raise ValueError("Le nom long et le nom court sont obligatoires.")
    if len(long_name.encode("utf-8")) > 24:
        raise ValueError("Le nom long dépasse 24 octets.")
    if len(short_name.encode("utf-8")) > 4:
        raise ValueError("Le nom court dépasse 4 octets.")
    return encode_string(2, long_name) + encode_string(3, short_name)


def build_device(raw: bytes, data: dict[str, Any]) -> bytes:
    updates = {
        1: (0, int(data["role"])),
        6: (0, int(data["rebroadcast_mode"])),
        7: (0, int(data["node_info_broadcast_secs"])),
    }
    return encode_bytes(1, patch_message(raw, updates))


def build_position(raw: bytes, data: dict[str, Any]) -> bytes:
    updates = {
        1: (0, int(data["position_broadcast_secs"])),
        2: (0, 1 if data.get("position_broadcast_smart_enabled") else 0),
        3: (0, 1 if data.get("fixed_position") else 0),
    }
    return encode_bytes(2, patch_message(raw, updates))


def build_network(raw: bytes, data: dict[str, Any]) -> bytes:
    updates: dict[int, tuple[int, Any]] = {
        1: (0, 1 if data.get("wifi_enabled") else 0),
        6: (0, 1 if data.get("eth_enabled") else 0),
        7: (0, int(data.get("address_mode") or 0)),
    }
    ssid = str(data.get("wifi_ssid") or "")
    updates[3] = (2, ssid.encode("utf-8"))
    wifi_psk = data.get("wifi_psk")
    if wifi_psk:
        updates[4] = (2, str(wifi_psk).encode("utf-8"))
    ntp = str(data.get("ntp_server") or "")
    if ntp:
        updates[5] = (2, ntp.encode("utf-8"))
    return encode_bytes(4, patch_message(raw, updates))


def build_lora(raw: bytes, data: dict[str, Any]) -> bytes:
    hop = int(data["hop_limit"])
    if hop < 0 or hop > 7:
        raise ValueError("Le nombre de sauts doit être compris entre 0 et 7.")
    updates = {
        1: (0, 1 if data.get("use_preset") else 0),
        2: (0, int(data["modem_preset"])),
        7: (0, int(data["region"])),
        8: (0, hop),
        9: (0, 1 if data.get("tx_enabled") else 0),
        10: (0, int(data.get("tx_power") or 0)),
        11: (0, int(data.get("channel_num") or 0)),
        104: (0, 1 if data.get("ignore_mqtt") else 0),
        105: (0, 1 if data.get("config_ok_to_mqtt") else 0),
    }
    return encode_bytes(6, patch_message(raw, updates))


def build_channel(current: dict[str, Any], data: dict[str, Any]) -> bytes:
    name = str(data.get("name") or "").strip()
    if len(name.encode("utf-8")) > 11:
        raise ValueError("Le nom de canal dépasse 11 octets.")
    settings_updates: dict[int, tuple[int, Any]] = {
        3: (2, name.encode("utf-8")),
        5: (0, 1 if data.get("uplink_enabled") else 0),
        6: (0, 1 if data.get("downlink_enabled") else 0),
    }
    psk_text = str(data.get("psk_base64") or "").strip()
    if psk_text:
        try:
            psk = base64.b64decode(psk_text, validate=True)
        except Exception as exc:  # noqa: BLE001
            raise ValueError("La clé de canal doit être en Base64.") from exc
        if len(psk) not in {0, 1, 16, 32}:
            raise ValueError("La clé de canal doit faire 0, 1, 16 ou 32 octets.")
        settings_updates[2] = (2, psk)
    settings = patch_message(current.get("settings_raw") or b"", settings_updates)
    channel = (
        encode_uint(1, int(current.get("index") or 0))
        + encode_bytes(2, settings)
        + encode_uint(3, int(current.get("role") or 1))
    )
    return channel


def build_mqtt(raw: bytes, data: dict[str, Any]) -> bytes:
    updates: dict[int, tuple[int, Any]] = {
        1: (0, 1 if data.get("enabled") else 0),
        2: (2, str(data.get("address") or "").encode("utf-8")),
        3: (2, str(data.get("username") or "").encode("utf-8")),
        5: (0, 1 if data.get("encryption_enabled") else 0),
        7: (0, 1 if data.get("tls_enabled") else 0),
        8: (2, str(data.get("root") or "msh").encode("utf-8")),
        9: (0, 1 if data.get("proxy_to_client_enabled") else 0),
    }
    password = data.get("password")
    if password:
        updates[4] = (2, str(password).encode("utf-8"))
    return encode_bytes(1, patch_message(raw, updates))


def admin_message(field: int, payload: bytes | None = None, flag: bool | None = None, passkey: bytes | None = None) -> bytes:
    if payload is not None:
        body = encode_bytes(field, payload)
    elif flag is not None:
        body = encode_bool(field, flag)
    else:
        body = encode_uint(field, 1)
    if passkey:
        body += encode_bytes(101, passkey)
    return body
