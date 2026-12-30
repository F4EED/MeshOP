# MeshOP

MeshOP est un poste de commandement open source pour la gestion d’événement, de DPS et de crise. Il sert aux citoyens, aux associations agréées de sécurité civile, aux collectivités territoriales et aux autres structures de secours.

Le logiciel reste utilisable quand le réseau mobile sature ou disparaît. Les positions et les messages courts circulent alors par un réseau radio maillé. Le poste PC fonctionne en local, dans un navigateur.

**État actuel : version 0.3.0.** Le conteneur ouvre la carte, les activations, leur main courante, le carnet de log, les équipes d’intervention, les signalements, et se branche sur une passerelle Elecrow ThinkNode M7 en Ethernet. Un nœud Meshtastic peut aussi être joint en USB, à la place de cette passerelle. Le bouton **Mode nuit** assombrit le poste. Dans la situation, la case **Cacher les nœuds à l’état périmé** retire ces nœuds de la liste. Le bouton **Main courante** ouvre la chronologie de l’opération courante. Les messages Mesh et les signalements, entrants ou sortants, l’alimentent automatiquement. Le bouton **Structure** ouvre la fiche de la structure gestionnaire. Une correction de main courante ajoute une nouvelle ligne et laisse l’originale visible. La chronologie s’exporte en CSV et en PDF, avec l’en-tête de la structure. Le numéro de version est dans le fichier `VERSION` et s’affiche dans la barre d’état du poste.

## Copies d’écran

Ces copies montrent le poste local ouvert dans le navigateur, sur le dispositif d’essai en cours.

![Connexion au poste](docs/captures/meshop-connexion.png)

Connexion au poste de commandement local.

![Poste de commandement](docs/captures/meshop-poste.png)

Poste : carte, barre d’outils et situation des équipes.

![Carte plein écran](docs/captures/meshop-carte.png)

Carte plein écran, avec les équipes et les relais du dispositif.

![Situation, messages et main courante](docs/captures/meshop-situation.png)

Suivi du poste : équipes, messages Mesh et main courante.

![Équipes d’intervention](docs/captures/meshop-equipes.png)

Fenêtre Équipes : constitution, balises et statut.

![Signalements](docs/captures/meshop-signalements.png)

Fenêtre Signalements : faits posés, position et état radio.

![Messages](docs/captures/meshop-messages.png)

Fenêtre Messages : trafic Mesh entrant et sortant.

![Activations](docs/captures/meshop-activations.png)

Fenêtre Activations : DPS, activation ou exercice, avec sa main courante.

![Main courante](docs/captures/meshop-main-courante.png)

Fenêtre Main courante : chronologie numérotée de l’opération courante.

![Carnet de log](docs/captures/meshop-carnet-de-log.png)

Fenêtre Carnet de log : journal technique du poste.

![Terminal équipe](docs/captures/meshop-terminal-equipe.png)

Terminal équipe, ouvert dans le navigateur du réseau local.

## À quoi ça sert

Un chef de dispositif a besoin de savoir où sont les équipes, qui est disponible, où se trouvent le PC, le poste de secours et le PMA, et ce qui s’est passé. Les outils métier habituels couvrent ce besoin tant que le téléphone a du réseau. MeshOP prend le relais sur le transport et sur la situation partagée lorsque ce réseau manque.

Le mesh LoRa porte des positions, des statuts, des alertes et des messages brefs. La voix reste sur la radio. Un bilan patient, une photo ou une conversation longue ne passent pas par ce canal.

## Public visé

| Public | Usage attendu |
|---|---|
| Citoyens et équipes de voisinage | Poser un petit dispositif avec du matériel prêté, en suivant une fiche courte |
| AASC | Préparer un DPS, nommer les équipes, suivre le terrain, tenir le carnet de log |
| Collectivités | Ouvrir une cellule locale, garder les données sur place, rejouer l’exercice |
| Autres structures de secours | Ajouter une source de positions quand le réseau habituel tombe |

