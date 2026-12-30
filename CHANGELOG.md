# Journal des modifications

Le format suit l’idée de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).
Le numéro de version est celui du fichier `VERSION`. Une version publiée porte l’étiquette Git `v` suivie de ce numéro.

## [Non publié]

### Ajouté

- Documentation : le README et la procédure d’installation donnent les commandes pour mettre à jour un poste déjà installé, en conservant le volume de données.
- Installation : le README indique de copier `.env.example` vers `.env` lorsque le clone n’a que le modèle. Docker Compose exige ce fichier local, qui n’est pas dans le dépôt.

## [0.3.0] - 2026-12-30

### Ajouté

- Poste : le bouton **Mode nuit** / **Mode jour** bascule l’affichage. Le choix est conservé dans le navigateur et suivi par les autres fenêtres MeshOP.
- Situation des nœuds : la case **Cacher les nœuds à l’état périmé** retire de la liste les nœuds, ou les équipes, dont l’état est périmé, y compris « jamais entendu ». La carte n’est pas filtrée par cette case.
- Passerelle : un nœud Meshtastic peut être joint en USB, à la place de la passerelle Ethernet. Le branchement par défaut reste le ThinkNode M7 en TCP, port 4403. Le fichier `docker-compose.usb.yml` mappe le port série lorsque le périphérique est visible par Docker.
- Documentation : README, installation, architecture, emploi, radio, kit, ports et feuille de route décrivent le mode jour/nuit, le filtre des nœuds périmés et la liaison USB.
- README : copies d’écran du poste, de la carte, des équipes, des signalements, des messages, des activations, de la main courante, du carnet de log et du terminal équipe.
- Activations : la fenêtre **Activations** crée un DPS, une activation ou un exercice, l’ouvre au poste, et tient la main courante propre à cette opération. Les faits d’une opération ne se mélangent pas avec ceux d’une autre. Le dispositif déjà en cours reste listé.
- Main courante : le bouton **Main courante** ouvre la chronologie de l’opération courante. Ce n’est pas le carnet de log.
- Main courante : chaque message Mesh entrant ou sortant, et chaque signalement entrant, sortant ou désactivé, y est inscrit automatiquement. Un signalement reçu sans position y figure aussi. Les messages déjà stockés, notamment les envois du poste, sont repris s’ils n’y figuraient pas encore.
- Structure : la fenêtre **Structure** tient la fiche de la structure gestionnaire (noms, type, logo local, adresse, contacts de la structure, identifiants facultatifs, fonction signataire, mention de diffusion). Chaque modification exige un motif et reste dans l’historique.
- Main courante : **Export PDF** produit la chronologie hors ligne, avec l’en-tête de la structure en vigueur au moment de l’export. L’en-tête est conservé.
- Un bandeau **EXERCICE** s’affiche en permanence lorsque l’opération ouverte au poste est un exercice.

### Modifié

- La page actuelle de suivi horodaté s’appelle **Carnet de log**. Le bouton, le panneau du poste et la fenêtre détachée portent ce nom. La route `/fenetre/journal` et l’API `/api/journal` restent inchangées.
- Main courante : une correction ajoute une nouvelle entrée horodatée. L’entrée d’origine reste visible, avec le renvoi vers la correction. L’export CSV reprend l’originale et la correction.

## [0.2.0] - 2026-12-22

### Ajouté

