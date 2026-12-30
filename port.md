# Ports MeshOP

Cette fiche liste les ports utilisés par le poste. Le détail d’installation est dans [docs/INSTALLATION.md](docs/INSTALLATION.md). Les identifiants sont dans `mdp.md`, fichier local non destiné au dépôt.

## Ports du conteneur

| Usage | Port machine | Port dans le conteneur | Protocole | Sens |
|---|---|---|---|---|
| Interface web et API | 80 | 8080 | HTTP | Navigateur vers `http://meshop.local` |
| Interface web et API, accès de secours | 8765 | 8080 | HTTP | Navigateur vers MeshOP si le port 80 n’est pas utilisable |
| Annonce du nom `meshop.local` | 5353 | — | UDP mDNS | Appareils du réseau local vers le PC |
| Broker MQTT privé MeshOP | 1884 | 1883 | MQTT | Passerelle ou client vers le broker du poste |

Le port web 8765 évite 8080 et 8090, déjà pris sur cette machine par d’autres applications locales. Le port 80 permet d’ouvrir le poste sans numéro de port.

Le port MQTT 1884 évite 1883, déjà pris sur cette machine par un autre broker Mosquitto. MeshOP n’utilise pas ce broker externe.

## Ports joints par MeshOP, hors conteneur

| Usage | Port | Protocole | Sens |
|---|---|---|---|
| API téléphone de l’Elecrow ThinkNode M7 | 4403 | TCP | MeshOP vers le M7, sur le réseau local |
| Extraction cartographique Protomaps | 443 | HTTPS | MeshOP vers Internet, uniquement pour préparer une zone |

Le M7 n’est pas publié par Docker. Le conteneur ouvre lui-même `adresse-du-M7:4403`. Un seul client TCP peut tenir cette liaison.

Un nœud Meshtastic en USB n’utilise pas de port TCP. Le conteneur ouvre le périphérique série, souvent `/dev/ttyUSB0` ou `/dev/ttyACM0` dans le conteneur Linux, à 115200 bauds. Ce périphérique doit être mappé, par exemple avec `docker-compose.usb.yml`. Sous Windows, un port COM n’est utilisable que s’il apparaît ainsi dans le conteneur.

## Ports volontairement absents

- Pas de MQTT public Meshtastic.
- Pas d’exposition Internet du poste.
- Pas de broker MeshOP sur 1883 tant qu’un autre Mosquitto occupe déjà ce port sur la machine.

## Vérifier

```bash
docker compose ps
```

L’interface répond sur `http://meshop.local`. L’accès de secours est `http://127.0.0.1:8765`. Sous Windows, `localhost` peut être intercepté par WSL en IPv6. Depuis un autre appareil du même réseau local, elle répond sur `http://meshop.local`, ou sur `http://ADRESSE-IP-DU-PC`, si le pare-feu autorise les ports TCP 80 et 8765 et le port UDP 5353 en entrée sur le réseau privé. Le script `scripts/nom-local.ps1` démarre l’annonce du nom. Le broker MeshOP répond sur `localhost:1884`, avec le compte indiqué dans `mdp.md`.
