"""Tests de la main courante sur une base SQLite temporaire."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from meshop.courante import Courante
from meshop.store import Store


def make_store() -> tuple[tempfile.TemporaryDirectory, Store, Courante]:
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    store = Store(Path(tmp.name))
    courante = Courante(store)
    store.courante = courante
    return tmp, store, courante


class MainCouranteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp, self.store, self.courante = make_store()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_01_operation_dps(self) -> None:
        operation = self.courante.create_operation({"nom": "DPS stade", "type_operation": "DPS"})
        self.assertEqual(operation["type_operation"], "DPS")
        self.assertEqual(operation["statut"], "PREPARATION")
        self.assertTrue(operation["reference"].startswith("OP-"))

    def test_02_activation(self) -> None:
        operation = self.courante.create_operation({"nom": "Aide citoyens", "type_operation": "ACTIVATION"})
        self.assertEqual(operation["type_operation"], "ACTIVATION")
        entries = self.courante.list_entries({"operation_id": operation["id"]})
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["titre"], "Main courante ouverte")
        self.assertEqual(entries[0]["numero"], 1)

    def test_03_entree(self) -> None:
        entry = self.courante.create_entry({
            "titre": "Ouverture du PC",
            "description": "Le PC est armé.",
            "categorie": "SIT",
            "priorite": "NORMALE",
        })
        self.assertEqual(entry["numero"], 1)
        self.assertEqual(entry["titre"], "Ouverture du PC")
        self.assertTrue(entry["date_saisie"])

    def test_04_numerotation(self) -> None:
        first = self.courante.create_entry({"titre": "Un", "description": "Premier fait", "categorie": "INFO"})
        second = self.courante.create_entry({"titre": "Deux", "description": "Deuxième fait", "categorie": "INFO"})
        self.assertEqual(first["numero"], 1)
        self.assertEqual(second["numero"], 2)

    def test_05_concurrence(self) -> None:
        errors: list[str] = []

        def write(index: int) -> None:
            try:
                self.courante.create_entry({
                    "titre": f"Concurrent {index}",
                    "description": f"Saisie {index}",
                    "categorie": "OBS",
                })
            except Exception as exc:  # noqa: BLE001
                errors.append(str(exc))

        threads = [threading.Thread(target=write, args=(index,)) for index in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        numbers = [row["numero"] for row in self.courante.list_entries()]
        self.assertEqual(sorted(numbers), list(range(1, 9)))
        self.assertEqual(len(numbers), len(set(numbers)))

    def test_06_relation_autre_operation(self) -> None:
        other = self.courante.create_operation({"nom": "Autre", "type_operation": "EXERCICE"})
        site = self.courante.create_site({"operation_id": other["id"], "nom": "Site B", "type_site": "PC"})
        current = self.courante.current_operation()
        with self.assertRaises(ValueError):
            self.courante.create_entry({
                "operation_id": current["id"],
                "titre": "Mauvais site",
                "description": "Ne doit pas passer",
                "categorie": "INFO",
                "site_id": site["id"],
            })

    def test_07_demande(self) -> None:
        demande = self.courante.create_demande({
            "demandeur": "PC",
            "objet": "Besoin d'eau",
            "canal": "RADIO",
            "priorite": "URGENTE",
        })
        self.assertEqual(demande["statut"], "ENREGISTREE")
        self.assertTrue(demande["reference"].startswith("DEM-"))

    def test_08_demande_vers_mission(self) -> None:
        demande = self.courante.create_demande({"demandeur": "Mairie", "objet": "Balisage", "canal": "TELEPHONE"})
        mission = self.courante.demande_to_mission(demande["id"])
        self.assertEqual(mission["demande_id"], demande["id"])
        self.assertEqual(self.courante.get_demande(demande["id"])["statut"], "TRANSFORMEE")

    def test_09_affectation_equipe(self) -> None:
        team = self.store.save_team("Equipe test", "disponible", [])
        mission = self.courante.create_mission({"description": "Reconnaître le site"})
        self.courante.change_mission_status(mission["id"], "VALIDEE")
        assigned = self.courante.assign_mission(mission["id"], team["id"])
        self.assertEqual(assigned["equipe_id"], team["id"])
        self.assertEqual(assigned["statut"], "AFFECTEE")

    def test_10_engagement_vehicule(self) -> None:
        moyen = self.courante.create_moyen({"nom": "VPSP 1", "type_moyen": "VEHICULE", "indicatif": "VPSP1"})
        engaged = self.courante.engage_moyen(moyen["id"], {})
        self.assertEqual(engaged["disponibilite"], "ENGAGE")
        with self.assertRaises(ValueError):
            self.courante.engage_moyen(moyen["id"], {})

    def test_11_statut_mission(self) -> None:
        mission = self.courante.create_mission({"description": "Tenir le poste"})
        validated = self.courante.change_mission_status(mission["id"], "VALIDEE")
        self.assertEqual(validated["statut"], "VALIDEE")
        with self.assertRaises(ValueError):
            self.courante.change_mission_status(mission["id"], "TERMINEE")

    def test_12_entree_automatique(self) -> None:
        self.courante.create_demande({"demandeur": "Radio", "objet": "Demande auto", "canal": "RADIO"})
        titles = [row["titre"] for row in self.courante.list_entries()]
        self.assertTrue(any(title.startswith("Demande DEM-") for title in titles))

    def test_messages_et_signalements_alimentent_la_main_courante(self) -> None:
        incoming = self.store.add_message("in", "Besoin d'eau", "!abc", "^all")
        outgoing = self.store.add_message("out", "Bien reçu", "!gw", "^all")
        created = self.store.add_signalement("INC", "FEU", 3, "ALPHA", 48.1, -1.6, "!abc", "in", "received", "radio")
        sent = self.store.add_signalement("SAN", "MAL", 1, "PC", 48.2, -1.5, "!gw", "out", "sent", "poste")
        self.store.disable_signalement(created["id"], "faux")
        self.store.courante.record_message(incoming)
        journal = self.store.add_journal(f"Message reçu de {incoming['from_id']}: {incoming['text']}", "message")
        keys = {row["idempotence_key"] for row in self.courante.list_entries()}
        self.assertNotIn(f"journal:{journal['id']}", keys)
        self.assertEqual(sum(1 for row in self.courante.list_entries() if row["idempotence_key"] == f"message:{incoming['id']}"), 1)
        self.assertIn(f"message:{incoming['id']}", keys)
        self.assertIn(f"message:{outgoing['id']}", keys)
        self.assertIn(f"signalement:{created['id']}:cree", keys)
        self.assertIn(f"signalement:{sent['id']}:cree", keys)
        self.assertIn(f"signalement:{created['id']}:desactive", keys)
        critique = next(row for row in self.courante.list_entries() if row["idempotence_key"] == f"signalement:{created['id']}:cree")
        self.assertEqual(critique["priorite"], "CRITIQUE")
        before = len(self.courante.list_entries())
        self.assertEqual(self.courante.backfill_messages(), 0)
        self.assertEqual(len(self.courante.list_entries()), before)

    def test_backfill_messages_sortants(self) -> None:
        self.store.courante = None
        outgoing = self.store.add_message("out", "Ancien envoi", "!gw", "^all")
        incoming = self.store.add_message("in", "Ancien reçu ", "!abc", "^all")
        self.store.courante = self.courante
        journal = self.store.add_journal(
            f"Message reçu de {incoming['from_id']}: {incoming['text']}".strip(),
            "note",
        )
        with self.store._connect() as conn:
            conn.execute(
                "UPDATE main_courante_entrees SET journal_id = ? WHERE idempotence_key = ?",
                (journal["id"], f"journal:{journal['id']}"),
            )
            conn.execute("UPDATE journal SET kind = 'message' WHERE id = ?", (journal["id"],))
        added = self.courante.backfill_messages()
        keys = {row["idempotence_key"] for row in self.courante.list_entries()}
        self.assertEqual(added, 1)
        self.assertIn(f"message:{outgoing['id']}", keys)
        self.assertNotIn(f"message:{incoming['id']}", keys)
        self.assertEqual(self.courante.backfill_messages(), 0)

    def test_13_idempotence(self) -> None:
        self.store.add_journal("Fait unique", "note")
        self.store.courante.record_journal(1, "2026-12-22T10:00:00+00:00", "note", "Fait unique")
        matches = [row for row in self.courante.list_entries() if row["idempotence_key"] == "journal:1"]
        self.assertEqual(len(matches), 1)

    def test_14_correction(self) -> None:
        original = self.courante.create_entry({
            "titre": "Effectif",
            "description": "12 secouristes",
            "categorie": "RH",
        })
        correction = self.courante.correct_entry(original["id"], {
            "motif": "Erreur de comptage",
            "description": "14 secouristes",
        })
        kept = self.courante.get_entry(original["id"])
        self.assertEqual(kept["description"], "12 secouristes")
        self.assertEqual(kept["titre"], "Effectif")
        self.assertEqual(correction["correction_de_id"], original["id"])
        self.assertEqual(correction["motif_correction"], "Erreur de comptage")
        self.assertTrue(any(link["type_lien"] == "CORRECTION_DE" for link in correction["liens"]))
        listed = {row["id"]: row for row in self.courante.list_entries()}
        self.assertIn(original["id"], listed)
        self.assertIn(correction["id"], listed)
        self.assertEqual(listed[original["id"]]["description"], "12 secouristes")
        self.assertEqual(listed[original["id"]]["corrige_par"], [correction["numero"]])
        self.assertEqual(listed[correction["id"]]["correction_de_numero"], original["numero"])

    def test_17_recherche(self) -> None:
        self.courante.create_entry({"titre": "Pluie", "description": "Averse sur le site", "categorie": "MET", "priorite": "URGENTE"})
        self.courante.create_entry({"titre": "Calme", "description": "RAS", "categorie": "INFO"})
        found = self.courante.list_entries({"q": "Averse", "categorie": "MET", "priorite": "URGENTE"})
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["titre"], "Pluie")

    def test_18_export_csv(self) -> None:
        self.courante.create_entry({"titre": "Export", "description": "Ligne exportée", "categorie": "INFO"})
        content = self.courante.export_csv()
        self.assertIn("numero;date_fait", content)
        self.assertIn("Export", content)
        self.assertIn("numero;date_fait", content)
        audit = sqlite3.connect(self.store.db_path)
        try:
            count = audit.execute("SELECT COUNT(*) FROM audit_evenements WHERE action = 'EXPORT'").fetchone()[0]
        finally:
            audit.close()
        self.assertGreaterEqual(count, 1)

    def test_19_integrite(self) -> None:
        conn = sqlite3.connect(self.store.db_path)
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        finally:
            conn.close()

    def test_activation_main_courante_separee(self) -> None:
        dps = self.courante.create_operation({"nom": "DPS isolé", "type_operation": "DPS", "activer": True})
        exercice = self.courante.create_operation({"nom": "Exercice isolé", "type_operation": "EXERCICE"})
        self.courante.create_entry({
            "operation_id": dps["id"],
            "titre": "Fait DPS",
            "description": "Uniquement sur le DPS",
            "categorie": "INFO",
        })
        dps_titles = [row["titre"] for row in self.courante.list_entries({"operation_id": dps["id"]})]
        exo_titles = [row["titre"] for row in self.courante.list_entries({"operation_id": exercice["id"]})]
        self.assertIn("Fait DPS", dps_titles)
        self.assertNotIn("Fait DPS", exo_titles)
        self.assertEqual(self.courante.current_operation()["id"], dps["id"])

    def test_20_journal_existant_conserve(self) -> None:
        self.store.add_journal("Note historique", "note")
        rows = self.store.list_journal()
        self.assertEqual(rows[0]["message"], "Note historique")
        self.store.save_team("Equipe conservee", "disponible", [])
        names = [team["name"] for team in self.store.list_teams()]
        self.assertIn("Equipe conservee", names)

    def test_suppression_refusee(self) -> None:
        with self.assertRaises(ValueError):
            self.courante.refuse_delete()

    def test_export_pdf_et_entete(self) -> None:
        original = self.courante.create_entry({
            "titre": "Effectif",
            "description": "12 secouristes",
            "categorie": "RH",
        })
        self.courante.correct_entry(original["id"], {
            "motif": "Erreur de comptage",
            "description": "14 secouristes",
        })
        self.courante.structure.update({
            "nom_officiel": "Association d'essai",
            "nom_court": "Essai",
            "type_structure": "AASC",
            "adresse": "1 rue du Stade",
            "telephone": "0477000000",
            "courriel": "contact@example.org",
            "mention_diffusion": "Diffusion interne",
            "motif": "Renseignement de la fiche",
        })
        pdf = self.courante.export_pdf()
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))
        self.assertIn(b"12 secouristes", pdf)
        self.assertIn(b"14 secouristes", pdf)
        self.assertIn(b"Association d'essai", pdf)
        csv_text = self.courante.export_csv()
        self.assertIn("12 secouristes", csv_text)
        self.assertIn("14 secouristes", csv_text)
        self.assertIn("corrige", csv_text.lower() + "correction")
        audit = sqlite3.connect(self.store.db_path)
        try:
            headers = audit.execute("SELECT COUNT(*) FROM documents_entetes").fetchone()[0]
            exports = audit.execute("SELECT COUNT(*) FROM audit_evenements WHERE action = 'EXPORT'").fetchone()[0]
        finally:
            audit.close()
        self.assertGreaterEqual(headers, 1)
        self.assertGreaterEqual(exports, 2)

    def test_structure_migration_et_trace(self) -> None:
        fiche = self.courante.structure.get()
        self.assertEqual(fiche["nom_officiel"], "Structure locale")
        self.assertEqual(fiche["type_structure"], "AUTRE")
        with self.assertRaises(ValueError):
            self.courante.structure.update({
                "nom_officiel": "Collectivité d'essai",
                "type_structure": "COLLECTIVITE",
                "siren": "123",
                "motif": "SIREN incomplet",
            })
        updated = self.courante.structure.update({
            "nom_officiel": "Collectivité d'essai",
            "nom_court": "Commune",
            "type_structure": "COLLECTIVITE",
            "siren": "123456789",
            "fonction_signataire": "Maire",
            "motif": "Première saisie",
        })
        self.assertEqual(updated["nom_court"], "Commune")
        history = self.courante.structure.historique()
        champs = {row["champ"] for row in history}
        self.assertIn("nom_officiel", champs)
        self.assertIn("siren", champs)
        logo = self.courante.structure.save_logo(b"\x89PNG\r\n\x1a\nfake", "image/png", "Ajout du logo")
        self.assertTrue(logo["logo"])
        self.assertTrue(self.courante.structure.logo_path().is_file())

    def test_migration_structure_depuis_v1(self) -> None:
        from meshop.courante_schema import SCHEMA_V1, apply_migrations, _seed

        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        db_path = Path(folder.name) / "ancienne.sqlite"
        conn = sqlite3.connect(db_path)
        try:
            conn.executescript(SCHEMA_V1)
            _seed(conn, "Dispositif")
            conn.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (1, '2026-12-22T00:00:00+00:00')"
            )
            conn.execute("UPDATE organisations SET nom = 'Ancienne structure' WHERE id = 1")
            conn.commit()
            apply_migrations(conn, "Dispositif")
            conn.commit()
            row = conn.execute(
                "SELECT nom, nom_officiel, nom_court, type_structure FROM organisations WHERE id = 1"
            ).fetchone()
            version = conn.execute("SELECT version FROM schema_migrations WHERE version = 2").fetchone()
        finally:
            conn.close()
            folder.cleanup()
        self.assertEqual(row[0], "Ancienne structure")
        self.assertEqual(row[1], "Ancienne structure")
        self.assertEqual(row[2], "Ancienne structure")
        self.assertEqual(row[3], "AUTRE")
        self.assertIsNotNone(version)

    def test_stock_negatif_refuse(self) -> None:
        article = self.courante.create_article("Eau")
        with self.assertRaises(ValueError):
            self.courante.move_stock({
                "article_id": article["id"],
                "quantite": 1,
                "type_mouvement": "SORTIE",
            })


class HttpCouranteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.port = 18080
        env = os.environ.copy()
        env["MESHOP_DATA"] = cls.tmp.name
        env["MESHOP_WEB"] = str(ROOT / "web")
        env["MESHOP_WEB_USER"] = "meshop"
        env["MESHOP_WEB_PASSWORD"] = "test-password-not-for-prod"
        env["PYTHONPATH"] = str(ROOT / "server")
        cls.env = env
        import subprocess

        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "meshop.app:app", "--host", "127.0.0.1", "--port", str(cls.port)],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        deadline = time.time() + 20
        while time.time() < deadline:
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{cls.port}/login", timeout=1)
                return
            except Exception:
                if cls.proc.poll() is not None:
                    output = cls.proc.stdout.read().decode("utf-8", "replace") if cls.proc.stdout else ""
                    raise RuntimeError(output or "serveur de test arrêté")
                time.sleep(0.2)
        raise RuntimeError("serveur de test injoignable")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.proc.terminate()
        cls.proc.wait(timeout=10)
        cls.tmp.cleanup()

    def opener(self) -> urllib.request.OpenerDirector:
        jar = CookieJar()
        return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    def test_15_16_permissions(self) -> None:
        with self.assertRaises(urllib.error.HTTPError) as denied:
            urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/courante", timeout=5)
        self.assertEqual(denied.exception.code, 401)

        opener = self.opener()
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/login",
            data=json.dumps({"username": "meshop", "password": "test-password-not-for-prod"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
        with opener.open(f"http://127.0.0.1:{self.port}/api/courante", timeout=5) as response:
            self.assertEqual(response.status, 200)
        missing = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/operations/9999")
        with self.assertRaises(urllib.error.HTTPError) as absent:
            opener.open(missing, timeout=5)
        self.assertEqual(absent.exception.code, 400)

        journal = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/journal")
        with opener.open(journal, timeout=5) as response:
            self.assertEqual(response.status, 200)
        teams = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/teams")
        with opener.open(teams, timeout=5) as response:
            self.assertEqual(response.status, 200)
        with self.assertRaises(urllib.error.HTTPError) as structure_denied:
            urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/structure", timeout=5)
        self.assertEqual(structure_denied.exception.code, 401)
        with opener.open(f"http://127.0.0.1:{self.port}/api/structure", timeout=5) as response:
            self.assertEqual(response.status, 200)
        with opener.open(f"http://127.0.0.1:{self.port}/api/courante/export.pdf", timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), "application/pdf")


if __name__ == "__main__":
    unittest.main()
