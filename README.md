# MeshOP

MeshOP est un poste de commandement open source pour la gestion d’événement, de DPS et de crise. Il sert aux citoyens, aux associations agréées de sécurité civile, aux collectivités territoriales et aux autres structures de secours.

Le logiciel reste utilisable quand le réseau mobile sature ou disparaît. Les positions et les messages courts circulent alors par un réseau radio maillé. Le poste PC fonctionne en local, dans un navigateur.

**État actuel : première version locale.** Le conteneur ouvre la carte, la main courante, et se branche sur une passerelle Elecrow ThinkNode M7 en Ethernet.

## À quoi ça sert

Un chef de dispositif a besoin de savoir où sont les équipes, qui est disponible, où se trouvent le PC, le poste de secours et le PMA, et ce qui s’est passé. Les outils métier habituels couvrent ce besoin tant que le téléphone a du réseau. MeshOP prend le relais sur le transport et sur la situation partagée lorsque ce réseau manque.

Le mesh LoRa porte des positions, des statuts, des alertes et des messages brefs. La voix reste sur la radio. Un bilan patient, une photo ou une conversation longue ne passent pas par ce canal.

## Public visé

| Public | Usage attendu |
|---|---|
| Citoyens et équipes de voisinage | Poser un petit dispositif avec du matériel prêté, en suivant une fiche courte |
| AASC | Préparer un DPS, nommer les équipes, suivre le terrain, tenir la main courante |
| Collectivités | Ouvrir une cellule locale, garder les données sur place, rejouer l’exercice |
| Autres structures de secours | Ajouter une source de positions quand le réseau habituel tombe |

Le vocabulaire de l’interface est celui du secours : équipe, disponible, sur zone, besoin d’aide, intervention, main courante.

## Principes

- Le poste PC est une application web locale, livrée dans un conteneur Docker unique.
- Les cartes et les données d’événement vivent dans un volume, à côté de l’image.
- Un fond France léger est disponible hors ligne dès le premier démarrage.
- Le détail cartographique se prépare quand Internet est disponible, au format PMTiles.
- La passerelle radio par défaut est un Elecrow ThinkNode M7 Meshtastic, joint en RJ45.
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
| [Installation](docs/INSTALLATION.md) | Déploiement du poste PC et branchement du M7 |
| [Ports](port.md) | Ports de l’interface, du broker et de la passerelle |
| Identifiants | Fichier local `mdp.md`, créé sur la machine du poste |
| [Cartographie](docs/CARTOGRAPHIE.md) | Fond France, PMTiles, préparation de zone |
| [Radio](docs/RADIO.md) | Meshtastic, MeshCore, APRS, cadre réglementaire |
| [Emploi](docs/EMPLOI.md) | Scénarios citoyen, AASC et collectivité |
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
docker compose up -d --build
```

Puis ouverture de [http://localhost:8765](http://localhost:8765). Les ports sont listés dans [port.md](port.md). Les identifiants de cette machine sont dans `mdp.md`. La procédure détaillée est dans [docs/INSTALLATION.md](docs/INSTALLATION.md).

Dans l’interface, ouvrir la fenêtre Passerelle, indiquer l’adresse IP du ThinkNode M7, puis **Connecter le M7**. Le boîtier doit être la version Meshtastic, antennes branchées, RJ45 sur le même réseau que le PC. Le bouton **Deux écrans** place la carte en grand ; les autres fonctions s’ouvrent dans des fenêtres séparées.

## Licence

Le code et la documentation de MeshOP sont publiés sous licence [MIT](LICENSE).

Les fonds cartographiques OpenStreetMap restent soumis à l’ODbL, avec attribution. Les firmwares Meshtastic et MeshCore conservent leurs licences propres. Le détail est dans [docs/LICENCES.md](docs/LICENCES.md).

## Avertissement

MeshOP est un outil d’aide à la coordination. Il ne remplace pas les numéros d’urgence, ni la chaîne officielle de secours, ni la radio vocale. Toute émission radio doit respecter la réglementation applicable en France.
