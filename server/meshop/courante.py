"""Main courante opérationnelle : opérations, journal numéroté, demandes et missions."""

from __future__ import annotations

import csv
import io
import sqlite3
from typing import Any

from meshop.pdf_export import build_courante_pdf
from meshop.store import Store, utc_now
from meshop.structure import Structure

PRIORITES = ("NORMALE", "URGENTE", "CRITIQUE")
STATUTS_TRAITEMENT = ("OUVERTE", "EN_COURS", "TRAITEE", "ANNULEE")
CONFIDENTIALITES = ("NORMALE", "RESTREINTE")
TYPES_OPERATION = ("DPS", "ACTIVATION", "EXERCICE", "AUTRE")
STATUTS_OPERATION = ("PREPARATION", "ACTIVE", "SUSPENDUE", "TERMINEE", "CLOTUREE", "ANNULEE")
TYPES_LIEN = ("REPONSE_A", "SUITE_DE", "CORRECTION_DE", "DECISION_ISSUE_DE", "DOUBLON_DE")
STATUTS_DEMANDE = ("ENREGISTREE", "QUALIFIEE", "AFFECTEE", "REFUSEE", "TRANSFORMEE", "CLOTUREE")
STATUTS_MISSION = ("EN_ATTENTE", "VALIDEE", "AFFECTEE", "EN_COURS", "SUSPENDUE", "TERMINEE", "ANNULEE")
TRANSITIONS_MISSION = {
    "EN_ATTENTE": {"VALIDEE", "ANNULEE"},
    "VALIDEE": {"AFFECTEE", "SUSPENDUE", "ANNULEE"},
    "AFFECTEE": {"EN_COURS", "SUSPENDUE", "ANNULEE"},
    "EN_COURS": {"SUSPENDUE", "TERMINEE", "ANNULEE"},
    "SUSPENDUE": {"EN_COURS", "ANNULEE"},
    "TERMINEE": set(),
    "ANNULEE": set(),
}
TRANSITIONS_OPERATION = {
    "PREPARATION": {"ACTIVE", "ANNULEE"},
    "ACTIVE": {"SUSPENDUE", "TERMINEE"},
    "SUSPENDUE": {"ACTIVE", "TERMINEE", "ANNULEE"},
    "TERMINEE": {"CLOTUREE"},
    "CLOTUREE": set(),
    "ANNULEE": set(),
}
KIND_CATEGORIE = {
    "note": "INFO",
    "system": "SIT",
    "team": "RH",
    "message": "COM",
    "signalement": "ALR",
}
OPERATEUR_POSTE = 1


