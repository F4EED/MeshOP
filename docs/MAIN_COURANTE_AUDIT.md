# Audit d’intégration de la main courante opérationnelle

Audit réalisé le 22 décembre 2026 sur le code réellement présent dans le dépôt, sur le schéma de la base du conteneur en cours, et sur l’état Git. Aucune table n’a été modifiée pendant cet audit.

Après cet audit, la page alors nommée **Main courante** a été renommée **Carnet de log**. La table `journal`, la route `/fenetre/journal` et l’API `/api/journal` restent celles de ce carnet.

## Architecture actuelle

MeshOP est un poste de commandement local, livré dans un seul conteneur Docker.

- Langage principal : Python côté serveur, JavaScript sans framework côté navigateur.
- Serveur : FastAPI 0.115.6, servi par uvicorn 0.34.0. Fichier d’entrée : `server/meshop/app.py`.
- Interface : pages HTML statiques dans `web/`, scripts `web/js/`, feuille `web/css/app.css`.
- Routage HTTP : décorateurs FastAPI dans `app.py`. Les pages `/`, `/carte`, `/terrain`, `/fenetre/{name}`, `/login` et `/settings` sont servies par l’application. Les fichiers statiques sont montés ensuite.
- Temps réel : flux Server-Sent Events sur `/api/events`.
- Persistance : classe `Store` dans `server/meshop/store.py`. La base est `meshop.sqlite`. En conteneur, le répertoire de données est `/data`, sur le volume Docker `meshop-data`.
- Configuration hors base : `/data/config.json`, notamment `operation_name`.
- Radio : passerelle Meshtastic TCP, port 4403, dans `meshtastic_tcp.py`.
- Cartographie : archives PMTiles, MapLibre, serveur de fichiers avec requêtes `Range`.
- Version : fichier `VERSION`, valeur `0.2.0`.

Il n’existe pas de couche de services séparée, pas d’ORM, pas de framework frontend, et pas d’outil de test automatisé dans le dépôt.

## Technologies réellement utilisées

| Élément | Constat |
|---|---|
| Python image Docker | 3.11.2, constaté dans le conteneur `meshop-meshop-1` |
| Python hôte | 3.14.3 |
| SQLite FTS5 | Disponible dans le Python du conteneur : option de compilation active, création d’une table virtuelle réussie |
| Dépendances Python | `fastapi==0.115.6`, `uvicorn==0.34.0` uniquement |
| Bibliothèque PDF | Absente |
| Bibliothèque CSV | Bibliothèque standard Python disponible, non utilisée aujourd’hui pour un export |
| Tests | Aucun fichier de test trouvé |
| Moteur de base | SQLite, fichier `meshop.sqlite` |

## État Git

- Tête détachée sur l’étiquette `v0.2.0`, commit `6c39d8b`.
- Aucune modification suivie non validée.
- Fichier non suivi déjà présent : `synoptique Gestcrise Meshcore.drawio`. Ce fichier n’appartient pas au module de main courante et ne doit pas être écrasé.

## Authentification et permissions

L’accès web est un identifiant et un mot de passe partagés, lus depuis l’environnement. Si `MESHOP_WEB_PASSWORD` est vide, l’authentification n’est pas exigée. Sinon, un cookie `meshop_session` httponly est posé après `POST /api/login`. Les sessions sont gardées en mémoire dans un ensemble Python. Elles disparaissent au redémarrage du processus.

Le middleware refuse `/api/` et `/maps/` avec le code 401, et redirige les pages vers `/login`.

Il n’y a pas de table d’utilisateurs, pas de rôles, pas d’auteur nominatif, et pas de contrôle d’accès par opération. Toute personne connectée voit et modifie tout le poste.

L’architecture documentée reporte l’authentification multi-utilisateurs à une version suivante. Remplacer ce mécanisme est hors périmètre de cette intégration. Les nouvelles routes devront au minimum rester derrière le même middleware. Un contrôle nominatif plus fin exige une décision humaine avant d’ajouter des comptes.