Le vocabulaire de l’interface est celui du secours : équipe, disponible, sur zone, besoin d’aide, intervention, activation, main courante, carnet de log.

## Principes

- Le poste PC est une application web locale, livrée dans un conteneur Docker unique.
- Les cartes et les données d’événement vivent dans un volume, à côté de l’image.
- Un fond France léger est disponible hors ligne dès le premier démarrage.
- Le détail cartographique se prépare quand Internet est disponible, au format PMTiles.
- La passerelle radio par défaut est un Elecrow ThinkNode M7 Meshtastic, joint en RJ45. Un nœud Meshtastic branché en USB peut tenir ce rôle à la place.
- Meshtastic est le premier transport. MeshCore vient ensuite. APRS et LoRa APRS restent optionnels et soumis à la licence radioamateur pour l’émission.
- Le réseau d’un dispositif est privé : canal dédié et clé propre.
- La première version suit des moyens et des événements. Elle ne contient pas de dossier médical.
- Le téléphone déjà présent joue le rôle de terminal terrain.

## Ce que le projet n’est pas

MeshOP reprend une chaîne fonctionnelle déjà visible ailleurs : terminal terrain, transport mesh, superviseur. Il ne reproduit pas un matériel propriétaire, ni un vocabulaire de théâtre d’opérations. La valeur du projet est la mise en œuvre simple, le fonctionnement hors Internet, et le métier du secours.

## Documentation

| Document | Contenu |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | Conteneur, volumes, couches logicielles, flux |
| [Installation](docs/INSTALLATION.md) | Déploiement du poste PC, branchement du M7 en Ethernet, et branchement USB d’un nœud Meshtastic |
| [Ports](port.md) | Ports de l’interface, du broker et de la passerelle |
| Identifiants | Fichier local `mdp.md`, créé sur la machine du poste |
| [Cartographie](docs/CARTOGRAPHIE.md) | Fond France, PMTiles, préparation de zone |
| [Radio](docs/RADIO.md) | Meshtastic, MeshCore, APRS, cadre réglementaire |
| [Emploi](docs/EMPLOI.md) | Scénarios citoyen, AASC et collectivité |
| [Structure](docs/STRUCTURE.md) | Fiche de la structure gestionnaire |
| [Main courante](docs/MAIN_COURANTE_UTILISATION.md) | Activations, corrections, exports CSV et PDF |
| [Kit](docs/KIT.md) | Matériel et préparation avant le terrain |
| [Données personnelles](docs/DONNEES-PERSONNELLES.md) | Géolocalisation, conservation, responsabilités |
| [Licences](docs/LICENCES.md) | MIT du projet, et licences des briques voisines |
| [Feuille de route](docs/ROADMAP.md) | Ordre de réalisation |
| [Publication GitHub](docs/GITHUB.md) | Dépôt public, licence et règles de publication |
| [Contribuer](CONTRIBUTING.md) | Comment proposer une modification |
| [Sécurité](SECURITY.md) | Signalement d’une vulnérabilité |
| [Conduite](CODE_OF_CONDUCT.md) | Règles de la communauté |
| [Journal](CHANGELOG.md) | Historique des étapes |

## Démarrage