class Courante:
    def __init__(self, store: Store) -> None:
        self.store = store
        self.structure = Structure(store)

    def current_operation(self) -> dict[str, Any]:
        with self.store._connect() as conn:
            row = conn.execute("SELECT * FROM operations WHERE courante = 1").fetchone()
            if row is None:
                raise ValueError("Aucune opération courante")
            return dict(row)

    def list_operations(self) -> list[dict[str, Any]]:
        with self.store._connect() as conn:
            rows = conn.execute(
                """
                SELECT o.*,
                       (SELECT COUNT(*) FROM main_courante_entrees e WHERE e.operation_id = o.id) AS nb_entrees
                FROM operations o
                ORDER BY o.id DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_operation(self, operation_id: int) -> dict[str, Any]:
        with self.store._connect() as conn:
            return self._operation(conn, operation_id)

    def create_operation(self, payload: dict[str, Any]) -> dict[str, Any]:
        nom = str(payload.get("nom") or "").strip()
        type_operation = str(payload.get("type_operation") or "").strip()
        if not nom:
            raise ValueError("Le nom de l'opération est requis")
        if type_operation not in TYPES_OPERATION:
            raise ValueError("Type d'opération inconnu")
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            cursor = conn.execute(
                """
                INSERT INTO operations (
                    reference, organisation_id, type_operation, nom, description,
                    date_debut_prevue, date_fin_prevue, statut, responsable_id,
                    niveau_activation, courante, created_at, updated_at
                ) VALUES (?, 1, ?, ?, ?, ?, ?, 'PREPARATION', 1, ?, 0, ?, ?)
                """,
                (
                    f"TMP-{now}-{operation_id_seed()}",
                    type_operation,
                    nom,
                    str(payload.get("description") or "").strip(),
                    _optional_text(payload.get("date_debut_prevue")),
                    _optional_text(payload.get("date_fin_prevue")),
                    str(payload.get("niveau_activation") or "").strip(),
                    now,
                    now,
                ),
            )
            operation_id = int(cursor.lastrowid)
            reference = f"OP-{operation_id:04d}"
            conn.execute("UPDATE operations SET reference = ? WHERE id = ?", (reference, operation_id))
            conn.execute(
                "INSERT INTO main_courante_compteurs (operation_id, dernier_numero) VALUES (?, 0)",
                (operation_id,),
            )
            self._audit(conn, operation_id, "operations", operation_id, "CREATE", "", reference)
            self._append(
                conn,
                operation_id,
                categorie="SIT",
                priorite="NORMALE",
                titre="Main courante ouverte",
                description=f"Ouverture de la main courante de {reference} — {nom}.",
                origine_type="operation",
                origine_reference=reference,
                idempotence_key=f"operation:{operation_id}:ouverte",
            )
            if payload.get("activer"):
                self._set_current(conn, operation_id)
            operation = self._operation(conn, operation_id)
        if operation["courante"]:
            self._sync_config_name(operation["nom"])
        return operation

    def change_operation_status(self, operation_id: int, statut: str) -> dict[str, Any]:
        statut = str(statut or "").strip()
        if statut not in STATUTS_OPERATION:
            raise ValueError("Statut d'opération inconnu")
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            operation = self._operation(conn, operation_id)
            if statut not in TRANSITIONS_OPERATION[operation["statut"]]:
                raise ValueError("Transition d'opération refusée")
            fields = {"statut": statut, "updated_at": now}
            if statut == "ACTIVE" and not operation["date_debut_reelle"]:
                fields["date_debut_reelle"] = now
            if statut in {"TERMINEE", "ANNULEE", "CLOTUREE"} and not operation["date_fin_reelle"]:
                fields["date_fin_reelle"] = now
            conn.execute(
                """
                UPDATE operations
                SET statut = ?, updated_at = ?, date_debut_reelle = COALESCE(?, date_debut_reelle),
                    date_fin_reelle = COALESCE(?, date_fin_reelle)
                WHERE id = ?
                """,
                (statut, now, fields.get("date_debut_reelle"), fields.get("date_fin_reelle"), operation_id),
            )
            action = "CLOTURE" if statut == "CLOTUREE" else "UPDATE"
            self._audit(conn, operation_id, "operations", operation_id, action, operation["statut"], statut)
            categorie = "SIT" if statut != "CLOTUREE" else "FIN"
            self._append(
                conn,
                operation_id,
                categorie=categorie,
                priorite="NORMALE",
                titre=f"Opération {statut.lower()}",
                description=f"L'opération {operation['reference']} passe au statut {statut}.",
                origine_type="operation",
                origine_reference=operation["reference"],
                idempotence_key=f"operation:{operation_id}:{statut}",
            )
            return self._operation(conn, operation_id)

    def activate_current(self, operation_id: int) -> dict[str, Any]:
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            operation = self._operation(conn, operation_id)
            if operation["statut"] in {"CLOTUREE", "ANNULEE"}:
                raise ValueError("Une opération close ne peut pas être ouverte au poste")
            self._set_current(conn, operation_id)
            operation = self._operation(conn, operation_id)
        self._sync_config_name(operation["nom"])
        return operation

    def update_operation(self, operation_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            operation = self._operation(conn, operation_id)
            if operation["statut"] in {"CLOTUREE", "ANNULEE"}:
                raise ValueError("Une opération close ne peut plus être modifiée")
            nom = str(payload.get("nom") or operation["nom"]).strip()
            if not nom:
                raise ValueError("Le nom de l'opération est requis")
            description = str(payload.get("description") if payload.get("description") is not None else operation["description"]).strip()
            type_operation = str(payload.get("type_operation") or operation["type_operation"]).strip()
            if type_operation not in TYPES_OPERATION:
                raise ValueError("Type d'opération inconnu")
            conn.execute(
                """
                UPDATE operations
                SET nom = ?, description = ?, type_operation = ?, updated_at = ?
                WHERE id = ?
                """,
                (nom, description, type_operation, utc_now(), operation_id),
            )
            self._audit(conn, operation_id, "operations", operation_id, "UPDATE", operation["nom"], nom)
            updated = self._operation(conn, operation_id)
        if updated["courante"]:
            self._sync_config_name(updated["nom"])
        return updated

    def _sync_config_name(self, nom: str) -> None:
        config = self.store.read_config()
        config["operation_name"] = nom
        self.store.write_config(config)

    def sync_current_name(self, nom: str) -> None:
        nom = (nom or "").strip() or "Dispositif"
        with self.store._lock, self.store._connect() as conn:
            conn.execute(
                "UPDATE operations SET nom = ?, updated_at = ? WHERE courante = 1",
                (nom, utc_now()),
            )

    def list_categories(self) -> list[dict[str, Any]]:
        with self.store._connect() as conn:
            rows = conn.execute(
                "SELECT id, code, libelle, actif FROM main_courante_categories ORDER BY id"
            ).fetchall()
        return [dict(row) for row in rows]

    def list_entries(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        filters = filters or {}
        operation_id = int(filters.get("operation_id") or self.current_operation()["id"])
        clauses = ["e.operation_id = ?"]
        params: list[Any] = [operation_id]
        if filters.get("categorie"):
            clauses.append("c.code = ?")
            params.append(str(filters["categorie"]))
        if filters.get("priorite"):
            clauses.append("e.priorite = ?")
            params.append(str(filters["priorite"]))
        if filters.get("statut"):
            clauses.append("e.statut_traitement = ?")
            params.append(str(filters["statut"]))
        if filters.get("site_id"):
            clauses.append("e.site_id = ?")
            params.append(int(filters["site_id"]))
        if filters.get("mission_id"):
            clauses.append("e.mission_id = ?")
            params.append(int(filters["mission_id"]))
        if filters.get("auteur_id"):
            clauses.append("e.auteur_id = ?")
            params.append(int(filters["auteur_id"]))
        if filters.get("depuis"):
            clauses.append("e.date_fait >= ?")
            params.append(str(filters["depuis"]))
        if filters.get("jusqua"):
            clauses.append("e.date_fait <= ?")
            params.append(str(filters["jusqua"]))
        query = str(filters.get("q") or "").strip()
        join_fts = ""
        if query:
            if self._fts_ready():
                join_fts = "JOIN main_courante_fts ON main_courante_fts.rowid = e.id"
                clauses.append("main_courante_fts MATCH ?")
                params.append(_fts_query(query))
            else:
                clauses.append("(e.titre LIKE ? OR e.description LIKE ?)")
                like = f"%{query}%"
                params.extend([like, like])
        sql = f"""
            SELECT e.*, c.code AS categorie, c.libelle AS categorie_libelle, o.libelle AS auteur
            FROM main_courante_entrees e
            JOIN main_courante_categories c ON c.id = e.categorie_id
            JOIN operateurs o ON o.id = e.auteur_id
            {join_fts}
            WHERE {' AND '.join(clauses)}
            ORDER BY e.numero ASC
        """
        with self.store._connect() as conn:
            self._operation(conn, operation_id)
            rows = [dict(row) for row in conn.execute(sql, params).fetchall()]
            corrections = conn.execute(
                """
                SELECT id, numero, correction_de_id
                FROM main_courante_entrees
                WHERE operation_id = ? AND correction_de_id IS NOT NULL
                """,
                (operation_id,),
            ).fetchall()
        by_id = {int(row["id"]): int(row["numero"]) for row in rows}
        corrige_par: dict[int, list[int]] = {}
        for item in corrections:
            parent_id = int(item["correction_de_id"])
            corrige_par.setdefault(parent_id, []).append(int(item["numero"]))
            by_id.setdefault(int(item["id"]), int(item["numero"]))
        for row in rows:
            parent_id = row.get("correction_de_id")
            row["correction_de_numero"] = by_id.get(int(parent_id)) if parent_id else None
            row["corrige_par"] = corrige_par.get(int(row["id"]), [])
        if filters.get("consultation"):
            self.log_consultation(operation_id)
        return rows

    def get_entry(self, entry_id: int) -> dict[str, Any]:
        with self.store._connect() as conn:
            row = conn.execute(
                """
                SELECT e.*, c.code AS categorie, c.libelle AS categorie_libelle, o.libelle AS auteur
                FROM main_courante_entrees e
                JOIN main_courante_categories c ON c.id = e.categorie_id
                JOIN operateurs o ON o.id = e.auteur_id
                WHERE e.id = ?
                """,
                (entry_id,),
            ).fetchone()
            if row is None:
                raise ValueError("Entrée introuvable")
            entry = dict(row)
            entry["liens"] = [
                dict(link)
                for link in conn.execute(
                    """
                    SELECT * FROM main_courante_liens
                    WHERE entree_source_id = ? OR entree_cible_id = ?
                    ORDER BY id
                    """,
                    (entry_id, entry_id),
                )
            ]
            return entry

    def create_entry(self, payload: dict[str, Any]) -> dict[str, Any]:
        operation_id = int(payload.get("operation_id") or self.current_operation()["id"])
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            entry_id = self._append(conn, operation_id, **_entry_fields(payload))
            self._audit(conn, operation_id, "main_courante_entrees", entry_id, "CREATE", "", str(entry_id))
        return self.get_entry(entry_id)

    def correct_entry(self, entry_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        motif = str(payload.get("motif") or "").strip()
        if not motif:
            raise ValueError("Le motif de correction est requis")
        original = self.get_entry(entry_id)
        fields = _entry_fields(payload, fallback=original)
        fields["correction_de_id"] = entry_id
        fields["motif_correction"] = motif
        fields["idempotence_key"] = None
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            correction_id = self._append(conn, int(original["operation_id"]), **fields)
            conn.execute(
                """
                INSERT INTO main_courante_liens (entree_source_id, entree_cible_id, type_lien, created_at)
                VALUES (?, ?, 'CORRECTION_DE', ?)
                """,
                (correction_id, entry_id, utc_now()),
            )
            self._audit(
                conn,
                int(original["operation_id"]),
                "main_courante_entrees",
                correction_id,
                "CREATE",
                str(entry_id),
                motif,
            )
        return self.get_entry(correction_id)

    def add_link(self, source_id: int, cible_id: int, type_lien: str) -> dict[str, Any]:
        if type_lien not in TYPES_LIEN:
            raise ValueError("Type de lien inconnu")
        if source_id == cible_id:
            raise ValueError("Une entrée ne peut pas être liée à elle-même")
        with self.store._lock, self.store._connect() as conn:
            source = self._entry_row(conn, source_id)
            cible = self._entry_row(conn, cible_id)
            if source["operation_id"] != cible["operation_id"]:
                raise ValueError("Les deux entrées doivent appartenir à la même opération")
            cursor = conn.execute(
                """
                INSERT INTO main_courante_liens (entree_source_id, entree_cible_id, type_lien, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (source_id, cible_id, type_lien, utc_now()),
            )
            return {"id": cursor.lastrowid, "entree_source_id": source_id, "entree_cible_id": cible_id, "type_lien": type_lien}

    def record_journal(self, journal_id: int, created_at: str, kind: str, message: str) -> None:
        if kind in {"message", "signalement"}:
            return
        operation = self.current_operation()
        categorie = KIND_CATEGORIE.get(kind, "INFO")
        titre = message.strip().splitlines()[0][:80] or "Fait"
        try:
            with self.store._lock, self.store._connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                exists = conn.execute(
                    "SELECT id FROM main_courante_entrees WHERE idempotence_key = ?",
                    (f"journal:{journal_id}",),
                ).fetchone()
                if exists:
                    return
                self._append(
                    conn,
                    int(operation["id"]),
                    categorie=categorie,
                    priorite="NORMALE",
                    titre=titre,
                    description=message.strip(),
                    date_fait=created_at,
                    origine_type="journal",
                    origine_reference=str(journal_id),
                    journal_id=journal_id,
                    idempotence_key=f"journal:{journal_id}",
                )
        except sqlite3.IntegrityError:
            return

    def record_message(self, message: dict[str, Any]) -> None:
        direction = "entrant" if message.get("direction") == "in" else "sortant"
        origine = message.get("from_id") or "poste"
        texte = str(message.get("text") or "").strip()
        if not texte:
            return
        self._record_auto(
            key=f"message:{message['id']}",
            categorie="COM",
            priorite="NORMALE",
            titre=f"Message {direction}",
            description=f"{origine} : {texte}",
            date_fait=message.get("created_at"),
            origine_type="message",
            origine_reference=str(message["id"]),
        )

    def record_signalement(self, row: dict[str, Any], action: str = "cree") -> None:
        direction = "entrant" if row.get("direction") == "in" else "sortant"
        gravity = int(row.get("gravity") or 0)
        priorite = "CRITIQUE" if gravity >= 3 else "URGENTE" if gravity >= 2 else "NORMALE"
        if action == "desactive":
            titre = f"Signalement {row['id']} désactivé"
            description = (
                f"Signalement {direction} {row.get('family')} {row.get('type')} · "
                f"{row.get('callsign')} · motif {row.get('disable_reason') or 'autre'}."
            )
            key = f"signalement:{row['id']}:desactive"
            date_fait = row.get("disabled_at") or row.get("created_at")
        else:
            titre = f"Signalement {direction} {row['id']}"
            description = (
                f"{row.get('family')} {row.get('type')} · gravité {gravity} · "
                f"{row.get('callsign')} · {row.get('latitude')}, {row.get('longitude')}"
            )
            key = f"signalement:{row['id']}:cree"
            date_fait = row.get("created_at")
        self._record_auto(
            key=key,
            categorie="ALR",
            priorite=priorite,
            titre=titre,
            description=description,
            date_fait=date_fait,
            origine_type="signalement",
            origine_reference=str(row["id"]),
        )

    def record_signalement_sans_position(self, journal_id: int, message: str) -> None:
        texte = message.strip()
        if not texte:
            return
        self._record_auto(
            key=f"signalement:sans-position:{journal_id}",
            categorie="ALR",
            priorite="URGENTE",
            titre="Signalement reçu sans position",
            description=texte,
            origine_type="signalement",
            origine_reference=str(journal_id),
        )

    def _record_auto(self, **fields: Any) -> None:
        try:
            operation = self.current_operation()
        except ValueError:
            return
        if operation["statut"] in {"CLOTUREE", "ANNULEE"}:
            return
        try:
            with self.store._lock, self.store._connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                self._append(
                    conn,
                    int(operation["id"]),
                    categorie=fields["categorie"],
                    priorite=fields["priorite"],
                    titre=fields["titre"],
                    description=fields["description"],
                    date_fait=fields.get("date_fait"),
                    origine_type=fields["origine_type"],
                    origine_reference=fields["origine_reference"],
                    idempotence_key=fields["key"],
                )
        except (ValueError, sqlite3.IntegrityError):
            return

    def backfill_messages(self) -> int:
        added = 0
        with self.store._connect() as conn:
            rows = conn.execute(
                "SELECT id, created_at, direction, from_id, to_id, text FROM messages ORDER BY id ASC"
            ).fetchall()
            existing_in = {
                (row["description"] or "").strip()
                for row in conn.execute(
                    """
                    SELECT e.description
                    FROM main_courante_entrees e
                    JOIN journal j ON j.id = e.journal_id
                    WHERE j.kind = 'message'
                    """
                )
            }
        for row in rows:
            message = dict(row)
            key = f"message:{message['id']}"
            if self._entry_by_key(key):
                continue
            if message["direction"] == "in":
                journal_text = f"Message reçu de {message.get('from_id')}: {message['text']}".strip()
                if journal_text in existing_in:
                    continue
            before = self._entry_by_key(key)
            self.record_message(message)
            if before is None and self._entry_by_key(key):
                added += 1
        return added

    def import_journal(self) -> int:
        imported = 0
        with self.store._connect() as conn:
            rows = conn.execute(
                "SELECT id, created_at, kind, message FROM journal ORDER BY id ASC"
            ).fetchall()
        for row in rows:
            before = self._entry_by_key(f"journal:{row['id']}")
            self.record_journal(int(row["id"]), row["created_at"], row["kind"], row["message"])
            if before is None and self._entry_by_key(f"journal:{row['id']}"):
                imported += 1
        return imported

    def export_csv(self, filters: dict[str, Any] | None = None) -> str:
        rows, operation, header = self._export_context(filters)
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";")
        writer.writerow(["structure", header.get("nom_officiel") or header.get("nom") or ""])
        writer.writerow(["mention", header.get("mention_diffusion") or "Diffusion interne"])
        writer.writerow(["operation", operation["reference"], operation["nom"], operation["type_operation"]])
        writer.writerow([
            "numero", "date_fait", "date_saisie", "categorie", "priorite", "origine",
            "titre", "description", "auteur", "statut", "mission_id",
            "correction_de", "motif_correction", "corrige_par",
        ])
        for row in rows:
            if row["confidentialite"] == "RESTREINTE":
                description = "Entrée restreinte"
            else:
                description = row["description"]
            writer.writerow([
                row["numero"], row["date_fait"], row["date_saisie"], row["categorie"], row["priorite"],
                row["origine_type"], row["titre"], description, row["auteur"], row["statut_traitement"],
                row["mission_id"] or "",
                row.get("correction_de_numero") or "",
                row.get("motif_correction") or "",
                ",".join(str(num) for num in row.get("corrige_par") or []),
            ])
        return buffer.getvalue()

    def export_pdf(self, filters: dict[str, Any] | None = None) -> bytes:
        rows, operation, header = self._export_context(filters, "main_courante_pdf")
        return build_courante_pdf(header, operation, rows, utc_now())

    def log_consultation(self, operation_id: int | None = None) -> None:
        operation_id = int(operation_id or self.current_operation()["id"])
        with self.store._lock, self.store._connect() as conn:
            self._audit(conn, operation_id, "main_courante_entrees", None, "CONSULTATION", "", "main courante")

    def _export_context(
        self,
        filters: dict[str, Any] | None,
        document_type: str = "main_courante_csv",
    ) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
        filters = dict(filters or {})
        filters.pop("consultation", None)
        rows = self.list_entries(filters)
        operation_id = int(filters.get("operation_id") or self.current_operation()["id"])
        operation = self.get_operation(operation_id)
        with self.store._lock, self.store._connect() as conn:
            header = self.structure.remember_header(conn, document_type, operation_id)
            self._audit(conn, operation_id, "main_courante_entrees", None, "EXPORT", "", f"{document_type}:{len(rows)}")
        return rows, operation, header

    def create_site(self, payload: dict[str, Any]) -> dict[str, Any]:
        operation_id = int(payload.get("operation_id") or self.current_operation()["id"])
        nom = str(payload.get("nom") or "").strip()
        type_site = str(payload.get("type_site") or "").strip()
        if not nom:
            raise ValueError("Le nom du site est requis")
        if type_site not in {
            "PC", "DPS", "POSTE_SECOURS", "CAI", "HEBERGEMENT", "DEPOT",
            "POINT_DISTRIBUTION", "POINT_REGROUPEMENT", "AUTRE",
        }:
            raise ValueError("Type de site inconnu")
        latitude, longitude = _coords(payload.get("latitude"), payload.get("longitude"))
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._require_open_operation(conn, operation_id)
            cursor = conn.execute(
                """
                INSERT INTO sites (
                    operation_id, nom, type_site, adresse, commune, code_insee,
                    latitude, longitude, capacite, statut, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'OUVERT', ?)
                """,
                (
                    operation_id, nom, type_site,
                    str(payload.get("adresse") or "").strip(),
                    str(payload.get("commune") or "").strip(),
                    str(payload.get("code_insee") or "").strip(),
                    latitude, longitude,
                    payload.get("capacite"),
                    now,
                ),
            )
            site_id = int(cursor.lastrowid)
            self._append(
                conn, operation_id, categorie="SIT", priorite="NORMALE",
                titre=f"Site ouvert : {nom}",
                description=f"Ouverture du site {nom} ({type_site}).",
                origine_type="site", origine_reference=str(site_id), site_id=site_id,
                idempotence_key=f"site:{site_id}:ouvert",
            )
            self._audit(conn, operation_id, "sites", site_id, "CREATE", "", nom)
        return self.get_site(site_id)

    def list_sites(self, operation_id: int | None = None) -> list[dict[str, Any]]:
        operation_id = operation_id or self.current_operation()["id"]
        with self.store._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM sites WHERE operation_id = ? ORDER BY id",
                (operation_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_site(self, site_id: int) -> dict[str, Any]:
        with self.store._connect() as conn:
            row = conn.execute("SELECT * FROM sites WHERE id = ?", (site_id,)).fetchone()
        if row is None:
            raise ValueError("Site introuvable")
        return dict(row)

    def create_demande(self, payload: dict[str, Any]) -> dict[str, Any]:
        operation_id = int(payload.get("operation_id") or self.current_operation()["id"])
        objet = str(payload.get("objet") or "").strip()
        demandeur = str(payload.get("demandeur") or "").strip()
        if not objet or not demandeur:
            raise ValueError("Le demandeur et l'objet sont requis")
        priorite = str(payload.get("priorite") or "NORMALE")
        if priorite not in PRIORITES:
            raise ValueError("Priorité inconnue")
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._require_open_operation(conn, operation_id)
            site_id = _optional_id(payload.get("site_id"))
            self._assert_site(conn, operation_id, site_id)
            cursor = conn.execute(
                """
                INSERT INTO demandes (
                    operation_id, reference, date_reception, demandeur, canal, objet,
                    priorite, statut, site_id, created_at, updated_at
                ) VALUES (?, '', ?, ?, ?, ?, ?, 'ENREGISTREE', ?, ?, ?)
                """,
                (
                    operation_id, str(payload.get("date_reception") or now), demandeur,
                    str(payload.get("canal") or "AUTRE").strip() or "AUTRE",
                    objet, priorite, site_id, now, now,
                ),
            )
            demande_id = int(cursor.lastrowid)
            reference = f"DEM-{demande_id:04d}"
            conn.execute("UPDATE demandes SET reference = ? WHERE id = ?", (reference, demande_id))
            self._append(
                conn, operation_id, categorie="DEM", priorite=priorite,
                titre=f"Demande {reference}",
                description=objet, origine_type="demande", origine_reference=reference,
                site_id=site_id, idempotence_key=f"demande:{demande_id}:creee",
            )
            self._audit(conn, operation_id, "demandes", demande_id, "CREATE", "", reference)
        return self.get_demande(demande_id)

    def list_demandes(self, operation_id: int | None = None) -> list[dict[str, Any]]:
        operation_id = operation_id or self.current_operation()["id"]
        with self.store._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM demandes WHERE operation_id = ? ORDER BY id DESC",
                (operation_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_demande(self, demande_id: int) -> dict[str, Any]:
        with self.store._connect() as conn:
            row = conn.execute("SELECT * FROM demandes WHERE id = ?", (demande_id,)).fetchone()
        if row is None:
            raise ValueError("Demande introuvable")
        return dict(row)

    def update_demande(self, demande_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        demande = self.get_demande(demande_id)
        statut = str(payload.get("statut") or demande["statut"])
        if statut not in STATUTS_DEMANDE:
            raise ValueError("Statut de demande inconnu")
        if statut == "REFUSEE" and not str(payload.get("justification") or demande["justification"]).strip():
            raise ValueError("Le refus d'une demande exige une justification")
        priorite = str(payload.get("priorite") or demande["priorite"])
        if priorite not in PRIORITES:
            raise ValueError("Priorité inconnue")
        with self.store._lock, self.store._connect() as conn:
            conn.execute(
                """
                UPDATE demandes
                SET statut = ?, priorite = ?, justification = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    statut, priorite,
                    str(payload.get("justification") or demande["justification"]).strip(),
                    utc_now(), demande_id,
                ),
            )
            self._audit(conn, demande["operation_id"], "demandes", demande_id, "UPDATE", demande["statut"], statut)
        return self.get_demande(demande_id)

    def demande_to_mission(self, demande_id: int) -> dict[str, Any]:
        demande = self.get_demande(demande_id)
        if demande["statut"] in {"REFUSEE", "CLOTUREE", "TRANSFORMEE"}:
            raise ValueError("Cette demande ne peut plus être transformée")
        mission = self.create_mission({
            "operation_id": demande["operation_id"],
            "demande_id": demande_id,
            "type_mission": "INTERVENTION",
            "description": demande["objet"],
            "priorite": demande["priorite"],
            "site_id": demande["site_id"],
        })
        self.update_demande(demande_id, {"statut": "TRANSFORMEE"})
        return mission

    def create_mission(self, payload: dict[str, Any]) -> dict[str, Any]:
        operation_id = int(payload.get("operation_id") or self.current_operation()["id"])
        description = str(payload.get("description") or "").strip()
        if not description:
            raise ValueError("La description de la mission est requise")
        priorite = str(payload.get("priorite") or "NORMALE")
        if priorite not in PRIORITES:
            raise ValueError("Priorité inconnue")
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._require_open_operation(conn, operation_id)
            demande_id = _optional_id(payload.get("demande_id"))
            if demande_id is not None:
                demande = conn.execute("SELECT operation_id FROM demandes WHERE id = ?", (demande_id,)).fetchone()
                if demande is None or int(demande["operation_id"]) != operation_id:
                    raise ValueError("La demande n'appartient pas à cette opération")
            site_id = _optional_id(payload.get("site_id"))
            self._assert_site(conn, operation_id, site_id)
            cursor = conn.execute(
                """
                INSERT INTO missions (
                    operation_id, demande_id, reference, type_mission, description, priorite,
                    statut, site_id, date_creation
                ) VALUES (?, ?, '', ?, ?, ?, 'EN_ATTENTE', ?, ?)
                """,
                (
                    operation_id, demande_id,
                    str(payload.get("type_mission") or "INTERVENTION").strip() or "INTERVENTION",
                    description, priorite, site_id, now,
                ),
            )
            mission_id = int(cursor.lastrowid)
            reference = f"MIS-{mission_id:04d}"
            conn.execute("UPDATE missions SET reference = ? WHERE id = ?", (reference, mission_id))
            self._audit(conn, operation_id, "missions", mission_id, "CREATE", "", reference)
        return self.get_mission(mission_id)

    def list_missions(self, operation_id: int | None = None) -> list[dict[str, Any]]:
        operation_id = operation_id or self.current_operation()["id"]
        with self.store._connect() as conn:
            rows = conn.execute(
                """
                SELECT m.*, t.name AS equipe
                FROM missions m
                LEFT JOIN teams t ON t.id = m.equipe_id
                WHERE m.operation_id = ?
                ORDER BY m.id DESC
                """,
                (operation_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_mission(self, mission_id: int) -> dict[str, Any]:
        with self.store._connect() as conn:
            row = conn.execute(
                """
                SELECT m.*, t.name AS equipe
                FROM missions m
                LEFT JOIN teams t ON t.id = m.equipe_id
                WHERE m.id = ?
                """,
                (mission_id,),
            ).fetchone()
        if row is None:
            raise ValueError("Mission introuvable")
        return dict(row)

    def assign_mission(self, mission_id: int, equipe_id: int) -> dict[str, Any]:
        mission = self.get_mission(mission_id)
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            team = conn.execute("SELECT id, name FROM teams WHERE id = ?", (equipe_id,)).fetchone()
            if team is None:
                raise ValueError("Équipe introuvable")
            if mission["statut"] not in {"VALIDEE", "AFFECTEE", "EN_ATTENTE"}:
                raise ValueError("Cette mission ne peut pas être affectée")
            if mission["statut"] == "EN_ATTENTE":
                raise ValueError("La mission doit être validée avant affectation")
            conn.execute(
                "UPDATE missions SET equipe_id = ?, statut = 'AFFECTEE' WHERE id = ?",
                (equipe_id, mission_id),
            )
            self._append(
                conn, mission["operation_id"], categorie="RH", priorite=mission["priorite"],
                titre=f"Mission {mission['reference']} affectée",
                description=f"Équipe {team['name']} affectée à {mission['reference']}.",
                origine_type="mission", origine_reference=mission["reference"],
                mission_id=mission_id, idempotence_key=f"mission:{mission_id}:affectee:{equipe_id}",
            )
            self._audit(conn, mission["operation_id"], "missions", mission_id, "UPDATE", mission["statut"], "AFFECTEE")
        return self.get_mission(mission_id)

    def change_mission_status(self, mission_id: int, statut: str) -> dict[str, Any]:
        mission = self.get_mission(mission_id)
        if statut not in STATUTS_MISSION:
            raise ValueError("Statut de mission inconnu")
        if statut not in TRANSITIONS_MISSION[mission["statut"]]:
            raise ValueError("Transition de mission refusée")
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            debut = now if statut == "EN_COURS" and not mission["date_debut"] else None
            fin = now if statut in {"TERMINEE", "ANNULEE"} else None
            conn.execute(
                """
                UPDATE missions
                SET statut = ?, date_debut = COALESCE(?, date_debut), date_fin = COALESCE(?, date_fin)
                WHERE id = ?
                """,
                (statut, debut, fin, mission_id),
            )
            categorie = "FIN" if statut in {"TERMINEE", "ANNULEE"} else "ACT"
            self._append(
                conn, mission["operation_id"], categorie=categorie, priorite=mission["priorite"],
                titre=f"Mission {mission['reference']} : {statut}",
                description=mission["description"],
                origine_type="mission", origine_reference=mission["reference"],
                mission_id=mission_id, idempotence_key=f"mission:{mission_id}:{statut}",
            )
            action = "CLOTURE" if statut in {"TERMINEE", "ANNULEE"} else "UPDATE"
            self._audit(conn, mission["operation_id"], "missions", mission_id, action, mission["statut"], statut)
        return self.get_mission(mission_id)

    def engage_team(self, mission_id: int, equipe_id: int) -> dict[str, Any]:
        mission = self.get_mission(mission_id)
        if mission["statut"] not in {"AFFECTEE", "EN_COURS"}:
            raise ValueError("La mission doit être affectée avant d'engager une équipe")
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            team = conn.execute("SELECT id, name FROM teams WHERE id = ?", (equipe_id,)).fetchone()
            if team is None:
                raise ValueError("Équipe introuvable")
            cursor = conn.execute(
                """
                INSERT INTO interventions (mission_id, equipe_id, date_engagement, statut)
                VALUES (?, ?, ?, 'ENGAGEE')
                """,
                (mission_id, equipe_id, now),
            )
            intervention_id = int(cursor.lastrowid)
            conn.execute(
                """
                INSERT INTO intervention_statuts (intervention_id, statut, date_statut, auteur_id)
                VALUES (?, 'ENGAGEE', ?, ?)
                """,
                (intervention_id, now, OPERATEUR_POSTE),
            )
            self._append(
                conn, mission["operation_id"], categorie="INT", priorite=mission["priorite"],
                titre=f"Équipe engagée : {team['name']}",
                description=f"{team['name']} engagée sur {mission['reference']}.",
                origine_type="intervention", origine_reference=str(intervention_id),
                mission_id=mission_id, idempotence_key=f"intervention:{intervention_id}:engagee",
            )
        return self.get_intervention(intervention_id)

    def update_intervention(self, intervention_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        current = self.get_intervention(intervention_id)
        statut = str(payload.get("statut") or current["statut"])
        allowed = {
            "ENGAGEE": {"EN_ROUTE", "ANNULEE"},
            "EN_ROUTE": {"SUR_SITE", "ANNULEE"},
            "SUR_SITE": {"TERMINEE", "ANNULEE"},
            "TERMINEE": set(),
            "ANNULEE": set(),
        }
        if statut != current["statut"] and statut not in allowed[current["statut"]]:
            raise ValueError("Transition d'intervention refusée")
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                UPDATE interventions
                SET statut = ?,
                    date_depart = COALESCE(?, date_depart),
                    date_arrivee = COALESCE(?, date_arrivee),
                    date_fin = COALESCE(?, date_fin),
                    compte_rendu = ?,
                    resultat = ?
                WHERE id = ?
                """,
                (
                    statut,
                    now if statut == "EN_ROUTE" else None,
                    now if statut == "SUR_SITE" else None,
                    now if statut in {"TERMINEE", "ANNULEE"} else None,
                    str(payload.get("compte_rendu") or current["compte_rendu"]),
                    str(payload.get("resultat") or current["resultat"]),
                    intervention_id,
                ),
            )
            if statut != current["statut"]:
                conn.execute(
                    """
                    INSERT INTO intervention_statuts (intervention_id, statut, date_statut, auteur_id)
                    VALUES (?, ?, ?, ?)
                    """,
                    (intervention_id, statut, now, OPERATEUR_POSTE),
                )
                mission = self._mission_row(conn, current["mission_id"])
                categorie = "FIN" if statut == "TERMINEE" else "INT"
                self._append(
                    conn, mission["operation_id"], categorie=categorie, priorite=mission["priorite"],
                    titre=f"Intervention {statut.lower()}",
                    description=str(payload.get("compte_rendu") or f"Intervention {intervention_id} : {statut}."),
                    origine_type="intervention", origine_reference=str(intervention_id),
                    mission_id=mission["id"], idempotence_key=f"intervention:{intervention_id}:{statut}",
                )
        return self.get_intervention(intervention_id)

    def get_intervention(self, intervention_id: int) -> dict[str, Any]:
        with self.store._connect() as conn:
            row = conn.execute("SELECT * FROM interventions WHERE id = ?", (intervention_id,)).fetchone()
        if row is None:
            raise ValueError("Intervention introuvable")
        return dict(row)

    def list_interventions(self, mission_id: int | None = None) -> list[dict[str, Any]]:
        with self.store._connect() as conn:
            if mission_id is None:
                rows = conn.execute("SELECT * FROM interventions ORDER BY id DESC").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM interventions WHERE mission_id = ? ORDER BY id",
                    (mission_id,),
                ).fetchall()
        return [dict(row) for row in rows]

    def create_communication(self, payload: dict[str, Any]) -> dict[str, Any]:
        operation_id = int(payload.get("operation_id") or self.current_operation()["id"])
        canal = str(payload.get("canal") or "").strip()
        contenu = str(payload.get("contenu") or "").strip()
        if not contenu:
            raise ValueError("Le contenu de la communication est requis")
        if canal not in {"RADIO", "TELEPHONE", "EMAIL", "MESSAGERIE", "TERRAIN", "AUTRE"}:
            raise ValueError("Canal de communication inconnu")
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            self._require_open_operation(conn, operation_id)
            cursor = conn.execute(
                """
                INSERT INTO communications (
                    operation_id, date_communication, canal, emetteur, destinataire,
                    objet, contenu, operateur_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    operation_id, str(payload.get("date_communication") or now), canal,
                    str(payload.get("emetteur") or "").strip() or "Poste",
                    str(payload.get("destinataire") or "").strip() or "Non précisé",
                    str(payload.get("objet") or "").strip() or "Communication",
                    contenu, OPERATEUR_POSTE, now,
                ),
            )
            comm_id = int(cursor.lastrowid)
        return self.get_communication(comm_id)

    def get_communication(self, comm_id: int) -> dict[str, Any]:
        with self.store._connect() as conn:
            row = conn.execute("SELECT * FROM communications WHERE id = ?", (comm_id,)).fetchone()
        if row is None:
            raise ValueError("Communication introuvable")
        return dict(row)

    def list_communications(self, operation_id: int | None = None) -> list[dict[str, Any]]:
        operation_id = operation_id or self.current_operation()["id"]
        with self.store._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM communications WHERE operation_id = ? ORDER BY id DESC",
                (operation_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def communication_to_entry(self, comm_id: int) -> dict[str, Any]:
        comm = self.get_communication(comm_id)
        if comm["entree_mc_id"]:
            return self.get_entry(int(comm["entree_mc_id"]))
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            entry_id = self._append(
                conn, comm["operation_id"], categorie="COM", priorite="NORMALE",
                titre=comm["objet"], description=comm["contenu"],
                date_fait=comm["date_communication"], origine_type="communication",
                origine_reference=str(comm_id), idempotence_key=f"communication:{comm_id}",
            )
            conn.execute("UPDATE communications SET entree_mc_id = ? WHERE id = ?", (entry_id, comm_id))
        return self.get_entry(entry_id)

    def create_moyen(self, payload: dict[str, Any]) -> dict[str, Any]:
        nom = str(payload.get("nom") or "").strip()
        type_moyen = str(payload.get("type_moyen") or "").strip()
        if not nom:
            raise ValueError("Le nom du moyen est requis")
        if type_moyen not in {"VEHICULE", "REMORQUE", "MATERIEL", "AUTRE"}:
            raise ValueError("Type de moyen inconnu")
        with self.store._lock, self.store._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO moyens (nom, type_moyen, indicatif, disponibilite, created_at)
                VALUES (?, ?, ?, 'DISPONIBLE', ?)
                """,
                (nom, type_moyen, str(payload.get("indicatif") or "").strip(), utc_now()),
            )
            moyen_id = int(cursor.lastrowid)
        return self.get_moyen(moyen_id)

    def list_moyens(self) -> list[dict[str, Any]]:
        with self.store._connect() as conn:
            rows = conn.execute("SELECT * FROM moyens ORDER BY id").fetchall()
        return [dict(row) for row in rows]

    def get_moyen(self, moyen_id: int) -> dict[str, Any]:
        with self.store._connect() as conn:
            row = conn.execute("SELECT * FROM moyens WHERE id = ?", (moyen_id,)).fetchone()
        if row is None:
            raise ValueError("Moyen introuvable")
        return dict(row)

    def engage_moyen(self, moyen_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        operation_id = int(payload.get("operation_id") or self.current_operation()["id"])
        mission_id = _optional_id(payload.get("mission_id"))
        equipe_id = _optional_id(payload.get("equipe_id"))
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            moyen = conn.execute("SELECT * FROM moyens WHERE id = ?", (moyen_id,)).fetchone()
            if moyen is None:
                raise ValueError("Moyen introuvable")
            open_one = conn.execute(
                "SELECT id FROM moyen_engagements WHERE moyen_id = ? AND statut = 'ENGAGE'",
                (moyen_id,),
            ).fetchone()
            if open_one:
                raise ValueError("Ce moyen est déjà engagé")
            if mission_id is not None:
                mission = self._mission_row(conn, mission_id)
                if int(mission["operation_id"]) != operation_id:
                    raise ValueError("La mission n'appartient pas à cette opération")
            cursor = conn.execute(
                """
                INSERT INTO moyen_engagements (
                    moyen_id, operation_id, mission_id, equipe_id, date_debut, statut
                ) VALUES (?, ?, ?, ?, ?, 'ENGAGE')
                """,
                (moyen_id, operation_id, mission_id, equipe_id, now),
            )
            conn.execute("UPDATE moyens SET disponibilite = 'ENGAGE' WHERE id = ?", (moyen_id,))
            self._append(
                conn, operation_id, categorie="MAT", priorite="NORMALE",
                titre=f"Moyen engagé : {moyen['nom']}",
                description=f"{moyen['nom']} engagé.",
                origine_type="moyen", origine_reference=str(moyen_id),
                mission_id=mission_id, idempotence_key=f"moyen:{cursor.lastrowid}:engage",
            )
        return self.get_moyen(moyen_id)

    def release_moyen(self, moyen_id: int) -> dict[str, Any]:
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            engagement = conn.execute(
                "SELECT * FROM moyen_engagements WHERE moyen_id = ? AND statut = 'ENGAGE'",
                (moyen_id,),
            ).fetchone()
            if engagement is None:
                raise ValueError("Ce moyen n'est pas engagé")
            conn.execute(
                "UPDATE moyen_engagements SET statut = 'LIBERE', date_fin = ? WHERE id = ?",
                (now, engagement["id"]),
            )
            conn.execute("UPDATE moyens SET disponibilite = 'DISPONIBLE' WHERE id = ?", (moyen_id,))
        return self.get_moyen(moyen_id)

    def move_stock(self, payload: dict[str, Any]) -> dict[str, Any]:
        article_id = int(payload["article_id"])
        site_id = _optional_id(payload.get("site_id"))
        quantity = int(payload["quantite"])
        kind = str(payload.get("type_mouvement") or "")
        if quantity <= 0:
            raise ValueError("La quantité doit être positive")
        if kind not in {"ENTREE", "SORTIE", "TRANSFERT", "CORRECTION", "CONSOMMATION", "DISTRIBUTION"}:
            raise ValueError("Type de mouvement inconnu")
        delta = quantity if kind in {"ENTREE", "CORRECTION"} else -quantity
        with self.store._lock, self.store._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT id, quantite FROM stocks WHERE article_id = ? AND site_id IS ?",
                (article_id, site_id),
            ).fetchone()
            current = int(row["quantite"]) if row else 0
            updated = current + delta
            if updated < 0:
                raise ValueError("Stock insuffisant")
            if row:
                conn.execute("UPDATE stocks SET quantite = ? WHERE id = ?", (updated, row["id"]))
            else:
                conn.execute(
                    "INSERT INTO stocks (article_id, site_id, quantite) VALUES (?, ?, ?)",
                    (article_id, site_id, updated),
                )
            conn.execute(
                """
                INSERT INTO mouvements_stock (
                    article_id, site_id, operation_id, type_mouvement, quantite, motif, created_at, auteur_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    article_id, site_id, _optional_id(payload.get("operation_id")),
                    kind, quantity, str(payload.get("motif") or ""), utc_now(), OPERATEUR_POSTE,
                ),
            )
        return {"article_id": article_id, "site_id": site_id, "quantite": updated}

    def create_article(self, nom: str, unite: str = "unité") -> dict[str, Any]:
        nom = nom.strip()
        if not nom:
            raise ValueError("Le nom de l'article est requis")
        with self.store._lock, self.store._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO articles (nom, unite) VALUES (?, ?)",
                (nom, unite.strip() or "unité"),
            )
            article_id = int(cursor.lastrowid)
            row = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
        return dict(row)

    def list_stocks(self) -> list[dict[str, Any]]:
        with self.store._connect() as conn:
            rows = conn.execute(
                """
                SELECT s.*, a.nom, a.unite
                FROM stocks s JOIN articles a ON a.id = s.article_id
                ORDER BY a.nom
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def add_count(self, payload: dict[str, Any]) -> dict[str, Any]:
        operation_id = int(payload.get("operation_id") or self.current_operation()["id"])
        personnes = int(payload.get("personnes"))
        if personnes < 0:
            raise ValueError("Le comptage ne peut pas être négatif")
        now = utc_now()
        with self.store._lock, self.store._connect() as conn:
            site_id = _optional_id(payload.get("site_id"))
            self._assert_site(conn, operation_id, site_id)
            cursor = conn.execute(
                """
                INSERT INTO comptages_population (
                    operation_id, site_id, date_comptage, personnes, commentaire, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    operation_id, site_id, str(payload.get("date_comptage") or now),
                    personnes, str(payload.get("commentaire") or "").strip(), now,
                ),
            )
            row = conn.execute("SELECT * FROM comptages_population WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return dict(row)

    def dashboard(self) -> dict[str, Any]:
        operation = self.current_operation()
        operation_id = int(operation["id"])
        with self.store._connect() as conn:
            missions = conn.execute(
                "SELECT COUNT(*) FROM missions WHERE operation_id = ? AND statut IN ('AFFECTEE', 'EN_COURS')",
                (operation_id,),
            ).fetchone()[0]
            demandes = conn.execute(
                "SELECT COUNT(*) FROM demandes WHERE operation_id = ? AND statut IN ('ENREGISTREE', 'QUALIFIEE', 'AFFECTEE')",
                (operation_id,),
            ).fetchone()[0]
            equipes = conn.execute(
                """
                SELECT COUNT(DISTINCT i.equipe_id)
                FROM interventions i
                JOIN missions m ON m.id = i.mission_id
                WHERE m.operation_id = ? AND i.statut IN ('ENGAGEE', 'EN_ROUTE', 'SUR_SITE')
                """,
                (operation_id,),
            ).fetchone()[0]
            moyens = conn.execute(
                "SELECT COUNT(*) FROM moyens WHERE disponibilite = 'DISPONIBLE'"
            ).fetchone()[0]
            critiques = conn.execute(
                """
                SELECT COUNT(*) FROM main_courante_entrees
                WHERE operation_id = ? AND priorite = 'CRITIQUE' AND statut_traitement != 'TRAITEE'
                """,
                (operation_id,),
            ).fetchone()[0]
        derniers = self.list_entries({"operation_id": operation_id})[-8:]
        return {
            "operation": operation,
            "missions_actives": missions,
            "demandes_en_attente": demandes,
            "equipes_engagees": equipes,
            "moyens_disponibles": moyens,
            "evenements_critiques": critiques,
            "derniers": list(reversed(derniers)),
        }

    def refuse_delete(self) -> None:
        raise ValueError("La suppression d'une entrée de main courante est interdite")

    def _append(self, conn: sqlite3.Connection, operation_id: int, **fields: Any) -> int:
        operation = self._require_open_operation(conn, operation_id, allow_closed_journal=True)
        if fields.get("idempotence_key"):
            existing = conn.execute(
                "SELECT id FROM main_courante_entrees WHERE idempotence_key = ?",
                (fields["idempotence_key"],),
            ).fetchone()
            if existing:
                return int(existing["id"])
        categorie = conn.execute(
            "SELECT id FROM main_courante_categories WHERE code = ? AND actif = 1",
            (fields["categorie"],),
        ).fetchone()
        if categorie is None:
            raise ValueError("Catégorie inconnue")
        if fields["priorite"] not in PRIORITES:
            raise ValueError("Priorité inconnue")
        site_id = fields.get("site_id")
        mission_id = fields.get("mission_id")
        self._assert_site(conn, operation_id, site_id)
        if mission_id is not None:
            mission = self._mission_row(conn, int(mission_id))
            if int(mission["operation_id"]) != operation_id:
                raise ValueError("La mission n'appartient pas à cette opération")
        titre = str(fields.get("titre") or "").strip()
        description = str(fields.get("description") or "").strip()
        if not titre or not description:
            raise ValueError("Le titre et la description sont requis")
        now = utc_now()
        conn.execute(
            "INSERT OR IGNORE INTO main_courante_compteurs (operation_id, dernier_numero) VALUES (?, 0)",
            (operation_id,),
        )
        conn.execute(
            "UPDATE main_courante_compteurs SET dernier_numero = dernier_numero + 1 WHERE operation_id = ?",
            (operation_id,),
        )
        numero = conn.execute(
            "SELECT dernier_numero FROM main_courante_compteurs WHERE operation_id = ?",
            (operation_id,),
        ).fetchone()[0]
        cursor = conn.execute(
            """
            INSERT INTO main_courante_entrees (
                operation_id, numero, date_fait, date_reception, date_saisie, auteur_id,
                origine_type, origine_reference, categorie_id, priorite, titre, description,
                site_id, mission_id, statut_traitement, confidentialite, created_at,
                journal_id, idempotence_key, correction_de_id, motif_correction
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                operation_id, numero,
                fields.get("date_fait") or now,
                fields.get("date_reception"),
                now,
                OPERATEUR_POSTE,
                fields.get("origine_type") or "poste",
                fields.get("origine_reference") or "",
                int(categorie["id"]),
                fields["priorite"],
                titre[:160],
                description[:4000],
                site_id,
                mission_id,
                fields.get("statut_traitement") or "OUVERTE",
                fields.get("confidentialite") or "NORMALE",
                now,
                fields.get("journal_id"),
                fields.get("idempotence_key"),
                fields.get("correction_de_id"),
                fields.get("motif_correction") or "",
            ),
        )
        return int(cursor.lastrowid)

    def _set_current(self, conn: sqlite3.Connection, operation_id: int) -> None:
        conn.execute("UPDATE operations SET courante = 0 WHERE courante = 1")
        conn.execute(
            "UPDATE operations SET courante = 1, updated_at = ? WHERE id = ?",
            (utc_now(), operation_id),
        )

    def _operation(self, conn: sqlite3.Connection, operation_id: int) -> dict[str, Any]:
        row = conn.execute("SELECT * FROM operations WHERE id = ?", (operation_id,)).fetchone()
        if row is None:
            raise ValueError("Opération introuvable")
        return dict(row)

    def _require_open_operation(
        self, conn: sqlite3.Connection, operation_id: int, allow_closed_journal: bool = False
    ) -> dict[str, Any]:
        operation = self._operation(conn, operation_id)
        if operation["statut"] in {"CLOTUREE", "ANNULEE"} and not allow_closed_journal:
            raise ValueError("L'opération est close")
        if operation["statut"] == "CLOTUREE" and allow_closed_journal:
            raise ValueError("L'opération clôturée n'accepte plus d'entrée")
        return operation

    def _assert_site(self, conn: sqlite3.Connection, operation_id: int, site_id: int | None) -> None:
        if site_id is None:
            return
        row = conn.execute("SELECT operation_id FROM sites WHERE id = ?", (site_id,)).fetchone()
        if row is None or int(row["operation_id"]) != operation_id:
            raise ValueError("Le site n'appartient pas à cette opération")

    def _entry_row(self, conn: sqlite3.Connection, entry_id: int) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM main_courante_entrees WHERE id = ?", (entry_id,)).fetchone()
        if row is None:
            raise ValueError("Entrée introuvable")
        return row

    def _mission_row(self, conn: sqlite3.Connection, mission_id: int) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM missions WHERE id = ?", (mission_id,)).fetchone()
        if row is None:
            raise ValueError("Mission introuvable")
        return row

    def _entry_by_key(self, key: str) -> dict[str, Any] | None:
        with self.store._connect() as conn:
            row = conn.execute(
                "SELECT id FROM main_courante_entrees WHERE idempotence_key = ?",
                (key,),
            ).fetchone()
        return dict(row) if row else None

    def _fts_ready(self) -> bool:
        with self.store._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE name = 'main_courante_fts'"
            ).fetchone()
        return row is not None

    def _audit(
        self,
        conn: sqlite3.Connection,
        operation_id: int | None,
        entite: str,
        entite_id: int | None,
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
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (utc_now(), OPERATEUR_POSTE, operation_id, entite, entite_id, action, ancienne, nouvelle, motif),
        )


def _entry_fields(payload: dict[str, Any], fallback: dict[str, Any] | None = None) -> dict[str, Any]:
    fallback = fallback or {}
    categorie = payload.get("categorie") or fallback.get("categorie") or "INFO"
    return {
        "categorie": str(categorie),
        "priorite": str(payload.get("priorite") or fallback.get("priorite") or "NORMALE"),
        "titre": str(payload.get("titre") or fallback.get("titre") or ""),
        "description": str(payload.get("description") or fallback.get("description") or ""),
        "date_fait": _optional_text(payload.get("date_fait")) or fallback.get("date_fait"),
        "date_reception": _optional_text(payload.get("date_reception")) or fallback.get("date_reception"),
        "origine_type": str(payload.get("origine_type") or fallback.get("origine_type") or "poste"),
        "origine_reference": str(payload.get("origine_reference") or fallback.get("origine_reference") or ""),
        "site_id": _optional_id(payload.get("site_id") if "site_id" in payload else fallback.get("site_id")),
        "mission_id": _optional_id(payload.get("mission_id") if "mission_id" in payload else fallback.get("mission_id")),
        "statut_traitement": str(payload.get("statut_traitement") or "OUVERTE"),
        "confidentialite": str(payload.get("confidentialite") or fallback.get("confidentialite") or "NORMALE"),
    }


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _optional_id(value: Any) -> int | None:
    if value in (None, ""):
        return None
    return int(value)


def _coords(latitude: Any, longitude: Any) -> tuple[float | None, float | None]:
    if latitude in (None, "") and longitude in (None, ""):
        return None, None
    if latitude in (None, "") or longitude in (None, ""):
        raise ValueError("La position du site demande une latitude et une longitude")
    lat = float(latitude)
    lon = float(longitude)
    if lat < -90 or lat > 90 or lon < -180 or lon > 180:
        raise ValueError("Position de site hors limites")
    return lat, lon


def operation_id_seed() -> str:
    return utc_now().replace(":", "").replace("-", "") + str(threading_counter())


_COUNTER = 0


def threading_counter() -> int:
    global _COUNTER
    _COUNTER += 1
    return _COUNTER


def _fts_query(query: str) -> str:
    tokens = [token.replace('"', "") for token in query.split() if token.replace('"', "")]
    if not tokens:
        return '""'
    return " ".join(f'"{token}"' for token in tokens)
