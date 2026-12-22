# Cartographie

Le poste de commandement doit afficher une carte utilisable sans Internet. MeshOP s’appuie sur le format PMTiles : une archive unique, lue localement par morceaux.

## Contrainte technique

Le navigateur ne télécharge pas toute l’archive. Il demande l’en-tête, l’index, puis les tuiles visibles, par requêtes HTTP `Range`. Le serveur de MeshOP doit répondre à ces requêtes. Ouvrir la page en fichier local, ou servir les cartes avec un serveur qui ignore `Range`, laisse le fond vide.

## Sources

Le fond de référence prévu est OpenStreetMap, distribué en PMTiles par Protomaps. L’attribution OpenStreetMap doit rester visible sur la carte. Les données restent sous licence ODbL.

Protomaps publie un fond planète d’environ 120 à 130 Go, jusqu’au zoom 15. L’outil `pmtiles extract` découpe une zone sans rapatrier le fichier entier. Les conditions de Protomaps déconseillent de s’appuyer en production sur leurs URL en direct. MeshOP extrait donc une archive locale. Une fois le fichier obtenu, l’affichage ne dépend plus d’Internet.

Le zoom 15 est le maximum de ce fond. La carte peut ensuite surzoomer, parce que le rendu vectoriel redessine les traits et les libellés.

## Trois niveaux de fond

### 1. France légère, toujours présente

L’image contient un fond utilisable hors ligne dès le premier démarrage :

- contours des départements et villes principales ;
- PMTiles France à zooms bas, suffisant pour se situer et cadrer un dispositif.

Ce fond évite une carte vide le jour où personne n’a préparé le détail. Il reste assez léger pour voyager avec l’image. Lorsqu’une archive détaillée est en service, le fond France léger reste dessous. Hors de l’emprise de l’archive, ou au-delà de son zoom utile, la carte continue d’afficher la France au lieu d’un fond gris.

### 2. Zone du dispositif, préparée avant le départ

Quand Internet est disponible, l’opérateur sélectionne le secteur sur la carte et lance l’extraction. Dans la fenêtre Fonds, il choisit l’archive obtenue, puis clique **Valider l'archive**. Ce clic fixe le fond cartographique et ferme la fenêtre de choix. Le poste reste ouvert. Si la vue sort de l’archive validée, MeshOP garde ce choix et affiche le fond France léger, ou une autre archive locale qui couvre le centre, jusqu’au retour dans la zone.

Ordres de grandeur observés sur des extractions Protomaps aux zooms 9 à 15, pour une zone déjà cadrée :

| Zone | Taille indicative |
|---|---|
| Petite ville et alentours | 1 à 3 Mo |
| Agglomération | 15 à 30 Mo |
| Département rural | 30 à 60 Mo |
| Département dense | 150 à 200 Mo |
| Grande région | 300 Mo à 1 Go |

Une zone urbaine pèse plus qu’une zone rurale de même surface. Baisser le zoom maximal réduit fortement la taille. Garder les zooms bas coûte peu et permet de dézoomer sans perdre le fond.

La préparation se fait la veille, ou au début de l’installation, tant que le réseau existe encore. Pendant le dispositif, la consultation utilise l’archive locale.

### 3. Pack France complet, optionnel

La France métropolitaine au zoom 15 pèse de l’ordre de 5 à 9 Go selon l’emprise et la source. Ce pack convient à une collectivité qui veut couvrir tout son territoire sans préparer une zone à chaque fois. Il se télécharge à part et se range dans le volume de données. Il n’entre pas dans l’image Docker.

L’outre-mer se prépare par zones dédiées. Un rectangle métropolitain ne les couvre pas.

## Inspiration et indépendance

Le dépôt [F4EED/pmtiles](https://github.com/F4EED/pmtiles) montre déjà une méthode utile : contours hors ligne, sélection d’une zone, extraction PMTiles, serveur local avec `Range`, consultation sans Internet. [Cartoff](https://github.com/F4EED/cartoff), du même auteur, confirme l’intérêt de cette approche pour la gestion de crise.

MeshOP reprend cette méthode. Il ne reprend pas le code de ces dépôts. Ils sont publiés sous GPL-3.0, alors que MeshOP est sous licence MIT. L’outil `pmtiles` de Protomaps, lui, peut être embarqué selon sa propre licence, citée dans [LICENCES.md](LICENCES.md).

La partie radio de ces dépôts ne sert pas de modèle opérationnel. Un dispositif MeshOP utilise un canal privé et un broker local.

## IGN

Les fonds IGN sont souvent préférés par les collectivités. Leur redistribution hors ligne est un sujet de licence et de volume distinct. La première version s’appuie sur OSM. Une couche IGN pourra s’ajouter plus tard, en ligne lorsque le réseau existe, ou sous forme de pack si les droits le permettent.

## Attribution

La carte affiche au minimum : © les contributeurs OpenStreetMap, et la mention du fond Protomaps lorsque ce fond est utilisé. Toute archive redistribuée conserve ces mentions.

## Position du curseur

Lorsque le curseur survole le fond, la carte affiche sa position en bas à gauche :

- degrés, minutes, secondes ;
- degrés décimaux ;
- UTM WGS 84 ;
- locator Maidenhead, sur 8 caractères ;
- carroyage DFCI, calculé en Lambert II étendu.

Ces conversions sont faites dans le navigateur. Elles restent disponibles hors ligne, sans service de géocodage. Hors de la grille DFCI, la ligne DFCI indique **hors zone**.

## Marqueurs

Un nœud hors équipe reste affiché par son indicatif. Une balise affectée à une équipe est marquée par un pointeur, avec à côté le nom de l’équipe. Si l’équipe compte plusieurs balises, le nom court de la balise suit le nom de l’équipe. Le survol du pointeur affiche la composition de l’équipe dans une infobulle pendant 4 secondes.

Un clic droit sur le fond ouvre **Nouvelle équipe**. La position lue à cet endroit, la même que celle du survol, est enregistrée comme position géographique de l’équipe. Tant qu’aucune balise de l’équipe n’a de position, un pointeur d’équipe reste à cet endroit, avec le nom de l’équipe. Un clic droit sur le pointeur d’une équipe propose aussi **Modifier l’équipe**. Le même menu est disponible sur la situation et sur la liste des équipes. Une création depuis la situation, sans clic sur la carte, n’enregistre pas de position.