## Structure SQLite existante

Constat lu en lecture seule sur `/data/meshop.sqlite` du conteneur en cours.

- `PRAGMA foreign_keys` sur une connexion neuve : `0`. Le code de `Store._connect()` n’active ni les clés étrangères, ni `busy_timeout`, ni le mode WAL.
- `PRAGMA journal_mode` : `delete`.
- `PRAGMA integrity_check` : `ok`.
- `PRAGMA foreign_key_check` : aucune violation, ce qui est attendu puisqu’aucune clé étrangère n’est déclarée.
- Volume Docker : pilote `local`. Ce n’est pas un système de fichiers réseau partagé entre plusieurs machines. Le mode WAL peut être évalué pour ce déploiement, à condition de l’activer sur chaque connexion.

### Tables

| Table | Lignes | Rôle |
|---|---|---|
| `journal` | 182 | Main courante simple, ajout seulement |
| `nodes` | 223 | Nœuds radio entendus |
| `messages` | 90 | Messages courts |
| `teams` | 5 | Équipes d’intervention |
| `team_nodes` | 7 | Balises affectées à une équipe |
| `signalements` | 14 | Signalements géolocalisés |
| `sqlite_sequence` | — | Compteurs AUTOINCREMENT |

Équipes présentes, conservées : `relais`, `Equipe Bravo`, `Equipe  Charlie`, `Equipe Alpha`, `Equipe Echo`. Les identifiants ne commencent pas à 1. Ils ne doivent pas être renumérotés.

### Colonnes

`journal` : `id INTEGER PRIMARY KEY AUTOINCREMENT`, `created_at TEXT NOT NULL`, `kind TEXT NOT NULL`, `message TEXT NOT NULL`.

`nodes` : `node_id TEXT PRIMARY KEY`, `node_num INTEGER`, `short_name TEXT`, `long_name TEXT`, `latitude REAL`, `longitude REAL`, `altitude REAL`, `snr REAL`, `hops INTEGER`, `last_heard TEXT`, `updated_at TEXT NOT NULL`, `source TEXT NOT NULL`.

`messages` : `id INTEGER PRIMARY KEY AUTOINCREMENT`, `created_at TEXT NOT NULL`, `direction TEXT NOT NULL`, `from_id TEXT`, `to_id TEXT`, `text TEXT NOT NULL`.

`teams` : `id INTEGER PRIMARY KEY AUTOINCREMENT`, `name TEXT NOT NULL UNIQUE`, `node_id TEXT UNIQUE`, `status TEXT NOT NULL`, `created_at TEXT NOT NULL`, `updated_at TEXT NOT NULL`, `latitude REAL`, `longitude REAL`.

`team_nodes` : `team_id INTEGER NOT NULL`, `node_id TEXT NOT NULL UNIQUE`, clé primaire `(team_id, node_id)`. Aucune clé étrangère déclarée vers `teams` ou `nodes`.

`signalements` : `id`, `created_at`, `family`, `type`, `gravity`, `callsign`, `latitude`, `longitude`, `from_id`, `radio_id`, `radio_text`, `direction`, `radio_state`, `origin`, puis colonnes ajoutées par `ALTER TABLE` : `waypoint_state`, `active`, `disabled_at`, `disable_reason`, `clear_state`.

### Index, contraintes, triggers

Les seuls index constatés sont les index automatiques des clés primaires et des contraintes `UNIQUE` :

- `sqlite_autoindex_nodes_1` sur `nodes`
- `sqlite_autoindex_teams_1` et `sqlite_autoindex_teams_2` sur `teams`
- `sqlite_autoindex_team_nodes_1` et `sqlite_autoindex_team_nodes_2` sur `team_nodes`

Aucun index secondaire n’est déclaré. Aucune clé étrangère n’est déclarée. Aucun trigger n’est présent. Aucune contrainte `CHECK` n’est présente. Les statuts d’équipe et les états de signalement sont contrôlés dans le code Python.

