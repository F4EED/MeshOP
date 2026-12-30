# Sécurité

MeshOP traite des positions d’équipes, des messages opérationnels, des signalements géolocalisés et un carnet de log. Même sans dossier médical, ces données sont sensibles pendant un dispositif.

## Signaler une vulnérabilité

Le signalement passe par un avis de sécurité GitHub sur [F4EED/MeshOP](https://github.com/F4EED/MeshOP), ou par le canal privé indiqué dans [docs/GITHUB.md](docs/GITHUB.md).

Ne publiez pas le détail d’une faille dans une issue publique. Décrivez l’effet observé, la version ou le document concerné, et les conditions pour le reproduire.

## Périmètre

Sont dans le périmètre :

- l’accès au poste web sur le réseau local ;
- la séparation entre réseau du dispositif et services publics ;
- la liaison locale vers le nœud passerelle, Ethernet ou USB ;
- la conservation des journaux et des traces ;
- l’extraction cartographique, qui ne doit pas exposer le poste vers Internet au-delà du téléchargement demandé ;
- les secrets de canal radio et les mots de passe du broker local.

Sont hors périmètre de ce fichier : les failles propres aux firmwares Meshtastic, MeshCore, ou aux systèmes d’exploitation. Elles se signalent à leurs projets respectifs. Si MeshOP en dépend d’une façon particulière, le signalement reste utile ici aussi.

## Règles prévues dès la première version

- Broker MQTT privé, avec authentification.
- Canal radio privé pour un dispositif.
- Écoute du poste limitée au réseau local, sauf configuration explicite.
- Aucun secret dans le dépôt, ni dans l’image Docker.
- Cartes et journaux dans un volume, avec des droits restreints sur la machine hôte.
- Pas de bilan patient dans la première version.

## Données personnelles

La géolocalisation des bénévoles et des agents est une donnée personnelle. Les règles de conservation et d’accès sont décrites dans [docs/DONNEES-PERSONNELLES.md](docs/DONNEES-PERSONNELLES.md).
