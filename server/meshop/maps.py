"""Service des archives PMTiles et inventaire des fonds locaux."""

from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import Response, StreamingResponse


def bundled_maps_dir() -> Path:
    return Path(os.environ.get("MESHOP_BUNDLED_MAPS", Path(__file__).resolve().parents[2] / "maps"))


def local_maps_dir(data_dir: Path) -> Path:
    path = data_dir / "maps"
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_maps(data_dir: Path) -> list[dict]:
    items: list[dict] = []
    bundled = bundled_maps_dir() / "france-light.pmtiles"
    if bundled.exists():
        items.append(
            {
                "id": "france-light",
                "name": "France légère",
                "url": "/maps/bundled/france-light.pmtiles",
                "bytes": bundled.stat().st_size,
                "kind": "bundled",
                "maxzoom": 8,
            }
        )
    for path in sorted(local_maps_dir(data_dir).glob("*.pmtiles")):
        item = {
            "id": path.stem,
            "name": path.stem,
            "url": f"/maps/local/{path.name}",
            "bytes": path.stat().st_size,
            "kind": "local",
        }
        meta = path.with_suffix(".json")
        if meta.exists():
            try:
                item["bounds"] = json.loads(meta.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                pass
        items.append(item)
    return items


def resolve_map(kind: str, name: str, data_dir: Path) -> Path:
    if "/" in name or "\\" in name or name in {".", ".."}:
        raise HTTPException(status_code=400, detail="Nom de carte invalide")
    if kind == "bundled":
        path = bundled_maps_dir() / name
    elif kind == "local":
        path = local_maps_dir(data_dir) / name
    else:
        raise HTTPException(status_code=404, detail="Carte introuvable")
    if not path.is_file() or path.suffix != ".pmtiles":
        raise HTTPException(status_code=404, detail="Carte introuvable")
    return path


def range_response(path: Path, request: Request) -> Response:
    size = path.stat().st_size
    range_header = request.headers.get("range")
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Type": "application/vnd.pmtiles",
        "Cache-Control": "no-cache",
    }
    if not range_header:
        headers["Content-Length"] = str(size)
        return StreamingResponse(path.open("rb"), headers=headers, media_type="application/vnd.pmtiles")

    if not range_header.startswith("bytes=") or "," in range_header:
        raise HTTPException(status_code=416, detail="Plage non supportée")
    start_text, _, end_text = range_header[6:].partition("-")
    try:
        if start_text == "":
            suffix = int(end_text)
            start = max(size - suffix, 0)
            end = size - 1
        else:
            start = int(start_text)
            end = int(end_text) if end_text else size - 1
    except ValueError as exc:
        raise HTTPException(status_code=416, detail="Plage invalide") from exc
    if start < 0 or end < start or start >= size:
        raise HTTPException(status_code=416, detail="Plage hors fichier", headers={"Content-Range": f"bytes */{size}"})
    end = min(end, size - 1)
    length = end - start + 1

    def iterator():
        with path.open("rb") as handle:
            handle.seek(start)
            remaining = length
            while remaining > 0:
                chunk = handle.read(min(64 * 1024, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    headers["Content-Length"] = str(length)
    return StreamingResponse(iterator(), status_code=206, headers=headers, media_type="application/vnd.pmtiles")
