"""Fiche de la structure gestionnaire du poste local."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from meshop.store import Store, utc_now

TYPES_STRUCTURE = ("AASC", "COLLECTIVITE", "TIERS_LIEU", "ASSOCIATION", "AUTRE")
CHAMPS = (
    "nom_officiel",
    "nom_court",
    "type_structure",
    "adresse",
    "telephone",
    "courriel",
    "site_web",
    "siren",
    "rna",
    "agrement",
    "fonction_signataire",
    "mention_diffusion",
)
LOGO_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}
LOGO_MAX = 1_000_000
ORGANISATION_ID = 1
OPERATEUR_POSTE = 1


class Structure:
    def __init__(self, store: Store) -> None:
        self.store = store
        self.logo_dir = store.data_dir / "structure"
        self.logo_dir.mkdir(parents=True, exist_ok=True)

    def get(self, log_consultation: bool = False) -> dict[str, Any]:
        with self.store._lock, self.store._connect() as conn:
            row = self._row(conn)
            if log_consultation:
                self._audit(conn, "CONSULTATION", "", "fiche structure")
            return self._public(row)

    def historique(self) -> list[dict[str, Any]]:
        with self.store._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, date_modification, champ, ancienne_valeur, nouvelle_valeur, motif
                FROM organisation_modifications
                WHERE organisation_id = ?
                ORDER BY id DESC
                """,
                (ORGANISATION_ID,),
            ).fetchall()
        return [dict(row) for row in rows]

    def update(self, payload: dict[str, Any]) -> dict[str, Any]:
        motif = str(payload.get("motif") or "").strip()
        if not motif:
            raise ValueError("Le motif de modification est requis")
        cleaned = self._validate(payload)
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            current = self._row(conn)
            changed = False
            for champ in CHAMPS:
                ancienne = str(current.get(champ) or "")
                nouvelle = cleaned[champ]
                if ancienne == nouvelle:
                    continue
                changed = True
                conn.execute(
                    """
                    INSERT INTO organisation_modifications (
                        organisation_id, date_modification, champ,
                        ancienne_valeur, nouvelle_valeur, motif
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (ORGANISATION_ID, now, champ, ancienne, nouvelle, motif),
                )
            if not changed:
                return self._public(current)
            conn.execute(
                """
                UPDATE organisations
                SET nom = ?, nom_officiel = ?, nom_court = ?, type_structure = ?,
                    adresse = ?, telephone = ?, courriel = ?, site_web = ?,
                    siren = ?, rna = ?, agrement = ?, fonction_signataire = ?,
                    mention_diffusion = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    cleaned["nom_court"] or cleaned["nom_officiel"],
                    cleaned["nom_officiel"],
                    cleaned["nom_court"],
                    cleaned["type_structure"],
                    cleaned["adresse"],
                    cleaned["telephone"],
                    cleaned["courriel"],
                    cleaned["site_web"],
                    cleaned["siren"],
                    cleaned["rna"],
                    cleaned["agrement"],
                    cleaned["fonction_signataire"],
                    cleaned["mention_diffusion"],
                    now,
                    ORGANISATION_ID,
                ),
            )
            self._audit(conn, "UPDATE", current.get("nom_officiel") or current.get("nom") or "", cleaned["nom_officiel"], motif)
            return self._public(self._row(conn))

    def save_logo(self, content: bytes, content_type: str, motif: str) -> dict[str, Any]:
        motif = str(motif or "").strip()
        if not motif:
            raise ValueError("Le motif de modification est requis")
        kind = (content_type or "").split(";")[0].strip().lower()
        suffix = LOGO_TYPES.get(kind)
        if suffix is None:
            raise ValueError("Le logo doit être un fichier PNG, JPEG ou WebP")
        if not content:
            raise ValueError("Le fichier du logo est vide")
        if len(content) > LOGO_MAX:
            raise ValueError("Le logo dépasse 1 Mo")
        filename = f"logo{suffix}"
        path = self.logo_dir / filename
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            current = self._row(conn)
            ancienne = str(current.get("logo_fichier") or "")
            for previous in self.logo_dir.glob("logo.*"):
                previous.unlink(missing_ok=True)
            path.write_bytes(content)
            conn.execute(
                "UPDATE organisations SET logo_fichier = ?, updated_at = ? WHERE id = ?",
                (filename, now, ORGANISATION_ID),
            )
            conn.execute(
                """
                INSERT INTO organisation_modifications (
                    organisation_id, date_modification, champ,
                    ancienne_valeur, nouvelle_valeur, motif
                ) VALUES (?, ?, 'logo_fichier', ?, ?, ?)
                """,
                (ORGANISATION_ID, now, ancienne, filename, motif),
            )
            self._audit(conn, "UPDATE", ancienne, filename, motif)
            return self._public(self._row(conn))

    def logo_path(self) -> Path | None:
        with self.store._connect() as conn:
            row = self._row(conn)
        name = str(row.get("logo_fichier") or "").strip()
        if not name or "/" in name or "\\" in name:
            return None
        path = self.logo_dir / name
        return path if path.is_file() else None

    def snapshot(self, conn: Any | None = None) -> dict[str, Any]:
        if conn is None:
            with self.store._connect() as owned:
                return self._snapshot_row(self._row(owned))
        return self._snapshot_row(self._row(conn))

    def remember_header(self, conn: Any, document_type: str, operation_id: int | None) -> dict[str, Any]:
        header = self.snapshot(conn)
        conn.execute(
            """
            INSERT INTO documents_entetes (document_type, operation_id, created_at, entete_json)
            VALUES (?, ?, ?, ?)
            """,
            (document_type, operation_id, utc_now(), json.dumps(header, ensure_ascii=False)),
        )
        return header

    def _row(self, conn: Any) -> dict[str, Any]:
        row = conn.execute("SELECT * FROM organisations WHERE id = ?", (ORGANISATION_ID,)).fetchone()
        if row is None:
            raise ValueError("Structure introuvable")
        return dict(row)

    def _public(self, row: dict[str, Any]) -> dict[str, Any]:
        data = {champ: row.get(champ) or "" for champ in CHAMPS}
        data["id"] = row["id"]
        data["nom"] = row.get("nom") or data["nom_court"] or data["nom_officiel"]
        data["logo"] = bool(row.get("logo_fichier"))
        data["logo_url"] = "/api/structure/logo" if data["logo"] else ""
        data["updated_at"] = row.get("updated_at") or ""
        data["created_at"] = row.get("created_at") or ""
        return data

    def _snapshot_row(self, row: dict[str, Any]) -> dict[str, Any]:
        data = self._public(row)
        data.pop("logo_url", None)
        data["logo_fichier"] = row.get("logo_fichier") or ""
        return data

    def _validate(self, payload: dict[str, Any]) -> dict[str, str]:
        cleaned = {champ: str(payload.get(champ) or "").strip() for champ in CHAMPS}
        if not cleaned["nom_officiel"]:
            raise ValueError("Le nom officiel est requis")
        if not cleaned["nom_court"]:
            cleaned["nom_court"] = cleaned["nom_officiel"]
        if cleaned["type_structure"] not in TYPES_STRUCTURE:
            raise ValueError("Type de structure inconnu")
        if cleaned["siren"] and not re.fullmatch(r"\d{9}", cleaned["siren"]):
            raise ValueError("Le SIREN doit contenir 9 chiffres")
        if cleaned["rna"] and not re.fullmatch(r"W\d{9}", cleaned["rna"].upper()):
            raise ValueError("Le RNA doit être de la forme W suivi de 9 chiffres")
        cleaned["rna"] = cleaned["rna"].upper()
        if cleaned["courriel"] and "@" not in cleaned["courriel"]:
            raise ValueError("Le courriel de la structure est incomplet")
        if len(cleaned["nom_officiel"]) > 160 or len(cleaned["nom_court"]) > 80:
            raise ValueError("Le nom de la structure est trop long")
        if not cleaned["mention_diffusion"]:
            cleaned["mention_diffusion"] = "Diffusion interne"
        return cleaned

    def _audit(
        self,
        conn: Any,
        action: str,
        ancienne: str,
        nouvelle: str,
        motif: str = "",
    ) -> None:
        conn.execute(
            """
            INSERT INTO audit_evenements (
                date_action, utilisateur_id, operation_id, entite, entite_id,
                action, ancienne_valeur, nouvelle_valeur, motif
            ) VALUES (?, ?, NULL, 'organisations', ?, ?, ?, ?, ?)
            """,
            (utc_now(), OPERATEUR_POSTE, ORGANISATION_ID, action, ancienne, nouvelle, motif),
        )
