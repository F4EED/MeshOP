# Journal des modifications

Le format suit l’idée de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).

## [Non publié]

### Ajouté

- Documentation de conception : README, architecture, installation, cartographie, radio, emploi, kit, données personnelles, licences, feuille de route et publication GitHub.
- Licence MIT.
- Cadre de contribution, de sécurité et de conduite.
- Conteneur Docker du poste PC, publié sur le port 8765.
- Interface web locale : carte, passerelle, messages et main courante.
- Fond France léger PMTiles, servi avec requêtes `Range`.
- Extraction d’une zone PMTiles lorsque Internet est disponible.
- Client TCP pour l’Elecrow ThinkNode M7 Meshtastic, port 4403.
- Broker MQTT privé authentifié dans le même conteneur, publié sur le port 1884.
- Connexion web du poste, fiches `port.md` et `mdp.md`.
- Page de paramétrage du nœud Meshtastic connecté.
- Interface de poste : carte en grande fenêtre, panneaux détachables, disposition un ou deux écrans.

### Notes

- MeshCore, APRS et le flux d’équipes restent prévus ensuite.
- Dépôt public [F4EED/MeshOP](https://github.com/F4EED/MeshOP), licence MIT.
