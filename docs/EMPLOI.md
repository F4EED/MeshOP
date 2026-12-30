# Emploi

MeshOP sert trois situations proches. Le logiciel peut être le même. Le parcours d’arrivée change.

## Ce que le chef doit voir

- les équipes, avec une fraîcheur lisible ;
- les points fixes : PC, poste de secours, PMA, accès ;
- les zones utiles ou interdites ;
- les signalements posés sur la carte, avec leur position ;
- les interventions en cours ;
- les messages courts et les alertes ;
- le carnet de log horodaté ;
- les activations, chacune avec sa main courante ;
- la fiche de la structure gestionnaire, utilisée dans les exports.

Une position d’une minute et une position de vingt minutes n’ont pas le même aspect. Les états prévus sont frais, en retard, périmé. Dans la situation des nœuds, la case **Cacher les nœuds à l’état périmé** retire ces nœuds de la liste, y compris ceux jamais entendus. La carte continue de les montrer. Le bouton **Mode nuit** de la bannière assombrit le poste pour un usage de nuit. Le même bouton revient au mode jour. Ce choix suit les autres fenêtres MeshOP du même navigateur.

## Scénario AASC : DPS

Douze équipes, un PC sous tente, une passerelle, deux relais si le site le demande. La 4G sature. La passerelle prévue est le ThinkNode M7 en Ethernet. Un nœud Meshtastic en USB peut la remplacer si le port série est visible par MeshOP.

Avant l’événement : canal privé, équipes nommées, zone cartographique extraite, fiches distribuées. Dans la fenêtre **Fonds**, **Valider l'archive** fixe le fond cartographique à utiliser et ferme la fenêtre de choix. Le poste reste ouvert. Dans MeshOP, la fenêtre **Équipes** constitue chaque équipe, lui affecte une ou plusieurs balises déjà entendues, et fixe un statut : disponible, en route, sur zone, besoin d’aide, intervention. Une balise n’appartient qu’à une équipe. La balise se retrouve par son nom court ou son nom long. La case **Uniquement les nœuds visibles sur la carte** ne garde que les nœuds présents dans le cadre de la carte. On peut ensuite ajouter une balise à l’équipe, ou la retirer.

Avant le départ, la fenêtre **Activations** crée le DPS, l’activation ou l’exercice. La création ouvre aussitôt la main courante de cette opération, avec le premier fait « Main courante ouverte ». **Ouvrir au poste** place cette opération comme dispositif courant. Les faits s’ajoutent dans la même fenêtre. Le bouton **Main courante** ouvre la chronologie de l’opération courante, distincte du carnet de log. Une autre activation a sa propre numérotation. Les messages Mesh entrants et sortants, et les signalements entrants, sortants ou désactivés, alimentent automatiquement cette main courante. Le carnet de log du poste reste le journal technique.

