# Ports MeshOP

Cette fiche liste les ports utilisés par le poste. Le détail d’installation est dans [docs/INSTALLATION.md](docs/INSTALLATION.md). Les identifiants sont dans `mdp.md`, fichier local non destiné au dépôt.

## Ports du conteneur

| Usage | Port machine | Port dans le conteneur | Protocole | Sens |
|---|---|---|---|---|
| Interface web et API | 8765 | 8080 | HTTP | Navigateur vers MeshOP |
| Broker MQTT privé MeshOP | 1884 | 1883 | MQTT | Passerelle ou client vers le broker du poste |

Le port web 8765 évite 8080 et 8090, déjà pris sur cette machine par d’autres applications locales.

Le port MQTT 1884 évite 1883, déjà pris sur cette machine par un autre broker Mosquitto. MeshOP n’utilise pas ce broker externe.

## Ports joints par MeshOP, hors conteneur

| Usage | Port | Protocole | Sens |
|---|---|---|---|
| API téléphone de l’Elecrow ThinkNode M7 | 4403 | TCP | MeshOP vers le M7, sur le réseau local |
| Extraction cartographique Protomaps | 443 | HTTPS | MeshOP vers Internet, uniquement pour préparer une zone |

Le M7 n’est pas publié par Docker. Le conteneur ouvre lui-même `adresse-du-M7:4403`. Un seul client TCP peut tenir cette liaison.

## Ports volontairement absents

- Pas de MQTT public Meshtastic.
- Pas d’exposition Internet du poste.
- Pas de broker MeshOP sur 1883 tant qu’un autre Mosquitto occupe déjà ce port sur la machine.

## Vérifier

```bash
docker compose ps
```

L’interface répond sur `http://localhost:8765`. Le broker MeshOP répond sur `localhost:1884`, avec le compte indiqué dans `mdp.md`.
