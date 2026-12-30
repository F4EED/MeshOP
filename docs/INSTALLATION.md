# Installation

Cette procédure décrit le déploiement du poste PC, le branchement de la passerelle Elecrow ThinkNode M7, et le branchement USB d’un nœud Meshtastic à la place de cette passerelle.

## Machine cible

- Un portable ou un PC fixe, Windows, Linux ou macOS.
- Un navigateur récent.
- Docker, avec Docker Compose.
- De l’espace disque pour les cartes : quelques dizaines de mégaoctets pour le fond France léger, davantage pour une zone détaillée.
- Un Elecrow ThinkNode M7, version Meshtastic, joignable en Ethernet sur le réseau local. Un nœud Meshtastic branché en USB peut le remplacer si le port série est visible par le conteneur.

Docker Desktop sous Windows demande en général WSL2. Le logiciel lui-même reste une application web locale.

## Premier démarrage

1. Installer Docker.
2. Cloner [F4EED/MeshOP](https://github.com/F4EED/MeshOP), puis se placer dans le dépôt.
3. Pour un déploiement figé, se placer sur l’étiquette de version, aujourd’hui `git checkout v0.3.0`. Le numéro courant est dans le fichier `VERSION`.
4. Créer le fichier local `.env` s’il n’existe pas, puis lancer le conteneur. `.env` n’est pas dans le clone Git. Sans ce fichier, Docker Compose s’arrête.
5. Sur le PC, lancer `scripts/nom-local.ps1`, puis ouvrir `http://meshop.local` et se connecter avec le compte de `mdp.md`. Ce script annonce le nom `meshop.local` sur le réseau local et le relance à l’ouverture de session. L’accès de secours reste `http://127.0.0.1:8765`. Sous Windows, si `http://localhost:8765` affiche une connexion réinitialisée, garder `127.0.0.1` : WSL peut occuper `localhost` en IPv6 alors que MeshOP répond en IPv4. Depuis un autre appareil du même réseau local, ouvrir `http://meshop.local`, ou `http://ADRESSE-IP-DU-PC` si le nom n’est pas résolu. Le réseau doit être privé, et le pare-feu du PC doit autoriser les ports TCP 80 et 8765, ainsi que le port UDP 5353, en entrée.
6. Vérifier que le fond France léger s’affiche, et que la barre d’état indique `MeshOP 0.3.0`.
7. Brancher le ThinkNode M7 et noter son adresse IP.
8. Saisir cette adresse dans la fenêtre Passerelle, laisser **Ethernet / TCP**, puis connecter le nœud. Un nœud Meshtastic en USB se branche à la place, selon la section USB ci-dessous.

Sur un PC à un écran, le poste garde la carte et le suivi dans la même fenêtre. Sur deux écrans, le bouton **Deux écrans** ouvre la carte en grand ; situation, équipes, activations, main courante, messages, carnet de log, passerelle et fonds s’ouvrent ensuite dans des fenêtres séparées. La bannière du poste indique **Mode normal** ou **Mode équipes**. Le bouton **Mode nuit** de la bannière passe le poste en affichage sombre ; le même bouton revient au mode jour. Ce choix suit les autres fenêtres MeshOP du même navigateur. Le sélecteur **Équipes constituées** / **Tous les nœuds** est disponible sur le poste et sur la carte. Dans la situation, la case **Cacher les nœuds à l’état périmé** retire ces nœuds, ou ces équipes, de la liste, sans les retirer de la carte. En mode équipes, la situation permet d’afficher ou de masquer chaque équipe sur la carte. Au premier affichage, le mode normal montre tous les nœuds, tant que le mode équipes n’a pas été choisi. Le survol de la carte affiche la position du curseur en bas à gauche. La fenêtre Équipes permet d’affecter une ou plusieurs balises à une équipe, de chercher une balise par nom court ou nom long, et de ne lister que les nœuds visibles sur la carte. Un clic droit sur la carte, la situation ou la liste des équipes ouvre la création d’une équipe ou la modification d’une équipe existante. Le survol d’une équipe affiche sa composition pendant 4 secondes. Une création faite par clic droit sur la carte enregistre la position lue sous le curseur. Sous 1100 pixels de large, la carte passe au-dessus de la situation, des messages et du carnet de log. Un toucher sur une équipe affiche sa composition pendant 4 secondes. Dans la fenêtre Fonds, le bouton **Valider l'archive** fixe le fond à utiliser et ferme la fenêtre de choix. Le poste reste ouvert. Hors de cette archive, la carte garde le fond France léger au lieu d’un fond gris. La fenêtre **Structure** renseigne la fiche de l’organisation qui tient le poste. **Export PDF** de la main courante reprend cet en-tête. Un clic droit sur la carte ouvre **Nouveau signalement** et enregistre la position du clic. Le même signalement apparaît sur le poste, sur la carte plein écran et sur le terminal équipe, `http://meshop.local/terrain`. Sur le mesh, chaque signalement part comme waypoint Meshtastic, avec le texte `SIG` sur le canal. Dans la fenêtre Signalements, **Envoyer tous les waypoints** renvoie les waypoints des signalements actifs sur le canal MeshOP, et la suppression des signalements désactivés. Un signalement faux ou obsolète se désactive dans cette fenêtre, ou par clic droit sur le waypoint de la carte : il quitte les cartes, et la suppression part sur le canal MeshOP.

Le clone contient `.env.example`, pas `.env`. Sous Windows :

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

Si `.env` existe déjà, ne pas le remplacer. Un mot de passe vide désactive la connexion au poste. Ne pas enregistrer le fichier sous le nom `.env.txt`. Ces secrets restent hors de l’image. La variable `MESHOP_GATEWAY_HOST` peut préremplir l’adresse IP du M7. Noter les identifiants dans le fichier local `mdp.md`.

Le conteneur unique embarque l’interface web et le broker MQTT privé. Il publie l’interface sur les ports 80 et 8765, et le broker sur le port 1884. Le détail est dans [port.md](../port.md). Le volume Docker `meshop-data` conserve la configuration, le carnet de log, les nœuds et les zones extraites.

## Volume de données

Le volume conserve :

- les archives PMTiles préparées ;
- la configuration, y compris la liaison radio choisie : Ethernet ou USB ;
- le carnet de log, les messages, les signalements et les positions du dispositif ;
- la fiche de la structure, son logo et l’historique de ses modifications ;
- la base SQLite, y compris les mains courantes et les en-têtes d’export.

Arrêter ou mettre à jour le conteneur ne supprime pas ce volume.

## Mise à jour

Sur une machine où MeshOP tourne déjà, rester dans le dépôt cloné. Récupérer les étiquettes publiées, se placer sur la version voulue, puis reconstruire le conteneur.

```bash
cd MeshOP
git fetch origin --tags
git checkout v0.3.0
```

Si Docker indique que `.env` est introuvable, le clone n’a que `.env.example`. Sous Windows :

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

Ces commandes demandent Internet pour télécharger la version et reconstruire l’image. Le fichier local `.env` n’est pas dans le dépôt : un clone neuf ne le contient pas. S’il est déjà sur la machine, ne pas le remplacer. Le volume `meshop-data` conserve la configuration, les équipes, les activations, les mains courantes et les cartes. Ne pas utiliser `docker compose down -v`.

Après le redémarrage, ouvrir `http://meshop.local` et vérifier que la barre d’état indique `MeshOP 0.3.0`. Reconnecter la passerelle si le poste l’indique.

Si le nœud est branché en USB, relancer avec le fichier USB :

```bash
docker compose -f docker-compose.yml -f docker-compose.usb.yml up -d --build
```

## Passerelle Elecrow ThinkNode M7

Le M7 retenu est la version Meshtastic : ESP32-S3, LR1110, Ethernet 100 Mb/s, PoE IEEE 802.3af en option. La version LoRaWAN du même boîtier ne parle pas ce protocole.

Avant toute mise sous tension, brancher les deux antennes, LoRa et WLAN/BT. Un module LoRa alimenté sans antenne peut être endommagé.

Branchement prévu :

1. Alimenter le M7 en USB-C 5 V, ou par un injecteur PoE 802.3af. Un injecteur passif ne convient pas.
2. Relier le port RJ45 au même réseau local que le PC.
3. Vérifier que le voyant LINK est allumé.
4. Lire l’adresse IP dans le routeur, ou résoudre `meshtastic.local` sur ce réseau. Une réservation DHCP évite que l’adresse change après un redémarrage.
5. Dans MeshOP, saisir cette adresse et le port `4403`, puis connecter.
6. Ouvrir **Paramétrer le nœud Meshtastic** pour relire et modifier l'identité, la radio, le canal principal, le réseau et MQTT. La page liste tous les canaux présents sur le M7. Choisir le canal des waypoints et des positions, puis **Enregistrer le canal MeshOP**. Ce choix ne réécrit pas le nœud et ne le redémarre pas. Sans autre choix, MeshOP utilise `MeshOP-sign`. Ce canal doit déjà exister sur le M7 et sur les balises qui doivent recevoir les waypoints.

Le firmware Meshtastic expose l’API téléphone en TCP sur le port 4403. Un seul client peut être connecté à la fois. L’application Meshtastic du téléphone doit donc être déconnectée du M7 pendant que MeshOP tient la liaison.

Le conteneur Docker Desktop sous Windows joint cette adresse du réseau local. Tant que l’Ethernet fonctionne, c’est le branchement à utiliser.

## Nœud Meshtastic en USB

Un nœud Meshtastic peut être joint en USB à la place de la passerelle Ethernet. La trame est la même API téléphone, à 115200 bauds. Un seul client tient la liaison : déconnecter l’application Meshtastic du téléphone ou du PC avant de connecter MeshOP.

1. Brancher le nœud, antennes montées.
2. Rendre le port série visible par le conteneur. Sur Linux, joindre le fichier `docker-compose.usb.yml`. Le périphérique indiqué doit exister, sinon Docker refuse le démarrage. Par défaut, ce fichier mappe `/dev/ttyUSB0`. La variable `MESHOP_USB_DEVICE` permet de viser `/dev/ttyACM0`.

```bash
docker compose -f docker-compose.yml -f docker-compose.usb.yml up -d --build
```

```bash
MESHOP_USB_DEVICE=/dev/ttyACM0 docker compose -f docker-compose.yml -f docker-compose.usb.yml up -d
```

3. Dans la fenêtre **Passerelle**, choisir **USB**, indiquer le port, puis **Connecter le nœud**. Le port peut être choisi dans la liste, ou saisi s’il n’apparaît pas encore, par exemple `/dev/ttyUSB0`.

Sous Windows, Docker Desktop ne transmet pas toujours un port COM au conteneur. Dans ce cas, garder le ThinkNode M7 en Ethernet. L’USB reste utilisable seulement si le port apparaît dans le conteneur, par exemple `/dev/ttyUSB0`. Le fichier `docker-compose.yml` seul, sans le fichier USB, reste le démarrage prévu pour l’Ethernet.

Pour un dispositif, le nœud passerelle et les balises doivent partager un canal privé et une clé propre, région adaptée au pays d’emploi. Un nœud resté sur un canal public remonte le trafic communautaire, pas seulement les équipes du dispositif.

## Réseau local

Le poste écoute sur la machine du PC. Le nom `http://meshop.local` est le nom d’usage sur ce PC et sur le réseau local, tant que l’annonce mDNS tourne. MeshOP n’est pas un service exposé sur Internet dans cette version.

## Préparer les cartes avant le terrain

1. Démarrer MeshOP avec Internet.
2. Vérifier le fond France léger.
3. Cadrer la zone du dispositif et lancer l’extraction.
4. Attendre la fin, choisir l’archive préparée, puis la valider. La fenêtre de choix se ferme, le poste reste ouvert, et le fond choisi reste en place.
5. Couper Internet et rouvrir la carte. Le fond préparé doit rester disponible.

Le détail est dans [CARTOGRAPHIE.md](CARTOGRAPHIE.md).

## Vérifications avant un exercice

- La carte France s’affiche sans Internet.
- La zone du dispositif s’affiche au zoom utile.
- Le nœud passerelle, M7 en Ethernet ou nœud USB, est vu par le poste, avec son firmware.
- Une position de test apparaît avec une heure et une fraîcheur.
- Un message court part du PC vers le mesh.
- Un signalement lancé par clic droit apparaît sur la carte, avec la position du clic.
- Le carnet de log enregistre l’essai.
- Un redémarrage du conteneur retrouve le dispositif et les cartes.