Pendant : le chef voit les équipes, envoie « besoin d’aide » ou un message court, et tient la main courante. Le carnet de log reste le journal technique du poste. Un clic droit sur la carte ouvre **Nouveau signalement**. La géolocalisation retenue est celle du clic. Le signalement est enregistré, placé sur la carte du poste et sur les terminaux des équipes, puis envoyé sur le mesh comme waypoint, avec le texte `SIG`, sur le canal MeshOP. Par défaut, ce canal est `MeshOP-sign` ; un autre canal présent sur le M7 se choisit dans **Paramétrer le nœud Meshtastic**. Sur un T-Deck, le texte arrive dans ce canal. La carte MeshOP place le signalement. Un signalement faux ou obsolète se désactive dans la fenêtre **Signalements**, ou par clic droit sur le waypoint de la carte : le menu propose **Désactiver** avec le motif faux, obsolète ou autre. Il quitte les cartes, et MeshOP renvoie le même waypoint, déverrouillé, avec `expire` à 1 sur le canal MeshOP, pour que les stations à l’écoute le retirent. Le bouton **Désactiver** demande confirmation, puis envoie cette suppression. La suppression est répétée quelques secondes plus tard. Si le waypoint d’origine revient sur le mesh, MeshOP renvoie la suppression. **Envoyer tous les waypoints** renvoie les waypoints encore actifs sur ce canal, et retire ceux des signalements désactivés. La cartographie MUI actuelle du T-Deck ne place pas encore le waypoint. Le terminal équipe s’ouvre à `http://meshop.local/terrain` depuis un navigateur du réseau local. En survolant la carte, il lit la position du curseur en bas à gauche, y compris le locator et le DFCI, même sans Internet. La fenêtre principale indique **Mode normal** ou **Mode équipes**. Le mode normal montre tous les nœuds reçus. La case **Cacher les nœuds à l’état périmé** allège la situation sans changer la carte. Le sélecteur **Équipes constituées** passe en mode équipes et masque les nœuds hors dispositif. Dans la situation des équipes, le bouton devant chaque équipe permet de l’afficher ou de la masquer sur la carte, sans la dissoudre. Sur la carte, chaque balise d’équipe porte un pointeur, avec le nom de l’équipe à côté. Le survol d’une équipe, ou un toucher sur tablette, affiche sa composition dans une infobulle pendant 4 secondes. Sous 1100 pixels de large, la carte reste en haut et le suivi passe en dessous. Un clic droit sur la carte, sur une ligne de situation ou sur une équipe déjà listée permet de constituer une nouvelle équipe ou de modifier une équipe existante : nom, statut et balises. Si la création part d’un clic droit sur la carte, la position affichée sous le curseur devient la position géographique de l’équipe. Cette position place l’équipe sur la carte tant qu’aucune de ses balises n’a encore de position. **Tous les nœuds** revient au mode normal et rétablit le trafic radio complet, utile pour voir un relais ou un nœud pas encore affecté. Sans choix enregistré, le poste ouvre le mode normal. Un équipier ouvre le terminal équipe dans le navigateur, voit les mêmes signalements sur la carte, peut en lancer un par clic droit, à la position du clic, et peut désactiver un waypoint par clic droit sur ce point.

Après : export du carnet de log, puis effacement ou archivage selon la règle de l’association.

## Scénario collectivité : cellule locale

Une inondation, une mairie, un réseau instable. Le PC de la cellule fait tourner MeshOP en local. Les équipes communales ou la réserve voient la même carte sur le réseau du PC, si cet accès a été ouvert.

Un clic droit sur la carte pose un signalement à cet endroit. Les équipes le voient sur le terminal `/terrain`. La collectivité a besoin en plus des droits d’accès, de la durée de conservation, et d’un fond qui couvre la commune. Le pack France ou le département préparé à l’avance sert ce cas.

## Scénario citoyen : équipe de voisinage

Matériel prêté, bénévoles peu formés, pas d’expert radio sur place. La fiche tient en une page : allumer, ouvrir, voir l’équipe, envoyer un message court, ranger.

Ce scénario fixe la limite de complexité. Si une étape demande de régler une fréquence à la main le jour J, elle n’est pas prête pour ce public.

## Messages

Les messages utiles sont courts : OK, en route, sur zone, besoin d’aide, disponible. Un compteur d’octets, accents compris, aide à rester dans la limite du canal. La première version vise des phrases brèves, pas un fil de discussion.

## Formation

La cible est une prise en main d’une heure pour la personne qui tient le PC, et quelques minutes pour la personne qui porte une balise. La documentation d’emploi sera réécrite après le premier exercice réel.

## Limites d’emploi

MeshOP aide à coordonner. Il ne remplace pas le 15, le 18, le 112, ni le réseau radio de l’organisation. Il ne porte pas de dossier patient dans la première version. Une position périmée reste affichée comme telle sur la carte : elle ne doit pas être lue comme une présence actuelle. La case de la situation peut la retirer de la liste ; elle ne l’efface pas.
