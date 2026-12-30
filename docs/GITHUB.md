# Publication GitHub

Le dépôt public est [F4EED/MeshOP](https://github.com/F4EED/MeshOP). Cette page fixe les règles de publication.

## Moment de la publication

La publication a du sens lorsque le dépôt local contient au minimum :

- cette documentation ;
- la licence MIT ;
- un `.gitignore` qui exclut les secrets, les volumes locaux et les archives cartographiques lourdes ;
- et, dès qu’il existera, le moyen de démarrer le conteneur.

Publier trop tôt une coquille vide est possible. Publier une image incomplète en la présentant comme opérationnelle ne l’est pas. Le README devra garder l’état réel du projet.

## Dépôt

- Nom prévu : `meshop`, sauf si le nom est déjà pris par l’organisation retenue.
- Visibilité : public.
- Licence affichée : MIT, fichier `LICENSE` à la racine.
- Langue principale de la documentation : français.
- Branche par défaut : `main`.
- Description courte : poste de commandement open source, hors Internet, pour DPS et crise, alimenté par un réseau mesh.

## Contenu à ne pas pousser

- fichiers `.env` et mots de passe du broker ;
- clés de canal radio d’un dispositif réel ;
- archives PMTiles de plusieurs centaines de mégaoctets ou de plusieurs gigaoctets ;
- journaux, traces et mains courantes d’exercices réels ;
- exports contenant des positions de personnes.

Le fond France léger, d’environ 27 Mo, peut accompagner le dépôt pour que l’image Docker se construise après un clone. Les archives détaillées, de plusieurs centaines de mégaoctets ou de plusieurs gigaoctets, se distribuent par téléchargement ou par extraction. GitHub refuse les fichiers de plus de 100 Mo.

## Réglages à prévoir

- Issues pour les demandes et les défauts.
- Discussions, si les essais terrain produisent des retours trop longs pour une issue.
- Modèles d’issue : défaut, essai terrain, documentation.
- Avis de sécurité privé, relié à [SECURITY.md](../SECURITY.md).
- Protection de `main` : pas de poussée forcée, relecture avant fusion dès qu’il y a plusieurs contributeurs.
- Pas de secret dans les Actions.

## Versions

Le numéro est dans le fichier `VERSION`, sous la forme `majeur.mineur.correctif`. Une version publiée reçoit l’étiquette Git `v` suivie de ce numéro, par exemple `v0.2.0`. Le journal [CHANGELOG.md](../CHANGELOG.md) décrit chaque version. Tant que le numéro commence par 0, une version mineure peut ajouter des fonctions visibles.

La première publication du dépôt, le 21 décembre 2026, est la version `0.1.0`. La version courante est `0.3.0`.

## Releases

Une release contient :

- le numéro de version ;
- le moyen de construire l’image Docker, tant qu’aucun registre public ne la distribue ;
- les notes en français ;
- les limites connues ;
- la mention de licence.

Le fond France léger peut accompagner l’image. Le pack France détaillé reste un artefact séparé, avec son empreinte et son attribution OpenStreetMap.

## Image Docker

L’image prévue sera publiée sur un registre public, par exemple GitHub Container Registry, sous un nom du type `ghcr.io/<organisation>/meshop`.

L’étiquette `latest` ne suffira pas pour un poste de secours. Une version numérotée permettra de refaire le même déploiement d’un exercice à l’autre.

## Intégration continue, plus tard

Lorsque le code existera :

- contrôle que l’image se construit ;
- contrôle que le conteneur démarre et sert la page locale ;
- contrôle que le serveur de cartes répond à une requête `Range` ;
- aucun essai qui dépende d’un broker public ou d’un secret de production.

## Après l’ouverture

1. Vérifier que la licence MIT est reconnue par GitHub.
2. Vérifier que le README affiche l’état réel.
3. Ouvrir les premières issues de la feuille de route.
4. Ne pas annoncer une compatibilité MeshCore ou APRS avant qu’elle soit mesurée.

## État actuel

Le dépôt est public, sous licence MIT, branche `main`. La version courante est `0.3.0`. Les secrets locaux, dont `.env` et `mdp.md`, restent hors du dépôt.
