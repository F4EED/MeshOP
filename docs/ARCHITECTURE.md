# Architecture

Ce document décrit l’architecture de la version locale 0.2.0. Le numéro de version est le fichier `VERSION` à la racine du dépôt.

## Vue d’ensemble

MeshOP sépare trois couches.

1. **Adaptateurs radio.** Ils lisent Meshtastic, puis MeshCore, puis APRS en réception. Chaque source produit les mêmes objets : position, message, état de nœud.
2. **Modèle opérationnel.** Équipes, moyens, statuts, points d’intérêt, interventions, carnet de log, fraîcheur.
3. **Interfaces.** Le poste PC dans le navigateur, à `http://meshop.local`, et le terminal équipe sur le réseau local, à `/terrain`.

Le chef de dispositif voit des équipes et des événements. Il n’a pas à connaître le protocole radio.

```text
Téléphone ou terminal
        │ USB / Bluetooth / Wi-Fi
        ▼
   Balise mesh  ──── réseau privé ────  ThinkNode M7
                                           │ Ethernet TCP 4403
                                           ▼
                              ┌─────────────────────────┐
                              │ Conteneur MeshOP        │
                              │  interface web          │
                              │  API et journal         │
                              │  broker MQTT privé      │
                              │  serveur de cartes      │
                              │  extracteur PMTiles     │
                              └───────────┬─────────────┘
                                          │
                                          ▼
                              Volume : cartes, config, carnet de log
```

## Conteneur unique

Le poste PC est livré dans un seul conteneur. Pour le public visé, « lancer MeshOP » doit correspondre à un seul geste, puis à l’ouverture du navigateur.

Le conteneur embarque le logiciel :

- interface web ;
- API et carnet de log ;
- broker MQTT local, avec authentification, publié sur le port machine 1884 ;
- serveur de fichiers cartographiques, avec requêtes HTTP `Range` ;
- binaire `pmtiles`, pour préparer une zone lorsque Internet est disponible.

Le conteneur n’embarque pas les données de mission. Cartes téléchargées, configuration, journaux et traces restent dans un volume. Une mise à jour de l’image ne doit pas effacer un dispositif en cours.

## Réseau et passerelle

Le branchement par défaut est un Elecrow ThinkNode M7 en Ethernet sur le réseau local du PC. Le conteneur ouvre le port TCP 4403 de cette adresse. Ce mode fonctionne avec Docker Desktop, y compris sous Windows.

L’USB reste possible plus tard. Sous Windows, Docker Desktop passe par WSL2, et la clé doit être rattachée à chaque débranchement ou redémarrage. Ce parcours est trop fragile pour le jour J tant que le RJ45 est disponible.

Le broker public Meshtastic n’est pas utilisé pour un dispositif. Le canal et la clé appartiennent à l’organisation qui déploie. Le M7 ne doit pas rester sur un canal public pendant l’événement.

La page de paramétrage lit les canaux du M7 et n’en publie pas les clés. MeshOP envoie les waypoints et le texte de position sur le canal choisi, `MeshOP-sign` par défaut. Ce nom est enregistré sur le poste. Il ne modifie pas la configuration radio du nœud. Si le canal manque, l’envoi est refusé.

## Cartes

Le serveur local doit honorer les requêtes `Range`. Une archive PMTiles se lit par morceaux. Sans ce support, le fond reste vide.

Trois niveaux de fond sont prévus :

- fond France léger, livré avec l’image, utilisable hors ligne dès le premier démarrage, et conservé sous une archive détaillée pour que la carte ne redevienne pas grise hors de cette archive ;
- zone détaillée, extraite avant le départ lorsque Internet est disponible ;
- pack France complet, téléchargement optionnel pour une structure qui a le disque.

Le détail est dans [CARTOGRAPHIE.md](CARTOGRAPHIE.md).

## Données

La première version conserve :

- la configuration du dispositif ;
- les équipes constituées, les balises affectées à chacune, leur statut et, lorsqu’elle a été lue sur la carte, la position géographique de l’équipe ;
- les positions reçues, avec leur source et leur heure ;
- les messages courts et les accusés ;
- les signalements, avec famille, type, gravité, indicatif et position géographique ; un signalement désactivé reste en base, disparaît des cartes, et sa suppression est envoyée sur le canal MeshOP ; **Envoyer tous les waypoints** renvoie les waypoints actifs et les suppressions des signalements désactivés sur ce canal ;
- le carnet de log ;
- les opérations de type DPS, activation ou exercice, chacune avec sa main courante numérotée. Le dispositif déjà présent à la mise à jour est conservé comme opération courante. Les messages Mesh et les signalements, entrants ou sortants, alimentent automatiquement la main courante de l’opération ouverte au poste.

Elle ne conserve pas de dossier médical. Les règles de durée et d’accès sont dans [DONNEES-PERSONNELLES.md](DONNEES-PERSONNELLES.md).

## Hors ligne

Le poste doit ouvrir la carte, afficher les dernières positions connues, et continuer le carnet de log lorsque Internet est coupé. Seules la préparation d’un nouveau fond détaillé, et un éventuel lien vers un second site encore connecté, demandent Internet.

## Ce qui attend une version suivante

- MeshCore en écriture, après mesure de la fraîcheur des positions.
- Émission APRS, uniquement sous la responsabilité d’un titulaire de licence.
- Vue poignet ou mode gros boutons.
- Pont ATAK.
- Pack IGN, si les droits de redistribution le permettent.
- Authentification multi-utilisateurs avancée, au-delà d’un accès limité au réseau local.
