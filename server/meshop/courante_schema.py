"""Migrations additives de la main courante opérationnelle."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

CATEGORIES = (
    ("INFO", "Information"),
    ("OBS", "Observation"),
    ("DEM", "Demande"),
    ("DEC", "Décision"),
    ("ACT", "Action"),
    ("INT", "Intervention"),
    ("MED", "Événement sanitaire"),
    ("LOG", "Logistique"),
    ("RH", "Ressources humaines"),
    ("MAT", "Matériel"),
    ("COM", "Communication"),
    ("SEC", "Sécurité"),
    ("MET", "Météorologie"),
    ("SIT", "Situation générale"),
    ("ALR", "Alerte"),
    ("FIN", "Fin de mission"),
)

def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


SCHEMA_V1 = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS organisations (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS operateurs (
    id INTEGER PRIMARY KEY,
    libelle TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS operations (
    id INTEGER PRIMARY KEY,
    reference TEXT NOT NULL UNIQUE,
    organisation_id INTEGER NOT NULL REFERENCES organisations(id),
    type_operation TEXT NOT NULL CHECK (type_operation IN ('DPS', 'ACTIVATION', 'EXERCICE', 'AUTRE')),
    nom TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    date_debut_prevue TEXT,
    date_fin_prevue TEXT,
    date_debut_reelle TEXT,
    date_fin_reelle TEXT,
    statut TEXT NOT NULL CHECK (statut IN ('PREPARATION', 'ACTIVE', 'SUSPENDUE', 'TERMINEE', 'CLOTUREE', 'ANNULEE')),
    responsable_id INTEGER REFERENCES operateurs(id),
    niveau_activation TEXT NOT NULL DEFAULT '',
    courante INTEGER NOT NULL DEFAULT 0 CHECK (courante IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS operations_une_courante
    ON operations(courante) WHERE courante = 1;

CREATE TABLE IF NOT EXISTS main_courante_categories (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    libelle TEXT NOT NULL,
    actif INTEGER NOT NULL DEFAULT 1 CHECK (actif IN (0, 1))
);

CREATE TABLE IF NOT EXISTS main_courante_compteurs (
    operation_id INTEGER PRIMARY KEY REFERENCES operations(id),
    dernier_numero INTEGER NOT NULL CHECK (dernier_numero >= 0)
);

CREATE TABLE IF NOT EXISTS sites (
    id INTEGER PRIMARY KEY,
    operation_id INTEGER NOT NULL REFERENCES operations(id),
    nom TEXT NOT NULL,
    type_site TEXT NOT NULL CHECK (type_site IN (
        'PC', 'DPS', 'POSTE_SECOURS', 'CAI', 'HEBERGEMENT', 'DEPOT',
        'POINT_DISTRIBUTION', 'POINT_REGROUPEMENT', 'AUTRE'
    )),
    adresse TEXT NOT NULL DEFAULT '',
    commune TEXT NOT NULL DEFAULT '',
    code_insee TEXT NOT NULL DEFAULT '',
    latitude REAL,
    longitude REAL,
    capacite INTEGER,
    statut TEXT NOT NULL DEFAULT 'OUVERT' CHECK (statut IN ('OUVERT', 'FERME')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS demandes (
    id INTEGER PRIMARY KEY,
    operation_id INTEGER NOT NULL REFERENCES operations(id),
    reference TEXT NOT NULL,
    date_reception TEXT NOT NULL,
    demandeur TEXT NOT NULL,
    canal TEXT NOT NULL,
    objet TEXT NOT NULL,
    priorite TEXT NOT NULL CHECK (priorite IN ('NORMALE', 'URGENTE', 'CRITIQUE')),
    statut TEXT NOT NULL CHECK (statut IN (
        'ENREGISTREE', 'QUALIFIEE', 'AFFECTEE', 'REFUSEE', 'TRANSFORMEE', 'CLOTUREE'
    )),
    site_id INTEGER REFERENCES sites(id),
    justification TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (operation_id, reference)
);

CREATE TABLE IF NOT EXISTS missions (
    id INTEGER PRIMARY KEY,
    operation_id INTEGER NOT NULL REFERENCES operations(id),
    demande_id INTEGER REFERENCES demandes(id),
    reference TEXT NOT NULL,
    type_mission TEXT NOT NULL,
    description TEXT NOT NULL,
    priorite TEXT NOT NULL CHECK (priorite IN ('NORMALE', 'URGENTE', 'CRITIQUE')),
    statut TEXT NOT NULL CHECK (statut IN (
        'EN_ATTENTE', 'VALIDEE', 'AFFECTEE', 'EN_COURS', 'SUSPENDUE', 'TERMINEE', 'ANNULEE'
    )),
    site_id INTEGER REFERENCES sites(id),
    equipe_id INTEGER REFERENCES teams(id),
    date_creation TEXT NOT NULL,
    date_debut TEXT,
    date_fin TEXT,
    UNIQUE (operation_id, reference)
);

CREATE TABLE IF NOT EXISTS interventions (
    id INTEGER PRIMARY KEY,
    mission_id INTEGER NOT NULL REFERENCES missions(id),
    equipe_id INTEGER NOT NULL REFERENCES teams(id),
    date_engagement TEXT NOT NULL,
    date_depart TEXT,
    date_arrivee TEXT,
    date_fin TEXT,
    compte_rendu TEXT NOT NULL DEFAULT '',
    resultat TEXT NOT NULL DEFAULT '',
    statut TEXT NOT NULL CHECK (statut IN ('ENGAGEE', 'EN_ROUTE', 'SUR_SITE', 'TERMINEE', 'ANNULEE'))
);

CREATE TABLE IF NOT EXISTS intervention_statuts (
    id INTEGER PRIMARY KEY,
    intervention_id INTEGER NOT NULL REFERENCES interventions(id),
    statut TEXT NOT NULL,
    date_statut TEXT NOT NULL,
    auteur_id INTEGER REFERENCES operateurs(id)
);

CREATE TABLE IF NOT EXISTS main_courante_entrees (
    id INTEGER PRIMARY KEY,
    operation_id INTEGER NOT NULL REFERENCES operations(id),
    numero INTEGER NOT NULL CHECK (numero >= 1),
    date_fait TEXT NOT NULL,
    date_reception TEXT,
    date_saisie TEXT NOT NULL,
    auteur_id INTEGER NOT NULL REFERENCES operateurs(id),
    origine_type TEXT NOT NULL,
    origine_reference TEXT NOT NULL DEFAULT '',
    categorie_id INTEGER NOT NULL REFERENCES main_courante_categories(id),
    priorite TEXT NOT NULL CHECK (priorite IN ('NORMALE', 'URGENTE', 'CRITIQUE')),
    titre TEXT NOT NULL,
    description TEXT NOT NULL,
    site_id INTEGER REFERENCES sites(id),
    mission_id INTEGER REFERENCES missions(id),
    statut_traitement TEXT NOT NULL CHECK (statut_traitement IN ('OUVERTE', 'EN_COURS', 'TRAITEE', 'ANNULEE')),
    confidentialite TEXT NOT NULL CHECK (confidentialite IN ('NORMALE', 'RESTREINTE')),
    created_at TEXT NOT NULL,
    journal_id INTEGER,
    idempotence_key TEXT UNIQUE,
    correction_de_id INTEGER REFERENCES main_courante_entrees(id),
    motif_correction TEXT NOT NULL DEFAULT '',
    UNIQUE (operation_id, numero)
);

CREATE TABLE IF NOT EXISTS main_courante_liens (
    id INTEGER PRIMARY KEY,
    entree_source_id INTEGER NOT NULL REFERENCES main_courante_entrees(id),
    entree_cible_id INTEGER NOT NULL REFERENCES main_courante_entrees(id),
    type_lien TEXT NOT NULL CHECK (type_lien IN (
        'REPONSE_A', 'SUITE_DE', 'CORRECTION_DE', 'DECISION_ISSUE_DE', 'DOUBLON_DE'
    )),
    created_at TEXT NOT NULL,
    CHECK (entree_source_id != entree_cible_id),
    UNIQUE (entree_source_id, entree_cible_id, type_lien)
);

CREATE TABLE IF NOT EXISTS communications (
    id INTEGER PRIMARY KEY,
    operation_id INTEGER NOT NULL REFERENCES operations(id),
    date_communication TEXT NOT NULL,
    canal TEXT NOT NULL CHECK (canal IN ('RADIO', 'TELEPHONE', 'EMAIL', 'MESSAGERIE', 'TERRAIN', 'AUTRE')),
    emetteur TEXT NOT NULL,
    destinataire TEXT NOT NULL,
    objet TEXT NOT NULL,
    contenu TEXT NOT NULL,
    operateur_id INTEGER NOT NULL REFERENCES operateurs(id),
    entree_mc_id INTEGER REFERENCES main_courante_entrees(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS moyens (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL,
    type_moyen TEXT NOT NULL CHECK (type_moyen IN ('VEHICULE', 'REMORQUE', 'MATERIEL', 'AUTRE')),
    indicatif TEXT NOT NULL DEFAULT '',
    disponibilite TEXT NOT NULL DEFAULT 'DISPONIBLE' CHECK (disponibilite IN ('DISPONIBLE', 'ENGAGE', 'INDISPONIBLE')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS moyen_engagements (
    id INTEGER PRIMARY KEY,
    moyen_id INTEGER NOT NULL REFERENCES moyens(id),
    operation_id INTEGER NOT NULL REFERENCES operations(id),
    mission_id INTEGER REFERENCES missions(id),
    equipe_id INTEGER REFERENCES teams(id),
    date_debut TEXT NOT NULL,
    date_fin TEXT,
    statut TEXT NOT NULL CHECK (statut IN ('ENGAGE', 'LIBERE'))
);

CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL UNIQUE,
    unite TEXT NOT NULL DEFAULT 'unité'
);

CREATE TABLE IF NOT EXISTS stocks (
    id INTEGER PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id),
    site_id INTEGER REFERENCES sites(id),
    quantite INTEGER NOT NULL CHECK (quantite >= 0),
    UNIQUE (article_id, site_id)
);

CREATE TABLE IF NOT EXISTS mouvements_stock (
    id INTEGER PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id),
    site_id INTEGER REFERENCES sites(id),
    operation_id INTEGER REFERENCES operations(id),
    type_mouvement TEXT NOT NULL CHECK (type_mouvement IN (
        'ENTREE', 'SORTIE', 'TRANSFERT', 'CORRECTION', 'CONSOMMATION', 'DISTRIBUTION'
    )),
    quantite INTEGER NOT NULL CHECK (quantite > 0),
    motif TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    auteur_id INTEGER REFERENCES operateurs(id)
);

CREATE TABLE IF NOT EXISTS distributions (
    id INTEGER PRIMARY KEY,
    operation_id INTEGER NOT NULL REFERENCES operations(id),
    site_id INTEGER REFERENCES sites(id),
    article_id INTEGER NOT NULL REFERENCES articles(id),
    quantite INTEGER NOT NULL CHECK (quantite > 0),
    beneficiaires INTEGER NOT NULL DEFAULT 0 CHECK (beneficiaires >= 0),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS comptages_population (
    id INTEGER PRIMARY KEY,
    operation_id INTEGER NOT NULL REFERENCES operations(id),
    site_id INTEGER REFERENCES sites(id),
    date_comptage TEXT NOT NULL,
    personnes INTEGER NOT NULL CHECK (personnes >= 0),
    commentaire TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_evenements (
    id INTEGER PRIMARY KEY,
    date_action TEXT NOT NULL,
    utilisateur_id INTEGER REFERENCES operateurs(id),
    operation_id INTEGER REFERENCES operations(id),
    entite TEXT NOT NULL,
    entite_id INTEGER,
    action TEXT NOT NULL CHECK (action IN (
        'CREATE', 'UPDATE', 'DELETE', 'EXPORT', 'CLOTURE', 'REOUVERTURE', 'CONSULTATION'
    )),
    ancienne_valeur TEXT NOT NULL DEFAULT '',
    nouvelle_valeur TEXT NOT NULL DEFAULT '',
    motif TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_mc_operation_numero ON main_courante_entrees(operation_id, numero);
CREATE INDEX IF NOT EXISTS idx_mc_date_fait ON main_courante_entrees(date_fait);
CREATE INDEX IF NOT EXISTS idx_mc_categorie ON main_courante_entrees(categorie_id);
CREATE INDEX IF NOT EXISTS idx_mc_priorite ON main_courante_entrees(priorite);
CREATE INDEX IF NOT EXISTS idx_mc_mission ON main_courante_entrees(mission_id);
CREATE INDEX IF NOT EXISTS idx_demandes_operation ON demandes(operation_id, statut);
CREATE INDEX IF NOT EXISTS idx_missions_operation ON missions(operation_id, statut);
CREATE INDEX IF NOT EXISTS idx_sites_operation ON sites(operation_id);
CREATE INDEX IF NOT EXISTS idx_engagements_moyen ON moyen_engagements(moyen_id, statut);
"""


