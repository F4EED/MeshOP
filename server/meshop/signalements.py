"""Catalogue et trame radio des signalements MeshOP."""

from __future__ import annotations

import re
from typing import Any

FAMILIES: dict[str, dict[str, Any]] = {
    "CLI": {
        "label": "Climatique",
        "types": {
            "TEMP": "Tempête",
            "PREC": "Précipitations",
            "INOND": "Inondation",
            "VENT": "Vent",
            "SECH": "Sécheresse",
            "TERR": "Mouvement de terrain",
        },
    },
    "TECH": {
        "label": "Technologique",
        "types": {
            "INDUS": "Industriel",
            "NUCL": "Nucléaire",
            "TMD": "Transport de matières dangereuses",
            "RESEAU": "Réseau",
            "OUVR": "Ouvrage",
        },
    },
    "ROUT": {
        "label": "Routier",
        "types": {
            "ACCI": "Accident",
            "DEGR": "Dégradation",
            "OBST": "Obstacle",
            "BLOC": "Blocage",
            "METEO": "Météo routière",
            "EXPL": "Explosion",
        },
    },
    "SATER": {
        "label": "SATER",
        "types": {
            "DETR": "Détection",
            "AER": "Aéronef",
            "SAUV": "Sauvetage",
        },
    },
    "ENER": {
        "label": "Énergie",
        "types": {
            "COUP": "Coupure",
            "PYL": "Pylône",
            "TRSF": "Transformateur",
        },
    },
    "DPS": {
        "label": "DPS",
        "types": {
            "VICT": "Victime",
            "PS": "Poste de secours",
            "VPSP": "VPSP",
            "VLOG": "Véhicule logistique",
            "VLHR": "VLHR",
        },
    },
}

MEANS_TYPES = {"PS", "VPSP", "VLOG", "VLHR"}
GRAVITY_LABELS = {
    0: "moyen",
    1: "faible",
    2: "moyenne",
    3: "élevée",
    4: "prioritaire",
}
CALLSIGN_RE = re.compile(r"^[A-Z0-9-]{1,12}$")
SIGDEL_RE = re.compile(r"^SIGDEL\s+(\d+)$")
SIG_RE = re.compile(
    r"^SIG\s+(\d+)\s+(\d)\s+([A-Z]+)\s+([A-Z]+)"
    r"(?:\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?))?"
    r"\s+(\S+)\s*$"
)


def catalog() -> dict[str, Any]:
    families = []
    for code, family in FAMILIES.items():
        types = []
        for type_code, label in family["types"].items():
            types.append(
                {
                    "code": type_code,
                    "label": label,
                    "means": type_code in MEANS_TYPES,
                }
            )
        families.append({"code": code, "label": family["label"], "types": types})
    return {
        "families": families,
        "gravities": [{"code": code, "label": label} for code, label in GRAVITY_LABELS.items() if code],
    }


def is_means(type_code: str) -> bool:
    return type_code in MEANS_TYPES


def type_label(family: str, type_code: str) -> str:
    family_info = FAMILIES.get(family) or {}
    return (family_info.get("types") or {}).get(type_code) or type_code


def family_label(family: str) -> str:
    return (FAMILIES.get(family) or {}).get("label") or family


def gravity_label(gravity: int) -> str:
    return GRAVITY_LABELS.get(int(gravity), str(gravity))


def normalize_callsign(value: str | None, fallback: str = "PC") -> str:
    callsign = re.sub(r"[^A-Za-z0-9-]", "", (value or "").strip()).upper()
    if not callsign:
        callsign = fallback
    if not CALLSIGN_RE.match(callsign):
        raise ValueError("L'indicatif du signalement doit tenir en 12 caractères, lettres, chiffres ou tiret")
    return callsign


