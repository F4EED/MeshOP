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
- Main courante simple.

Critère : la carte s’ouvre sans Internet après démarrage du conteneur.

## 2. Cartes préparées

- Extraction d’une zone lorsque Internet est disponible.
- Choix du fond parmi les archives locales.
- Contrôle qu’une coupure Internet laisse la carte utilisable.

Critère : un département ou un site d’événement s’affiche au zoom utile, hors ligne.

## 3. Meshtastic

- Passerelle Elecrow ThinkNode M7 sur le réseau local, TCP 4403.
- Positions, fraîcheur, messages courts.
- Canal privé. Le broker MQTT local authentifié est fourni par le conteneur. L’abonnement MeshOP aux topics Meshtastic reste à brancher.

Critère : une équipe apparaît sur la carte, un message fait l’aller-retour, une passerelle coupée est visible.

## 4. Métier DPS et crise

- Équipes, statuts, points fixes, interventions.
- Messages rapides.
- Export de la main courante.

Critère : le scénario DPS de [EMPLOI.md](EMPLOI.md) se tient sans outil extérieur pour la situation partagée.

## 5. Essai terrain

- Parking ou parc, puis petit dispositif.
- Mesure du délai, des pertes, de l’autonomie, et de la chute de passerelle.
- Réécriture de la fiche d’une page.

## 6. Ensuite seulement

- MeshCore.
- APRS en réception.
- Accès tablette sur le réseau local, avec un contrôle d’accès.
- Pack France complet.
- Vue terrain plus simple sur téléphone.
- Documentation collectivité : droits, conservation, exercice.

## Hors première trajectoire

Montre durcie, ATAK obligatoire, intégrations militaires, 3D, bilan patient, émission APRS, exposition du poste sur Internet.