def apply_migrations(conn: sqlite3.Connection, operation_name: str) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        )
        """
    )
    applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
    if 1 not in applied:
        conn.executescript(SCHEMA_V1)
        _seed(conn, operation_name)
        _ensure_fts(conn)
        conn.execute(
            "INSERT INTO schema_migrations (version, applied_at) VALUES (1, ?)",
            (_now(),),
        )
        applied.add(1)
    else:
        _ensure_fts(conn)
    if 2 not in applied:
        _migrate_structure(conn)
        conn.execute(
            "INSERT INTO schema_migrations (version, applied_at) VALUES (2, ?)",
            (_now(),),
        )


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def _add_column(conn: sqlite3.Connection, table: str, definition: str) -> None:
    name = definition.split()[0]
    if name not in _columns(conn, table):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {definition}")


def _migrate_structure(conn: sqlite3.Connection) -> None:
    """Ajoute la fiche structure sans toucher aux opérations déjà enregistrées."""
    for definition in (
        "nom_officiel TEXT NOT NULL DEFAULT ''",
        "nom_court TEXT NOT NULL DEFAULT ''",
        "type_structure TEXT NOT NULL DEFAULT 'AUTRE'",
        "adresse TEXT NOT NULL DEFAULT ''",
        "telephone TEXT NOT NULL DEFAULT ''",
        "courriel TEXT NOT NULL DEFAULT ''",
        "site_web TEXT NOT NULL DEFAULT ''",
        "siren TEXT NOT NULL DEFAULT ''",
        "rna TEXT NOT NULL DEFAULT ''",
        "agrement TEXT NOT NULL DEFAULT ''",
        "fonction_signataire TEXT NOT NULL DEFAULT ''",
        "mention_diffusion TEXT NOT NULL DEFAULT ''",
        "logo_fichier TEXT NOT NULL DEFAULT ''",
        "updated_at TEXT NOT NULL DEFAULT ''",
    ):
        _add_column(conn, "organisations", definition)
    now = _now()
    conn.execute(
        """
        UPDATE organisations
        SET nom_officiel = CASE WHEN TRIM(nom_officiel) = '' THEN nom ELSE nom_officiel END,
            nom_court = CASE WHEN TRIM(nom_court) = '' THEN nom ELSE nom_court END,
            type_structure = CASE WHEN TRIM(type_structure) = '' THEN 'AUTRE' ELSE type_structure END,
            mention_diffusion = CASE
                WHEN TRIM(mention_diffusion) = '' THEN 'Diffusion interne'
                ELSE mention_diffusion
            END,
            updated_at = CASE WHEN TRIM(updated_at) = '' THEN ? ELSE updated_at END
        """,
        (now,),
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS organisation_modifications (
            id INTEGER PRIMARY KEY,
            organisation_id INTEGER NOT NULL REFERENCES organisations(id),
            date_modification TEXT NOT NULL,
            champ TEXT NOT NULL,
            ancienne_valeur TEXT NOT NULL DEFAULT '',
            nouvelle_valeur TEXT NOT NULL DEFAULT '',
            motif TEXT NOT NULL DEFAULT ''
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS documents_entetes (
            id INTEGER PRIMARY KEY,
            document_type TEXT NOT NULL,
            operation_id INTEGER REFERENCES operations(id),
            created_at TEXT NOT NULL,
            entete_json TEXT NOT NULL
        )
        """
    )


