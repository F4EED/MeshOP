"""Encodeur et décodeur protobuf minimal, limité aux champs utilisés par MeshOP.

Les numéros de champs suivent le protocole public Meshtastic. Ce module
n'embarque pas les fichiers .proto du projet Meshtastic.
"""

from __future__ import annotations

import struct
from typing import Any


def _varint(value: int) -> bytes:
    if value < 0:
        value &= (1 << 64) - 1
    out = bytearray()
    while value > 0x7F:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value & 0x7F)
    return bytes(out)


def _key(field: int, wire: int) -> bytes:
    return _varint((field << 3) | wire)


def encode_uint(field: int, value: int) -> bytes:
    return _key(field, 0) + _varint(value)


def encode_fixed32(field: int, value: int) -> bytes:
    return _key(field, 5) + struct.pack("<I", value & 0xFFFFFFFF)


def encode_sfixed32(field: int, value: int) -> bytes:
    return _key(field, 5) + struct.pack("<i", int(value))


def encode_bytes(field: int, value: bytes) -> bytes:
    return _key(field, 2) + _varint(len(value)) + value


def encode_string(field: int, value: str) -> bytes:
    return encode_bytes(field, value.encode("utf-8"))


def encode_bool(field: int, value: bool) -> bytes:
    return encode_uint(field, 1 if value else 0)


def encode_int(field: int, value: int) -> bytes:
    return encode_uint(field, value)


def encode_wire(field: int, wire: int, value: Any) -> bytes:
    if wire == 0:
        return encode_uint(field, int(value))
    if wire == 1:
        return _key(field, 1) + bytes(value)
    if wire == 2:
        return encode_bytes(field, bytes(value))
    if wire == 5:
        return _key(field, 5) + bytes(value)
    raise ValueError(f"Type protobuf non géré : {wire}")


def patch_message(raw: bytes, updates: dict[int, tuple[int, Any]]) -> bytes:
    fields = decode_fields(raw) if raw else {}
    out = bytearray()
    seen: set[int] = set()
    for field, values in fields.items():
        if field in updates:
            if field not in seen:
                wire, value = updates[field]
                out += encode_wire(field, wire, value)
                seen.add(field)
            continue
        for wire, value in values:
            out += encode_wire(field, wire, value)
    for field, (wire, value) in updates.items():
        if field not in seen:
            out += encode_wire(field, wire, value)
    return bytes(out)


def decode_fields(payload: bytes) -> dict[int, list[Any]]:
    fields: dict[int, list[Any]] = {}
    offset = 0
    length = len(payload)
    while offset < length:
        key, offset = _read_varint(payload, offset)
        field = key >> 3
        wire = key & 0x07
        if wire == 0:
            value, offset = _read_varint(payload, offset)
        elif wire == 1:
            value = payload[offset : offset + 8]
            offset += 8
        elif wire == 2:
            size, offset = _read_varint(payload, offset)
            value = payload[offset : offset + size]
            offset += size
        elif wire == 5:
            value = payload[offset : offset + 4]
            offset += 4
        else:
            raise ValueError(f"Type protobuf non géré : {wire}")
        fields.setdefault(field, []).append((wire, value))
    return fields


def first(fields: dict[int, list[Any]], field: int, default: Any = None) -> Any:
    values = fields.get(field)
    if not values:
        return default
    return values[0][1]


def as_int(value: Any, default: int | None = None) -> int | None:
    if value is None:
        return default
    if isinstance(value, int):
        return value
    return default


def as_int32(value: Any, default: int | None = None) -> int | None:
    number = as_int(value, default)
    if number is None:
        return default
    if number >= 2**63:
        number -= 2**64
    elif number >= 2**31:
        number -= 2**32
    return number


def as_fixed32(value: Any) -> int | None:
    if not isinstance(value, (bytes, bytearray)) or len(value) != 4:
        return None
    return struct.unpack("<I", value)[0]


def as_sfixed32(value: Any) -> int | None:
    if not isinstance(value, (bytes, bytearray)) or len(value) != 4:
        return None
    return struct.unpack("<i", value)[0]


def as_float(value: Any) -> float | None:
    if not isinstance(value, (bytes, bytearray)) or len(value) != 4:
        return None
    return struct.unpack("<f", value)[0]


def as_bool(value: Any) -> bool:
    return bool(as_int(value, 0))


def as_text(value: Any) -> str | None:
    if not isinstance(value, (bytes, bytearray)):
        return None
    return value.decode("utf-8", errors="replace")


def _read_varint(payload: bytes, offset: int) -> tuple[int, int]:
    result = 0
    shift = 0
    while True:
        if offset >= len(payload):
            raise ValueError("Varint tronqué")
        byte = payload[offset]
        offset += 1
        result |= (byte & 0x7F) << shift
        if byte < 0x80:
            return result, offset
        shift += 7
        if shift > 63:
            raise ValueError("Varint trop long")
