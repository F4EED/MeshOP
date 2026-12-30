# Radio

MeshOP utilise le mesh comme transport de secours. Les trois familles prévues ne sont pas interchangeables. Elles n’ont ni la même fréquence, ni le même cadre légal, ni le même modèle de réseau.

## Ordre d’intégration

1. **Meshtastic**, premier transport. Positions périodiques, passerelle MQTT dans les deux sens, usage déjà répandu.
2. **MeshCore**, ensuite. D’abord en lecture, puis en messagerie, après mesure de la fraîcheur réelle des positions.
3. **APRS et LoRa APRS**, en option, en réception d’abord.

Un même boîtier ne parle pas Meshtastic et MeshCore en même temps. « Compatible avec les deux » signifie deux sources, deux configurations, et une carte commune.

## Meshtastic

En France, le réglage communautaire courant, côté Gaulix, est Long Moderate : 869,4625 MHz, largeur 125 kHz. Un dispositif MeshOP utilise ce cadre de fréquences, avec un canal privé et une clé propre.

La plupart des nœuds peuvent relayer. Une position peut être diffusée régulièrement. La remontée vers le PC passe par une passerelle Meshtastic. MeshOP envoie les waypoints et le texte de position sur le canal choisi dans la page de paramétrage du nœud. Par défaut, ce canal s’appelle `MeshOP-sign`. Les messages du poste restent sur le canal principal, sauf ce texte de signalement.

Le branchement par défaut est un Elecrow ThinkNode M7, version Meshtastic, joint en Ethernet. Le PC ouvre l’API téléphone en TCP sur le port 4403. Un nœud Meshtastic peut aussi être joint en USB, à la place de cette passerelle : même API, port série à 115200 bauds. Un seul client tient la liaison. Le Wi-Fi du M7 reste possible, mais le RJ45 est le mode prévu pour le poste. Voir [INSTALLATION.md](INSTALLATION.md).

## MeshCore

Le réglage courant EU/UK Narrow est 869,618 MHz, largeur 62,5 kHz, SF8. Ce n’est pas le même canal que Meshtastic.

Le relais repose surtout sur les répéteurs. Les annonces de position sont peu fréquentes dans le firmware standard, et la télémétrie GPS est souvent demandée à la main. Ce comportement convient mal à un suivi serré d’équipe mobile. MeshCore reste intéressant pour la messagerie et pour des répéteurs bien placés.

La remontée vers un outil de supervision est en général unidirectionnelle via un observateur MQTT. L’envoi vers le réseau passe par un companion USB, Bluetooth ou TCP.

## Fréquence, puissance, cycle utile

En France, le mesh grand public visé ici utilise la bande 868 MHz, sans licence radioamateur, dans les limites de puissance et de cycle utile applicables. La limite souvent rappelée sur 869,4–869,65 MHz est 500 mW et 10 % de cycle utile. Le firmware doit conserver cette limite.

Un envoi de position toutes les 5 secondes, multiplié par des dizaines de nœuds, sature le canal. Pour un DPS, un ordre de grandeur plus réaliste est 30 à 60 secondes pour une équipe à pied, plus serré seulement pour un véhicule ou une alerte. Les valeurs exactes seront mesurées sur le terrain avant d’être figées dans la documentation d’emploi.

La portée d’environ 2 km en vue directe, et un plafond d’une centaine de nœuds, sont des ordres de grandeur. Le relief, les bâtiments et le réglage radio changent le résultat.

## Réseau privé

Un DPS, un exercice communal ou une équipe citoyenne utilisent un canal dédié, hors du mesh public. Le mesh communautaire apporte de la couverture, et aussi du trafic étranger, des positions floues et du bruit. Le broker du poste est local et privé.

## APRS et LoRa APRS

L’APRS classique, en France, est le 144,800 MHz en AX.25 à 1200 bauds. Le LoRa APRS européen est le 433,775 MHz.

Les deux relèvent du service d’amateur : certificat d’opérateur, indicatif, et interdiction de brouiller le sens des transmissions. Un bénévole sans licence ne peut pas émettre. Une association peut recevoir. L’émission reste sous la responsabilité d’un titulaire.

Le LoRa APRS n’est pas Meshtastic, même si les deux utilisent une modulation LoRa. Un module 868 MHz ne fait pas du LoRa APRS français.

Le pont acceptable, s’il est ajouté plus tard, reste étroit : positions en clair, liste blanche d’indicatifs, journal, et aucune recopie d’un canal mesh chiffré vers la bande amateur.

## Ce que le mesh transporte

- positions ;
- statuts courts ;
- alertes ;
- signalements codés, avec famille, type, gravité, position et indicatif ;
- waypoints Meshtastic pour chaque signalement enregistré, avec la position, en plus du texte `SIG` ;
- suppression d’un waypoint, même identifiant et `expire` à 1, plus le texte `SIGDEL`, lorsqu’un signalement est désactivé ;
- messages brefs, avec accusé ;
- points d’intérêt utiles au dispositif.

La voix reste sur la radio. Un bilan patient, une photo ou une conversation longue saturent le canal et sortent du périmètre de la première version.

Le texte `SIG` et le waypoint partent sur le canal MeshOP, `MeshOP-sign` tant qu’aucun autre canal n’a été choisi. La désactivation d’un signalement renvoie sur ce même canal le même waypoint, avec `expire` à 1, pour que les clients le retirent, et le texte `SIGDEL` suivi du numéro. Le point n’est pas renommé. Les waypoints MeshOP ne sont pas verrouillés : un client qui ignore les mises à jour d’un waypoint verrouillé, comme l’application Apple actuelle, peut alors appliquer `expire` à 1 et retirer le point. MeshOP répète `expire` à 1 quelques secondes plus tard. Si le waypoint d’origine d’un signalement déjà désactivé revient sur le mesh, MeshOP renvoie la suppression, pour que le point ne reste pas sur les clients. **Envoyer tous les waypoints** renvoie les waypoints des signalements actifs sur ce canal, et répète la suppression des signalements désactivés. Ce canal doit être présent sur le M7. MeshOP n’en crée pas un s’il manque. La carte MeshOP et le terminal `/terrain` placent le signalement. La cartographie MUI actuelle du T-Deck dessine les nœuds qui ont une position. Elle ne trace pas encore les waypoints sur cette carte : le firmware Meshtastic UI n’a pas encore cette couche. Le texte du signalement reste lisible dans le canal. Les applications téléphone Meshtastic affichent un waypoint. Une équipe voit le point sur le terminal MeshOP `/terrain`.

## Matériel

MeshOP ne fabrique pas de balise. Le projet documente un kit de matériel du commerce, flashé avec les firmwares officiels. Voir [KIT.md](KIT.md). Ne pas fourcher le firmware au départ.