def _seed(conn: sqlite3.Connection, operation_name: str) -> None:
    now = _now()
    conn.execute(
        "INSERT OR IGNORE INTO organisations (id, nom, created_at) VALUES (1, ?, ?)",
        ("Structure locale", now),
    )
    conn.execute(
        "INSERT OR IGNORE INTO operateurs (id, libelle, created_at) VALUES (1, ?, ?)",
        ("Poste", now),
    )
    for code, libelle in CATEGORIES:
        conn.execute(
            "INSERT OR IGNORE INTO main_courante_categories (code, libelle, actif) VALUES (?, ?, 1)",
            (code, libelle),
        )
    existing = conn.execute("SELECT id FROM operations LIMIT 1").fetchone()
    if existing is None:
        nom = (operation_name or "Dispositif").strip() or "Dispositif"
        cursor = conn.execute(
            """
            INSERT INTO operations (
                reference, organisation_id, type_operation, nom, description,
                statut, responsable_id, niveau_activation, courante, created_at, updated_at
            ) VALUES ('OP-0001', 1, 'AUTRE', ?, '', 'ACTIVE', 1, '', 1, ?, ?)
            """,
            (nom, now, now),
        )
        conn.execute(
            "INSERT INTO main_courante_compteurs (operation_id, dernier_numero) VALUES (?, 0)",
            (cursor.lastrowid,),
        )


def _ensure_fts(conn: sqlite3.Connection) -> None:
    try:
        conn.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS main_courante_fts USING fts5(
                titre, description, origine_reference,
                content='main_courante_entrees', content_rowid='id'
            )
            """
        )
    except sqlite3.OperationalError:
        return
    conn.execute(
        """
        CREATE TRIGGER IF NOT EXISTS main_courante_fts_ai AFTER INSERT ON main_courante_entrees BEGIN
            INSERT INTO main_courante_fts(rowid, titre, description, origine_reference)
            VALUES (new.id, new.titre, new.description, new.origine_reference);
        END
        """
    )