### Migrations actuelles

Il n’y a pas de table de version de schéma. `Store._init_db()` exécute des `CREATE TABLE IF NOT EXISTS`, puis ajoute des colonnes manquantes après lecture de `PRAGMA table_info`. Ce mécanisme est additif, mais il n’est ni versionné, ni journalisé, ni accompagné d’une sauvegarde.

## Fonctionnalités déjà disponibles

| Domaine | État constaté |
|---|---|
| Opérations | Un seul nom de dispositif dans `config.json`. Pas de table d’opérations, pas de cycle de vie. |
| Missions | Absentes. La feuille de route les cite comme restant à faire. |
| Utilisateurs | Un accès web partagé. Pas d’utilisateurs en base. |
| Équipes | Disponibles : création, statut, composition par balises, position. Statuts : disponible, en route, sur zone, besoin d’aide, intervention. |
| Véhicules et stocks | Absents. Les nœuds radio ne sont pas un référentiel de véhicules. |
| Cartographie | Disponible : carte du poste, carte plein écran, terminal équipe, positions, signalements. |
| Main courante | Disponible sous forme simple. Table `journal`. Routes `GET` et `POST /api/journal`. Saisie d’un texte de 500 caractères au plus, dans le poste et dans la fenêtre `journal`. Colonnes affichées : heure et fait. Pas de numéro, de catégorie, de priorité, de correction, de recherche ni d’export. |
| Journalisation automatique | Le serveur écrit déjà dans `journal` les événements système, d’équipe, de message et de signalement. Types constatés : `system` 68, `team` 50, `signalement` 36, `message` 27, `note` 1. |
| Documents | Absents. |
| Notifications | Flux d’événements vers l’interface. Pas de centre de notifications métier. |
| Signalements | Disponibles, y compris désactivation et waypoints. Ce n’est pas une main courante AASC, mais un événement opérationnel déjà tracé. |

Routes API existantes, à conserver : `/api/status`, `/api/node-settings`, `/api/login`, `/api/nodes`, `/api/teams`, `/api/messages`, `/api/signalements`, `/api/journal`, `/api/config`, `/api/extract`, `/api/events`.

## Composants réutilisables

- `Store` et le verrou `threading.Lock` pour sérialiser les écritures du processus.
- `utc_now()` pour les horodatages UTC.
- Middleware de session existant.
- Table `teams` et `team_nodes` comme référentiel d’équipes. Une nouvelle table d’équipes dupliquerait les cinq équipes actuelles.
- Table `nodes` comme référentiel de balises, pas comme parc de véhicules.
- Table `signalements` comme source d’événements cartographiques.
- Table `journal` comme historique déjà saisi. Elle doit rester lisible.
- Routes et fenêtres existantes : poste, fenêtre détachée, terminal équipe.
- Carte MapLibre déjà intégrée, pour placer un site opérationnel.
- Styles, tableaux, formulaires et fenêtres détachées déjà utilisés par le poste.
- Flux `/api/events` pour rafraîchir l’interface après une saisie.

## Fonctionnalités manquantes

Par rapport au besoin d’une main courante opérationnelle AASC, manquent notamment :

- plusieurs opérations, avec type, statut et cycle de vie ;
- une entrée numérotée par opération, avec date du fait, date de saisie, catégorie, priorité et auteur ;
- des catégories configurables ;
- l’immutabilité d’une entrée validée et la correction par entrée complémentaire ;
- les liens entre événements ;
- les demandes, les missions et les interventions ;
- les sites opérationnels ;
- les communications distinctes des messages radio courts ;
- les moyens matériels et leurs engagements ;
- la logistique et les stocks ;
- les comptages anonymes de population assistée ;
- l’audit des actions sensibles ;
- la recherche, les filtres et l’export ;
- le tableau de bord d’opération ;
- les tests automatisés ;
- un mécanisme de migration versionné.

