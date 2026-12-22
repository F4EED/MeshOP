# Contribuer à MeshOP

Merci de l’intérêt porté au projet. MeshOP vise un outil simple à mettre en œuvre par des citoyens, des AASC, des collectivités et d’autres structures de secours. Une contribution utile rend le déploiement plus clair, plus sûr, ou plus proche du terrain.

Les contributions attendues portent sur le poste local, la documentation, les scénarios d’emploi et les relectures réglementaires.

## Licence des contributions

En proposant une modification, vous acceptez qu’elle soit distribuée sous licence [MIT](LICENSE), comme le reste du projet.

N’ajoutez pas de code copié depuis un dépôt sous GPL, AGPL ou une autre licence incompatible avec une redistribution MIT, sauf accord explicite et mention dans [docs/LICENCES.md](docs/LICENCES.md). L’inspiration d’une idée, d’un format ou d’un outil sous licence permissive reste possible. La copie de fichiers ne l’est pas sans vérifier la licence d’origine.

## Avant d’ouvrir une proposition

1. Lisez le [README](README.md), la [feuille de route](docs/ROADMAP.md) et le document concerné.
2. Vérifiez qu’une issue ou une discussion ne couvre pas déjà le sujet.
3. Pour un changement de comportement opérationnel, décrivez le scénario : qui l’utilise, dans quel dispositif, et ce qui doit rester possible sans Internet.

## Documentation

- Écrivez en français, dans un langage direct.
- Gardez les noms de protocoles, de fichiers et de commandes tels quels.
- Distinguez ce qui est décidé, ce qui est prévu, et ce qui est encore ouvert.
- Une procédure destinée au terrain doit pouvoir être suivie par une personne formée en une heure.
- Un changement de comportement, d’installation ou d’emploi met à jour les fichiers `.md` concernés, dont le `README.md` et le `CHANGELOG.md`.

## Code, lorsque le développement aura commencé

- Une modification reste centrée sur un besoin.
- Le poste PC doit continuer à démarrer sans Internet.
- Les données d’événement et les cartes restent dans le volume de données, hors de l’image.
- Une position, quelle que soit sa source radio, rejoint le même modèle : équipe, heure, fraîcheur, source.
- Les messages restent courts. Le canal mesh n’est pas une messagerie générale.
- N’ajoutez pas de dépendance à un broker public, ni à un fond de carte uniquement disponible en ligne.

## Essais terrain

Un compte rendu utile indique le lieu, le nombre de nœuds, le transport utilisé, le délai observé entre le terrain et le PC, les messages perdus, et ce qui s’est passé si la passerelle a été coupée. Les positions de personnes réelles ne doivent pas être publiées sans accord.

## Conduite

Les échanges suivent le [code de conduite](CODE_OF_CONDUCT.md). Une faille de sécurité se signale selon [SECURITY.md](SECURITY.md), sans la détailler dans une issue publique.
