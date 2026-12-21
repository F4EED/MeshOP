"""Prépare les secrets et le broker MQTT du conteneur."""

from __future__ import annotations

import json
import os
import secrets
import string
import subprocess
from pathlib import Path

ALPHABET = string.ascii_letters + string.digits


def data_dir() -> Path:
    return Path(os.environ.get("MESHOP_DATA", "/data"))


def _password() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(20))


def load_secrets() -> dict[str, str]:
    path = data_dir() / "secrets.json"
    current: dict[str, str] = {}
    if path.exists():
        current = json.loads(path.read_text(encoding="utf-8"))
    secrets_map = {
        "web_user": os.environ.get("MESHOP_WEB_USER") or current.get("web_user") or "meshop",
        "web_password": os.environ.get("MESHOP_WEB_PASSWORD") or current.get("web_password") or _password(),
        "mqtt_user": os.environ.get("MESHOP_MQTT_USER") or current.get("mqtt_user") or "meshop",
        "mqtt_password": os.environ.get("MESHOP_MQTT_PASSWORD") or current.get("mqtt_password") or _password(),
    }
    path.write_text(json.dumps(secrets_map, indent=2), encoding="utf-8")
    return secrets_map


def prepare() -> dict[str, str]:
    root = data_dir()
    root.mkdir(parents=True, exist_ok=True)
    creds = load_secrets()
    passwd = root / "mosquitto.passwd"
    subprocess.run(
        ["mosquitto_passwd", "-b", "-c", str(passwd), creds["mqtt_user"], creds["mqtt_password"]],
        check=True,
    )
    persist = root / "mosquitto"
    persist.mkdir(exist_ok=True)
    config = root / "mosquitto.conf"
    config.write_text(
        "\n".join(
            [
                "listener 1883",
                "allow_anonymous false",
                f"password_file {passwd}",
                "persistence true",
                f"persistence_location {persist}/",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return creds


if __name__ == "__main__":
    prepare()