Les dossiers nominatifs d’assistance et tout stockage médical restent hors de la première version documentée. `docs/DONNEES-PERSONNELLES.md` et `docs/ARCHITECTURE.md` excluent le dossier médical. Ce stockage ne sera pas créé sans décision humaine.

## Risques identifiés

1. **Perte de la main courante actuelle.** Les 182 lignes de `journal` doivent rester en base. Une bascule qui supprimerait cette table détruirait l’historique du dispositif.
2. **Équipes existantes.** Les identifiants 14, 16, 17, 18 et 19, ainsi que les noms déjà saisis, doivent être conservés. Recréer les équipes casserait les affectations de balises.
3. **Routes actuelles.** Le poste, la fenêtre main courante et les écritures automatiques appellent `/api/journal`. Cette route doit continuer à fonctionner.
4. **Authentification faible pour un usage AASC.** Un secret partagé ne permet pas de distinguer les auteurs ni de restreindre une opération. L’intégration peut journaliser l’accès partagé, pas inventer des rôles.
5. **Clés étrangères inactives.** Tant que `PRAGMA foreign_keys` n’est pas activé sur chaque connexion, les nouvelles contraintes ne protègent rien.
6. **Concurrence.** Le verrou Python protège un seul processus. La numérotation doit malgré tout se faire dans une transaction SQLite, pas par un `MAX(numero)+1` isolé.
7. **Migration au démarrage.** Le conteneur en cours utilise la base de production locale. Toute migration doit d’abord être essayée sur une copie, après sauvegarde vérifiée.
8. **Tête Git détachée.** Le travail se fait sur `v0.2.0`, pas sur une branche. Aucun commit ne sera créé sans demande.
9. **Périmètre trop large d’un seul coup.** Véhicules, stocks, populations et bilan PDF touchent des domaines absents. Les livrer comme des écrans vides présenterait une fonctionnalité non intégrée.
10. **Données personnelles.** Une main courante plus riche peut recevoir des noms ou des éléments de santé si la saisie n’est pas cadrée. La politique actuelle l’interdit.

## Stratégie d’intégration

Le module reste dans MeshOP. Il n’y a pas de seconde application, pas de second moteur de base, et pas de seconde administration.

1. Introduire une table `schema_migrations` et des migrations additives, sans supprimer les tables actuelles.
2. Créer une opération courante à partir de `config.operation_name`, sans effacer la configuration existante.
3. Conserver `journal` et `/api/journal`. Recopier l’historique existant vers la nouvelle main courante, sans supprimer les lignes d’origine. Les nouvelles notes continuent d’alimenter l’ancienne route, et sont aussi enregistrées comme entrées numérotées.
4. Réutiliser `teams` pour l’affectation d’une mission. Ne pas recréer le référentiel d’équipes.
5. Ajouter les tables du journal opérationnel, des demandes, des missions, des interventions, des sites, des communications et de l’audit.
6. Étendre l’écran et la fenêtre **Main courante** déjà présents. Les nouvelles vues restent dans la même interface.
7. Placer les sites sur la carte existante lorsque des coordonnées sont saisies.
8. Garder le contrôle d’accès actuel : session web obligatoire lorsque le mot de passe est configuré. Refuser une relation entre deux opérations. Le contrôle nominatif par rôle reste une décision ouverte.
9. Ne pas créer de dossier médical ni de dossier nominatif d’assistance dans cette étape.
10. Ajouter les moyens, la logistique et les comptages anonymes seulement lorsqu’ils peuvent être persistés, exposés et testés. Ils ne seront pas simulés.

La numérotation d’une entrée se fera dans une transaction, avec une ligne de compteur par opération, ou par insertion sous verrou et contrainte `UNIQUE(operation_id, numero)`.

Une entrée validée ne sera pas mise à jour. Une correction créera une nouvelle entrée liée par `CORRECTION_DE`. La suppression ordinaire sera refusée.

## Migrations envisagées

