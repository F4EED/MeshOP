"""MeshOP, poste de commandement local."""

from pathlib import Path


def read_version() -> str:
    for candidate in (Path("/app/VERSION"), Path(__file__).resolve().parents[2] / "VERSION"):
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8").strip() or "0.0.0"
    return "0.0.0"


__version__ = read_version()