Dépôt : [https://github.com/F4EED/MeshOP](https://github.com/F4EED/MeshOP).

```bash
git clone https://github.com/F4EED/MeshOP.git
cd MeshOP
git checkout v0.3.0
```

Le clone contient `.env.example`, pas `.env`. Docker Compose s’arrête si `.env` manque. Sous Windows, dans le dossier MeshOP :

```powershell
Copy-Item .env.example .env
notepad .env
```

Dans le Bloc-notes, renseigner les deux lignes vides, puis enregistrer :

```
MESHOP_WEB_PASSWORD=un-mot-de-passe-du-poste
MESHOP_MQTT_PASSWORD=un-mot-de-passe-mqtt
```

Puis :

```powershell
Get-Item -Force .env
docker compose up -d --build
```

Sous Linux ou macOS :

```bash
cp .env.example .env
docker compose up -d --build
```

Si `.env` existe déjà, ne pas le remplacer. Ne pas enregistrer le fichier sous le nom `.env.txt`. Un mot de passe vide désactive la connexion au poste. Noter ensuite ces identifiants dans le fichier local `mdp.md`.

Puis ouverture de [http://meshop.local](http://meshop.local). Sur le PC, lancer une fois `scripts/nom-local.ps1` pour annoncer ce nom sur le réseau local. L’accès de secours reste [http://127.0.0.1:8765](http://127.0.0.1:8765). Sous Windows, `localhost` peut être pris par WSL en IPv6 et Firefox affiche alors une connexion réinitialisée. Depuis un autre PC, une tablette ou un téléphone du même réseau local, l’adresse est `http://meshop.local`, ou `http://ADRESSE-IP-DU-PC` si le nom n’est pas résolu. Le pare-feu du PC doit autoriser les ports 80 et 8765 sur le réseau privé. Les ports sont listés dans [port.md](port.md). Les identifiants de cette machine sont dans `mdp.md`. La procédure détaillée est dans [docs/INSTALLATION.md](docs/INSTALLATION.md). L’interface s’adapte à la largeur de l’écran. Dans la fenêtre **Fonds**, **Valider l'archive** fixe le fond à utiliser et ferme la fenêtre de choix. Le poste reste ouvert. Hors de cette archive, le fond France léger reste affiché.

## Mise à jour

Sur une autre machine où MeshOP est déjà installé, se placer dans le dépôt cloné, récupérer la version publiée, puis reconstruire le conteneur. Le volume Docker `meshop-data`, le fichier local `.env` et les cartes déjà préparées restent en place. Ne pas lancer `docker compose down -v` : cette commande supprimerait le volume.

```bash
cd MeshOP
git fetch origin --tags
git checkout v0.3.0
```

Le clone contient `.env.example`. Il ne contient pas `.env`. Si ce fichier manque, Docker répond que `.env` est introuvable. Sous Windows, dans le dossier MeshOP :

```powershell
Copy-Item .env.example .env
notepad .env
```

Renseigner `MESHOP_WEB_PASSWORD` et `MESHOP_MQTT_PASSWORD`, enregistrer, puis :

```powershell
Get-Item -Force .env
docker compose up -d --build
```

Sous Linux ou macOS :

```bash
cp .env.example .env
docker compose up -d --build
```

Si `.env` est déjà présent, ne pas le remplacer.

Internet est nécessaire pour `git fetch` et pour reconstruire l’image. Ensuite, rouvrir [http://meshop.local](http://meshop.local) et vérifier que la barre d’état indique `MeshOP 0.3.0`. Les identifiants de cette machine sont dans son `mdp.md`. Si le poste utilise un nœud Meshtastic en USB, relancer avec les deux fichiers Compose :

```bash
docker compose -f docker-compose.yml -f docker-compose.usb.yml up -d --build
```

La procédure détaillée est dans [docs/INSTALLATION.md](docs/INSTALLATION.md).

Dans l’interface, ouvrir la fenêtre **Passerelle**, laisser la liaison **Ethernet / TCP**, indiquer l’adresse IP du ThinkNode M7, puis **Connecter le nœud**. Le boîtier doit être la version Meshtastic, antennes branchées, RJ45 sur le même réseau que le PC. Pour un nœud Meshtastic branché en USB, choisir la liaison **USB** et le port série visible par le conteneur. Le bouton **Mode nuit** de la bannière passe le poste en affichage sombre ; le même bouton revient au mode jour. Dans la situation des nœuds, la case **Cacher les nœuds à l’état périmé** retire ces lignes de la liste, sans les retirer de la carte. Le bouton **Deux écrans** place la carte en grand ; les autres fonctions s’ouvrent dans des fenêtres séparées. La page **Paramétrer le nœud Meshtastic** liste les canaux présents sur le nœud. Le canal des waypoints et des positions se choisit là ; par défaut, MeshOP utilise `MeshOP-sign`.

Un clic droit sur la carte du poste, de la fenêtre carte ou du terminal équipe ouvre **Nouveau signalement**. La position enregistrée est celle du clic. Un clic droit sur un waypoint déjà posé ouvre **Désactiver**, avec le motif faux, obsolète ou autre. Le signalement est stocké en base, posé sur ces cartes, et envoyé sur le mesh Meshtastic comme waypoint à la même position, avec le texte `SIG`, sur le canal MeshOP choisi. Le **Terminal équipe** s’ouvre depuis le poste, à `http://meshop.local/terrain`, sur le même réseau local. La fenêtre **Signalements** liste les faits déjà posés. Un signalement faux ou obsolète s’y désactive avec **Désactiver** : il quitte les cartes, et MeshOP renvoie le même waypoint, déverrouillé, avec `expire` à 1, plus le texte `SIGDEL`, sur le canal MeshOP, pour que les clients retirent le point. Cette suppression est répétée quelques secondes plus tard. Si le waypoint d’origine réapparaît ensuite sur le mesh, MeshOP renvoie la suppression. **Envoyer tous les waypoints** renvoie les waypoints des signalements actifs sur ce canal, et la suppression des signalements désactivés.

La fenêtre **Équipes** sert à constituer une équipe, lui affecter une ou plusieurs balises déjà entendues, et changer son statut. Une balise n’appartient qu’à une équipe. Les balises se cherchent par nom court ou nom long. La case **Uniquement les nœuds visibles sur la carte** limite la liste aux nœuds dont la position est dans le cadre actuel de la carte. Une équipe déjà constituée peut recevoir d’autres balises, ou en perdre une. Sur la carte et dans la situation, le sélecteur **Équipes constituées** / **Tous les nœuds** limite l’affichage aux équipes du dispositif, ou montre l’ensemble des nœuds reçus. En mode équipes, le bouton **Affichée** / **Masquée** devant chaque équipe de la situation permet de la montrer ou de la retirer de la carte. Sur la carte, une équipe est marquée par un pointeur, avec son nom à côté. Le survol d’une équipe, sur la carte ou dans la situation, affiche sa composition dans une infobulle pendant 4 secondes. Un clic droit sur la carte, sur une ligne de situation ou sur une équipe de la liste ouvre **Nouvelle équipe** ou **Modifier une équipe**. Lors d’une création par clic droit sur la carte, la position lue sous le curseur est enregistrée comme position de l’équipe. Tant qu’aucune balise de l’équipe n’a de position, le pointeur de l’équipe reste à cet endroit. La fenêtre principale affiche **Mode normal** lorsque tous les nœuds sont visibles, et **Mode équipes** lorsque seules les équipes constituées le sont. Sans réglage enregistré, le poste démarre en mode normal. En bas à gauche de la carte, le survol affiche la position du curseur en DMS, degrés décimaux, UTM, locator Maidenhead et DFCI. Ce calcul est local et ne demande pas Internet.

## Licence

Le code et la documentation de MeshOP sont publiés sous licence [MIT](LICENSE).

Les fonds cartographiques OpenStreetMap restent soumis à l’ODbL, avec attribution. Les firmwares Meshtastic et MeshCore conservent leurs licences propres. Le détail est dans [docs/LICENCES.md](docs/LICENCES.md).

## Avertissement

MeshOP est un outil d’aide à la coordination. Il ne remplace pas les numéros d’urgence, ni la chaîne officielle de secours, ni la radio vocale. Toute émission radio doit respecter la réglementation applicable en France.