Toutes additives.

- `schema_migrations` : version appliquée et date.
- `operations` : opération courante initialisée depuis le nom déjà configuré.
- `main_courante_categories` : catégories initiales, configurables ensuite en base.
- `main_courante_compteurs` : dernier numéro attribué par opération.
- `main_courante_entrees` : journal numéroté. Colonne éventuelle `journal_id` pour relier une ligne recopiée depuis `journal`, sans modifier `journal`.
- `main_courante_liens` : liens entre entrées d’une même opération.
- `demandes`, `missions`, `interventions`.
- `sites`, `communications`, `audit_evenements`.
- Tables ultérieures, seulement après le cœur du journal : `moyens`, `moyen_engagements`, stocks, comptages anonymes.

Avant application sur `/data/meshop.sqlite` :

1. Copier la base hors du volume.
2. Vérifier que la copie s’ouvre et que `PRAGMA integrity_check` répond `ok`.
3. Appliquer la migration sur la copie.
4. Contrôler le nombre de lignes de `journal`, `teams`, `team_nodes`, `signalements`, `messages` et `nodes`.
5. Exécuter `PRAGMA foreign_key_check` et `PRAGMA integrity_check`.
6. Seulement ensuite, laisser le démarrage de l’application migrer la base du volume, après une nouvelle sauvegarde de cette base.

Le retour arrière réaliste est la restauration de la sauvegarde. Les migrations ne supprimeront aucune table existante.

## Fichiers susceptibles d’être modifiés

- `server/meshop/store.py` : connexion SQLite, appel des migrations, conservation de `journal`.
- `server/meshop/app.py` : nouvelles routes, sans retirer les routes actuelles.
- Nouveau module serveur pour le métier de main courante, appelé par `app.py`.
- `web/index.html`, `web/js/console.js`, `web/js/fenetre.js`, `web/js/cop.js`, `web/css/app.css` : extension de la main courante existante.
- `web/js/map-view.js`, `web/js/carte.js`, `web/js/terrain.js` : affichage des sites, seulement si les sites sont réellement enregistrés.
- `docs/README.md`, `README.md`, `CHANGELOG.md`, `docs/ARCHITECTURE.md`, `docs/EMPLOI.md`, `docs/ROADMAP.md` : mise à jour lorsque le comportement livré change.
- Nouveaux documents : `docs/MAIN_COURANTE_ARCHITECTURE.md`, `docs/MAIN_COURANTE_UTILISATION.md`, `docs/MAIN_COURANTE_TESTS.md`.
- Nouveaux tests, sur une base temporaire, hors du volume Docker.

## Décisions qui restent ouvertes

- Comptes nominatifs, rôles et accès limité à une opération : absents du projet, et l’architecture actuelle les reporte. Leur ajout changerait l’authentification.
- Dossiers nominatifs d’assistance et données de santé : exclus par la documentation actuelle.
- Export PDF : aucune bibliothèque PDF n’est installée. L’export CSV peut être fait sans nouvelle dépendance. L’ajout d’une bibliothèque PDF demande une décision si le CSV ne suffit pas.
- Activation de WAL : le volume constaté est local, donc le risque de système de fichiers réseau n’est pas celui de ce Docker Desktop. L’activation devra quand même être faite connexion par connexion, et vérifiée.

## Points non vérifiés

- Le contenu exact de `/data/config.json` du volume n’a pas été relu pendant cet audit, pour ne pas exposer de configuration locale. Le nom d’opération utilisé par l’interface n’est donc **NON VÉRIFIÉ** ici.
- Le comportement de WAL sur ce volume Windows, après activation, est **NON VÉRIFIÉ**.
- L’absence de second processus écrivant dans la même base, en dehors du conteneur, est **NON VÉRIFIÉ**.
- La présence d’archives cartographiques nommées SEM et test1 dans le volume est **NON VÉRIFIÉ** pendant cet audit. Elles ne doivent pas être supprimées.
