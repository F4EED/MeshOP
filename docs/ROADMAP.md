# Feuille de route

L’ordre ci-dessous privilégie un premier dispositif réel, petit, hors Internet. Chaque étape doit rester déployable par le public visé.

## 0. Conception

- Documentation, licence MIT, scénarios d’emploi.
- Périmètre de la première version.
- Pas encore de logiciel.

État : documentation initiale posée. Le développement a commencé.

## 1. Poste local

- Conteneur unique.
- Interface web.
- Fond France léger hors ligne.
- Volume pour les cartes et le journal.
- Carnet de log simple.

Critère : la carte s’ouvre sans Internet après démarrage du conteneur.

## 2. Cartes préparées

- Extraction d’une zone lorsque Internet est disponible.
- Choix du fond parmi les archives locales.
- Contrôle qu’une coupure Internet laisse la carte utilisable.

Critère : un département ou un site d’événement s’affiche au zoom utile, hors ligne.

## 3. Meshtastic

- Passerelle Elecrow ThinkNode M7 sur le réseau local, TCP 4403.
- Nœud Meshtastic en USB, à la place de la passerelle Ethernet, lorsque le port série est visible par le conteneur.
- Positions, fraîcheur, messages courts.
- Canal privé. Le broker MQTT local authentifié est fourni par le conteneur. L’abonnement MeshOP aux topics Meshtastic reste à brancher.

État : le M7 se joint en Ethernet, TCP 4403. Un nœud Meshtastic peut être joint en USB à la place, lorsque le port série est visible par le conteneur. L’abonnement aux topics MQTT Meshtastic reste à brancher.

Critère : une équipe apparaît sur la carte, un message fait l’aller-retour, une passerelle coupée est visible.

## 4. Métier DPS et crise

- Équipes, statuts, points fixes, interventions.
- Messages rapides.
- Export du carnet de log.

État : les équipes peuvent être constituées, liées à une ou plusieurs balises, et suivies avec un statut. La carte et la situation peuvent n’afficher que ces équipes, ou tous les nœuds. Un signalement se lance par clic droit sur la carte, se stocke avec sa position, s’envoie sur Meshtastic comme waypoint, et s’affiche sur le poste comme sur le terminal équipe. Un signalement faux ou obsolète se désactive dans la fenêtre Signalements, ou par clic droit sur le waypoint de la carte ; la suppression part sur le canal MeshOP. **Envoyer tous les waypoints** renvoie les waypoints actifs sur ce canal et retire ceux des signalements désactivés. Les activations de type DPS, activation ou exercice peuvent être créées, ouvertes au poste, et suivies chacune avec leur main courante. Le bouton **Main courante** ouvre celle de l’opération courante. Les messages Mesh et les signalements, entrants ou sortants, y sont inscrits automatiquement. La fiche structure est disponible, ainsi que l’export PDF de la main courante. Une correction laisse l’entrée d’origine visible. Les points fixes, le suivi complet des interventions, les rôles nommés, la fiche événement complète et le SITACT restent à faire.

Critère : le scénario DPS de [EMPLOI.md](EMPLOI.md) se tient sans outil extérieur pour la situation partagée.

## 5. Essai terrain

- Parking ou parc, puis petit dispositif.
- Mesure du délai, des pertes, de l’autonomie, et de la chute de passerelle.
- Réécriture de la fiche d’une page.

## 6. Ensuite seulement

- MeshCore.
- APRS en réception.
- Contrôle d’accès plus fin pour les terminaux du réseau local.
- Pack France complet.
- Vue terrain encore plus simple sur téléphone. Le terminal équipe actuel ouvre déjà la carte et les signalements à `/terrain`.
- Documentation collectivité : droits, conservation, exercice.

## Hors première trajectoire

Montre durcie, ATAK obligatoire, intégrations militaires, 3D, bilan patient, émission APRS, exposition du poste sur Internet.
