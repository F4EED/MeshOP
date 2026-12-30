# Kit

La facilité de mise en œuvre se mesure au temps qu’un non-spécialiste met à obtenir une première carte vivante. Le kit décrit le minimum pour un petit dispositif. Les références exactes de matériel seront ajoutées après essai. Cette page fixe le contenu, pas encore une liste d’achat.

## Poste PC

- un portable ;
- Docker ;
- le conteneur MeshOP ;
- le volume de données, avec le fond France léger et la zone préparée ;
- une alimentation, et une multiprise si le PC tient la journée.

## Radio

- un Elecrow ThinkNode M7 Meshtastic, antennes montées, RJ45 vers le réseau du PC, alimentation USB ou PoE 802.3af ; un nœud Meshtastic branché en USB au PC peut tenir ce rôle si l’Ethernet n’est pas disponible et si le port série est visible par MeshOP ;
- une ou plusieurs balises par équipe, selon le nombre de porteurs ou de véhicules ;
- un ou deux relais si le site coupe les liaisons directes ;
- des batteries chargées, et un câble de recharge ;
- une antenne adaptée au rôle : courte pour un porteur, plus dégagée pour un relais ou le PC.

Les balises sont flashées avec le firmware officiel, région France, canal privé du dispositif. Le réglage se fait avant le jour J.

## Terrain

- un téléphone ou une tablette par équipe, pour ouvrir `http://meshop.local/terrain` sur le réseau local du PC ;
- un T-Deck lit le texte du signalement dans le canal MeshOP, `MeshOP-sign` par défaut ; la carte MeshOP et le terminal `/terrain` placent le point ; la cartographie MUI actuelle ne trace pas encore les waypoints ; la désactivation d’un signalement, depuis la fenêtre Signalements ou par clic droit sur le waypoint, envoie `SIGDEL` et renvoie le même waypoint, déverrouillé, avec `expire` à 1 sur ce canal, pour que les clients le retirent ; MeshOP répète cette suppression si le point d’origine revient ; **Envoyer tous les waypoints** renvoie les points actifs et les suppressions sur ce même canal ;
- une fiche d’une page ;
- la liste des équipes et des indicatifs courts ;
- une radio vocale, indépendante de MeshOP.

## Préparation

1. Charger les batteries.
2. Vérifier que chaque balise rejoint le canal privé.
3. Préparer la zone cartographique tant qu’Internet est disponible.
4. Démarrer le PC, ouvrir la carte, contrôler une position. Brancher la passerelle en Ethernet, ou le nœud USB si c’est le branchement retenu.
5. Faire un message aller-retour.
6. Noter l’heure de départ dans le carnet de log.

## Ce que le kit ne contient pas au départ

- montre tactique ;
- dossier médical ;
- liaison APRS en émission ;
- serveur exposé sur Internet.

Ces éléments pourront s’ajouter lorsque le kit de base aura été éprouvé.
