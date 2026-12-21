# Installation

Cette procédure décrit le déploiement du poste PC et le branchement de la passerelle Elecrow ThinkNode M7.

## Machine cible

- Un portable ou un PC fixe, Windows, Linux ou macOS.
- Un navigateur récent.
- Docker, avec Docker Compose.
- De l’espace disque pour les cartes : quelques dizaines de mégaoctets pour le fond France léger, davantage pour une zone détaillée.
- Un Elecrow ThinkNode M7, version Meshtastic, joignable en Ethernet sur le réseau local.

Docker Desktop sous Windows demande en général WSL2. Le logiciel lui-même reste une application web locale.

## Premier démarrage

1. Installer Docker.
2. Cloner [F4EED/MeshOP](https://github.com/F4EED/MeshOP), puis se placer dans le dépôt.
3. Lancer le conteneur.
4. Ouvrir `http://localhost:8765` et se connecter avec le compte de `mdp.md`.
5. Vérifier que le fond France léger s’affiche.
6. Brancher le ThinkNode M7 et noter son adresse IP.
7. Saisir cette adresse dans la fenêtre Passerelle, puis connecter le M7.

Sur un PC à un écran, le poste garde la carte et le suivi dans la même fenêtre. Sur deux écrans, le bouton **Deux écrans** ouvre la carte en grand ; situation, messages, main courante, passerelle et fonds s’ouvrent ensuite dans des fenêtres séparées.

```bash
docker compose up -d --build
```

Le conteneur unique embarque l’interface web et le broker MQTT privé. Il publie l’interface sur le port 8765 et le broker sur le port 1884. Le détail est dans [port.md](../port.md). Le volume Docker `meshop-data` conserve la configuration, la main courante, les nœuds et les zones extraites.

Copier `.env.example` vers `.env` avant le premier démarrage, puis renseigner les mots de passe. Ces secrets restent hors de l’image. La variable `MESHOP_GATEWAY_HOST` peut préremplir l’adresse IP du M7.

## Volume de données

Le volume conserve :

- les archives PMTiles préparées ;
- la configuration ;
- la main courante, les messages et les positions du dispositif.

Arrêter ou mettre à jour le conteneur ne supprime pas ce volume.

## Passerelle Elecrow ThinkNode M7

Le M7 retenu est la version Meshtastic : ESP32-S3, LR1110, Ethernet 100 Mb/s, PoE IEEE 802.3af en option. La version LoRaWAN du même boîtier ne parle pas ce protocole.

Avant toute mise sous tension, brancher les deux antennes, LoRa et WLAN/BT. Un module LoRa alimenté sans antenne peut être endommagé.

Branchement prévu :

1. Alimenter le M7 en USB-C 5 V, ou par un injecteur PoE 802.3af. Un injecteur passif ne convient pas.
2. Relier le port RJ45 au même réseau local que le PC.
3. Vérifier que le voyant LINK est allumé.
4. Lire l’adresse IP dans le routeur, ou résoudre `meshtastic.local` sur ce réseau. Une réservation DHCP évite que l’adresse change après un redémarrage.
5. Dans MeshOP, saisir cette adresse et le port `4403`, puis connecter.
6. Ouvrir **Paramétrer le nœud Meshtastic** pour relire et modifier l'identité, la radio, le canal, le réseau et MQTT.

Le firmware Meshtastic expose l’API téléphone en TCP sur le port 4403. Un seul client peut être connecté à la fois. L’application Meshtastic du téléphone doit donc être déconnectée du M7 pendant que MeshOP tient la liaison.

Le conteneur Docker Desktop sous Windows joint cette adresse du réseau local. L’USB reste un mode avancé, inutile tant que l’Ethernet fonctionne.

Pour un dispositif, le M7 et les balises doivent partager un canal privé et une clé propre, région adaptée au pays d’emploi. Un M7 resté sur un canal public remonte le trafic communautaire, pas seulement les équipes du dispositif.

## Réseau local

Le poste écoute sur la machine du PC. MeshOP n’est pas un service exposé sur Internet dans cette version.

## Préparer les cartes avant le terrain

1. Démarrer MeshOP avec Internet.
2. Vérifier le fond France léger.
3. Cadrer la zone du dispositif et lancer l’extraction.
4. Attendre la fin, puis choisir l’archive préparée.
5. Couper Internet et rouvrir la carte. Le fond préparé doit rester disponible.

Le détail est dans [CARTOGRAPHIE.md](CARTOGRAPHIE.md).

## Vérifications avant un exercice

- La carte France s’affiche sans Internet.
- La zone du dispositif s’affiche au zoom utile.
- Le ThinkNode M7 est vu par le poste, avec son firmware.
- Une position de test apparaît avec une heure et une fraîcheur.
- Un message court part du PC vers le mesh.
- La main courante enregistre l’essai.
- Un redémarrage du conteneur retrouve le dispositif et les cartes.