- Signalements : un signalement faux, obsolète ou autre se désactive dans la fenêtre Signalements. Il quitte les cartes MeshOP. La suppression du waypoint, avec `expire` à 1, et le texte `SIGDEL` partent sur le canal MeshOP, `MeshOP-sign` par défaut.
- Signalements : **Envoyer tous les waypoints** renvoie les waypoints des signalements actifs sur le canal MeshOP, et envoie la suppression des signalements désactivés.
- Signalements : un clic droit sur un waypoint de la carte du poste, de la fenêtre carte ou du terminal équipe ouvre un menu pour le désactiver comme faux, obsolète ou autre. La suppression part sur le canal MeshOP.
- Équipes d'intervention : constitution, affectation d'une balise, statut, et bascule entre équipes constituées et tous les nœuds.
- Règle de projet : créer ou mettre à jour les fichiers Markdown nécessaires à chaque changement.
- Affichage du mode normal ou du mode équipes dans la fenêtre principale du poste.
- Composition d’équipe : recherche d’une balise par nom court ou nom long, et liste limitée aux nœuds visibles dans la fenêtre carte.
- Une équipe peut regrouper plusieurs balises. Chaque balise n’appartient qu’à une équipe. On peut en ajouter ou en retirer ensuite.
- Situation des équipes : un bouton devant chaque équipe permet de l’afficher ou de la masquer sur la carte.
- Carte : la position du curseur s’affiche en bas à gauche, en DMS, degrés décimaux, UTM, locator et DFCI, par calcul local hors ligne.
- Carte : une balise d’équipe est marquée par un pointeur d’équipe, avec le nom déjà affiché à côté.
- Clic droit sur la carte, la situation ou la liste des équipes : créer une nouvelle équipe, ou modifier une équipe existante.
- Création d’équipe par clic droit sur la carte : la position lue sous le curseur devient la position géographique de l’équipe.
- Survol d’une équipe : une infobulle affiche sa composition pendant 4 secondes.
- Interface adaptée aux écrans étroits, tablette et téléphone : sous 1100 pixels, la carte passe au-dessus du suivi.
- Accès au poste depuis un autre appareil du même réseau local, par l’adresse IP du PC et le port 8765.
- Fonds de carte : **Valider l'archive** fixe le fond à utiliser et ferme la fenêtre de choix. Le poste reste ouvert.
- Signalements : stockage en base avec position géographique, envoi Meshtastic, et affichage sur la carte du poste, la carte plein écran et le terminal équipe.
- Clic droit sur la carte : **Nouveau signalement** reprend la géolocalisation du point cliqué.
- Signalement radio : en plus du texte `SIG` sur le canal, MeshOP envoie un waypoint Meshtastic à la même position.
- Tous les signalements enregistrés sur MeshOP partent comme waypoints. La fenêtre Signalements peut renvoyer ceux déjà en base.
- Nom local `http://meshop.local` : le poste est publié sur le port 80, et le script `scripts/nom-local.ps1` annonce ce nom sur le réseau local.
- Paramétrage du nœud : la page liste tous les canaux lus sur le M7 et permet de choisir le canal MeshOP des waypoints et des positions. Par défaut, ce canal est `MeshOP-sign`.
- Version affichée dans la barre d’état du poste. Le numéro vient du fichier `VERSION`.

### Corrigé

- Accès local sous Windows : la documentation indique `http://127.0.0.1:8765` lorsque `localhost` est pris par WSL et que Firefox réinitialise la connexion.
- Carte : hors de l’archive validée, le fond restait gris. Le fond France léger reste visible sous l’archive, et la vue hors zone revient à ce fond ou à une archive qui couvre le centre.
- Un signalement n'était envoyé que comme message texte. Il arrive désormais aussi comme waypoint, avec nom, position et description.
- Rechargement des scripts du poste lorsque le navigateur conservait une ancienne version : les voyants restaient gris et la carte ne démarrait pas.
- Mode d’affichage par défaut : tous les nœuds, sauf si le poste a été réglé sur les équipes constituées. Le libellé affiché est **Mode normal**.
- Adresses absolues des glyphes et des sprites de la carte, pour que Firefox charge les pictogrammes du fond.
- Redimensionnement de la carte lorsque la fenêtre change de hauteur, pour éviter une bande grise sous le fond.
- Signalements : **Envoyer tous les waypoints** ne renvoyait pas les waypoints actifs sur le canal MeshOP et ne supprimait pas les signalements désactivés.
- Signalements : la désactivation renommait le waypoint en `SUPPRIME`. Certains clients gardaient alors ce point visible sous ce nom. La suppression renvoie désormais le même waypoint, avec `expire` à 1, pour que le client le retire.
- Signalements : la fenêtre reconstruisait le tableau à chaque rafraîchissement. Le clic sur **Désactiver** pouvait alors être perdu, sans désactivation ni envoi radio. Le tableau n’est redessiné que si la liste change, et pas pendant l’envoi.
- Signalements : les waypoints étaient verrouillés sur le M7. Certains clients, dont l’application Apple actuelle, ignorent alors la mise à jour `expire` à 1 et gardent le point. Les waypoints MeshOP partent déverrouillés, pour que la désactivation retire le point.
- Signalements : un waypoint déjà désactivé pouvait réapparaître sur un client Meshtastic si le paquet d’origine était répété après la suppression. MeshOP renvoie alors `expire` à 1, et répète cette suppression quelques secondes après la désactivation.

### Notes

- MeshCore, APRS, les points fixes et le suivi complet des interventions restent prévus ensuite. Les signalements ouvrent le début de ce suivi.
- L’image Docker se construit encore en local. Elle n’est pas publiée sur un registre.
- Dépôt public [F4EED/MeshOP](https://github.com/F4EED/MeshOP), licence MIT.

## [0.1.0] - 2026-12-21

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
