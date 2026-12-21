"""Extraction d'une zone PMTiles depuis le fond public Protomaps."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from meshop.maps import local_maps_dir

BUILD_ROOT = "https://build.protomaps.com"
MAX_SPAN_DEG = 12.0
MIN_SPAN_DEG = 0.02
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,40}$")


class Extractor:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self._lock = threading.Lock()
        self.job: dict[str, Any] | None = None

    def status(self) -> dict[str, Any]:
        with self._lock:
            if self.job is None:
                return {"state": "idle"}
            return dict(self.job)

    def start(self, name: str, west: float, south: float, east: float, north: float, maxzoom: int) -> dict[str, Any]:
        if not NAME_RE.match(name):
            raise ValueError("Le nom accepte lettres, chiffres, tiret et souligné.")
        if not (-180 <= west < east <= 180 and -85 <= south < north <= 85):
            raise ValueError("Emprise géographique invalide.")
        if (east - west) > MAX_SPAN_DEG or (north - south) > MAX_SPAN_DEG:
            raise ValueError("La zone dépasse 12 degrés de côté.")
        if (east - west) < MIN_SPAN_DEG or (north - south) < MIN_SPAN_DEG:
            raise ValueError("La zone est trop petite.")
        if maxzoom < 6 or maxzoom > 15:
            raise ValueError("Le zoom maximal doit être compris entre 6 et 15.")
        binary = find_pmtiles()
        if binary is None:
            raise ValueError("L'outil pmtiles est introuvable dans ce poste.")

        with self._lock:
            if self.job and self.job.get("state") == "running":
                raise ValueError("Une extraction est déjà en cours.")
            job = {
                "id": uuid.uuid4().hex[:10],
                "state": "running",
                "name": name,
                "log": "Recherche du fond Protomaps…",
                "started_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            }
            self.job = job

        thread = threading.Thread(
            target=self._run,
            args=(binary, name, west, south, east, north, maxzoom),
            daemon=True,
        )
        thread.start()
        return self.status()

    def _run(self, binary: str, name: str, west: float, south: float, east: float, north: float, maxzoom: int) -> None:
        target = local_maps_dir(self.data_dir) / f"{name}.pmtiles"
        partial = target.with_suffix(".partial.pmtiles")
        try:
            build = latest_build()
            self._log(f"Extraction depuis {build}")
            command = [
                binary,
                "extract",
                build,
                str(partial),
                f"--bbox={west},{south},{east},{north}",
                "--minzoom=0",
                f"--maxzoom={maxzoom}",
                "--download-threads=8",
            ]
            process = subprocess.run(command, capture_output=True, text=True, check=False)
            if process.returncode != 0:
                detail = (process.stderr or process.stdout or "échec de pmtiles extract").strip()
                raise RuntimeError(detail[-500:])
            verify = subprocess.run([binary, "verify", str(partial)], capture_output=True, text=True, check=False)
            if verify.returncode != 0:
                raise RuntimeError("L'archive extraite n'a pas passé la vérification.")
            partial.replace(target)
            meta = target.with_suffix(".json")
            meta.write_text(
                json.dumps(
                    {
                        "name": name,
                        "west": west,
                        "south": south,
                        "east": east,
                        "north": north,
                        "maxzoom": maxzoom,
                    }
                ),
                encoding="utf-8",
            )
            self._finish("done", f"Zone {name} prête.")
        except Exception as exc:  # noqa: BLE001 - le statut du travail doit rester lisible
            if partial.exists():
                partial.unlink()
            self._finish("error", str(exc))

    def _log(self, message: str) -> None:
        with self._lock:
            if self.job is not None:
                self.job["log"] = message

    def _finish(self, state: str, message: str) -> None:
        with self._lock:
            if self.job is not None:
                self.job["state"] = state
                self.job["log"] = message


def find_pmtiles() -> str | None:
    configured = os.environ.get("MESHOP_PMTILES_BIN")
    if configured and Path(configured).exists():
        return configured
    found = shutil.which("pmtiles")
    if found:
        return found
    windows = Path(__file__).resolve().parents[2] / "tools" / "pmtiles.exe"
    if windows.exists():
        return str(windows)
    return None


def latest_build() -> str:
    today = datetime.now(timezone.utc).date()
    for delta in range(0, 21):
        day = today.fromordinal(today.toordinal() - delta)
        url = f"{BUILD_ROOT}/{day.strftime('%Y%m%d')}.pmtiles"
        request = Request(url, method="HEAD", headers={"User-Agent": "MeshOP/0.1"})
        try:
            with urlopen(request, timeout=8) as response:
                if response.status == 200:
                    return url
        except Exception:
            continue
    raise RuntimeError("Aucun fond Protomaps récent n'est joignable. Vérifiez Internet.")
