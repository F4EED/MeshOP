# Données personnelles

Une position de bénévole, d’agent ou d’équipier est une donnée personnelle, même sans nom de patient et même sans fiche bilan.

## Ce que la première version traite

- identité d’équipe ou indicatif court, plutôt que l’état civil lorsque c’est possible ;
- positions et heures, y compris la position d’une équipe lue sur la carte ;
- statuts ;
- messages opérationnels ;
- signalements d’événement ou de moyen, avec la position du clic sur la carte, sans identité de victime ni dossier médical ; un signalement désactivé reste enregistré localement, avec le motif, et n’est plus affiché sur les cartes ;
- carnet de log ;
- fiche de la structure gestionnaire : nom, adresse et contacts de la structure, logo local, sans coordonnées personnelles.

La première version ne traite pas de données de santé. Un bilan patient, une pathologie ou une identité de victime restent hors de MeshOP.

## Responsable

L’association, la collectivité ou la structure qui déploie le dispositif décide qui est géolocalisé, qui voit la carte, et combien de temps les traces sont gardées. MeshOP fournit l’outil local. Il n’héberge pas les données du dispositif dans un cloud du projet.

## Règles prévues

- Informer les personnes suivies avant le dispositif ou l’exercice.
- Limiter le suivi à la durée de la mission.
- Réserver la carte aux personnes qui en ont besoin.
- Garder le serveur sur le réseau local du PC.
- Permettre l’export du carnet de log, puis l’effacement des traces.
- Ne pas publier de positions réelles dans un compte rendu public.

## Durées

Chaque organisation fixe sa durée. Une valeur de départ raisonnable, à confirmer avec elle, est la conservation du carnet de log pour le retour d’expérience, et l’effacement des traces de position détaillées après ce retour, sauf obligation propre à la structure.

## Collectivités

Une commune peut avoir des règles internes, un délégué à la protection des données, et un besoin d’archivage plus long pour le carnet de log. La documentation d’installation collectivité devra permettre de répondre à ces questions avant le premier exercice réel.

## Sécurité liée

Les mesures techniques prévues sont rappelées dans [SECURITY.md](../SECURITY.md). Un poste accessible à tout le réseau d’une mairie, sans contrôle, n’est pas un réglage acceptable dès que des personnes réelles sont suivies.