def validate(
    family: str,
    type_code: str,
    gravity: int,
    callsign: str | None,
    latitude: float | None,
    longitude: float | None,
    fallback_callsign: str = "PC",
) -> dict[str, Any]:
    family = (family or "").strip().upper()
    type_code = (type_code or "").strip().upper()
    if family not in FAMILIES:
        raise ValueError("Famille de signalement inconnue")
    if type_code not in FAMILIES[family]["types"]:
        raise ValueError("Type de signalement inconnu pour cette famille")
    try:
        gravity = int(gravity)
    except (TypeError, ValueError) as exc:
        raise ValueError("Gravité de signalement inconnue") from exc
    if is_means(type_code):
        if gravity not in {0, 1, 2, 3, 4}:
            raise ValueError("Gravité de signalement inconnue")
    elif gravity not in {1, 2, 3, 4}:
        raise ValueError("La gravité va de 1, faible, à 4, prioritaire")
    if latitude is None or longitude is None:
        raise ValueError("Le signalement demande une position géographique")
    lat = float(latitude)
    lon = float(longitude)
    if lat < -90 or lat > 90 or lon < -180 or lon > 180:
        raise ValueError("Position de signalement hors limites")
    return {
        "family": family,
        "type": type_code,
        "gravity": gravity,
        "callsign": normalize_callsign(callsign, fallback_callsign),
        "latitude": lat,
        "longitude": lon,
    }


def waypoint_id(signalement_id: int) -> int:
    return 0x4D530000 | (int(signalement_id) & 0xFFFF)


def waypoint_name(row: dict[str, Any]) -> str:
    name = f"{row['type']} G{int(row['gravity'])} {row['callsign']}"
    return name[:30]


def encode(row: dict[str, Any]) -> str:
    return (
        f"SIG {int(row['id'])} {int(row['gravity'])} {row['family']} {row['type']} "
        f"{float(row['latitude']):.5f} {float(row['longitude']):.5f} {row['callsign']}"
    )


def parse_clear(text: str) -> int | None:
    match = SIGDEL_RE.match((text or "").strip())
    if not match:
        return None
    return int(match.group(1))


def clear_text(signalement_id: int) -> str:
    return f"SIGDEL {int(signalement_id)}"


def local_id_from_waypoint(waypoint_id: int) -> int | None:
    value = int(waypoint_id) & 0xFFFFFFFF
    if (value & 0xFFFF0000) != 0x4D530000:
        return None
    local_id = value & 0xFFFF
    return local_id or None


def parse(text: str) -> dict[str, Any] | None:
    match = SIG_RE.match((text or "").strip())
    if not match:
        return None
    family = match.group(3)
    type_code = match.group(4)
    if family not in FAMILIES or type_code not in FAMILIES[family]["types"]:
        return None
    gravity = int(match.group(2))
    if is_means(type_code):
        if gravity not in {0, 1, 2, 3, 4}:
            return None
    elif gravity not in {1, 2, 3, 4}:
        return None
    latitude = float(match.group(5)) if match.group(5) is not None else None
    longitude = float(match.group(6)) if match.group(6) is not None else None
    if latitude is not None and (latitude < -90 or latitude > 90):
        return None
    if longitude is not None and (longitude < -180 or longitude > 180):
        return None
    try:
        callsign = normalize_callsign(match.group(7), match.group(7)[:12] or "RADIO")
    except ValueError:
        return None
    return {
        "radio_id": int(match.group(1)),
        "gravity": gravity,
        "family": family,
        "type": type_code,
        "latitude": latitude,
        "longitude": longitude,
        "callsign": callsign,
    }


def decorate(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    item["family_label"] = family_label(item["family"])
    item["type_label"] = type_label(item["family"], item["type"])
    item["gravity_label"] = gravity_label(item["gravity"])
    item["means"] = is_means(item["type"])
    item["active"] = bool(int(item.get("active", 1) or 0))
    item["disable_reason"] = item.get("disable_reason") or ""
    item["clear_state"] = item.get("clear_state") or ""
    return item
