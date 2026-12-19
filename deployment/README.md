# Implantació de LagaliaTIC

Seguint el procediment de LagaliaNET, Asterix construeix releases i el CT-120
(192.168.10.120) executa el Supervisor a partir dels wheels, sense repositori Git.

## Estructura

- `deployment/scripts/`: construcció, instal·lació/activació i rollback.
- `deployment/systemd/`: unitat independent del Supervisor.
- `releases/`: arxius generats (exclosos de Git).

Cada `lagaliatic-VERSIÓ.tar.gz` conté `manifest.yaml`, `wheels/` i
`requirements/supervisor.txt`. El manifest registra el commit, la versió i
el SHA256 del wheel propi. L'arxiu té un SHA256 extern. Les dependències
fixades es descarreguen com a wheels per CPython 3.14 i Linux amd64 i
es valida una instal·lació offline abans d'empaquetar. La versió de release
és independent de la versió del paquet Python.

## Construcció a Asterix

Amb l'arbre Git net i uv/Python 3.14.10 disponibles:

```bash
deployment/scripts/build-release.sh 0.1.0
```

## Preparació inicial del CT-120 (manual, una sola vegada)

Abans d'executar el desplegament:

- Verificar l'intèrpret existent
  `/opt/lagalianet/python/cpython-3.14-linux-x86_64-gnu/bin/python3.14`.
  No es modifica l'intèrpret ni la instal·lació de LagaliaNET.
- Crear `/opt/lagaliatic/packages` i `/opt/lagaliatic/releases`, propietat de root.
- Crear l'usuari i grup dedicats `lgt-tic-supervisor`, sense shell interactiu,
  amb home `/var/lib/lagaliatic`.
- Preparar `/etc/lagaliatic/supervisor/conf/serveis/` i el fitxer
  `/etc/lagaliatic/supervisor/credentials.env`, amb les credencials de
  publicació a HA-dev i les d'adquisició que corresponguin.
  Directoris root:lgt-tic-supervisor 0750; fitxers 0640.
- Preparar les claus SSH del servei i `/var/lib/lagaliatic/.ssh/known_hosts`
  amb les claus públiques de servidor verificades de Proxmox i PC Asterix.
  El collector exigeix StrictHostKeyChecking=yes. Les rutes de claus del
  fitxer de credencials han de ser les del CT-120.
- Instal·lar la unitat dedicada a `/etc/systemd/system/` i executar
  `systemctl daemon-reload`. No arrencar ni activar automàticament encara.

No es copien credencials, claus ni configuració activa dins de la release.
La unitat fixa el broker de publicació a 192.168.10.20:1883, el namespace
de desenvolupament i el client ID de LagaliaTIC, amb Discovery desactivat.
Aquesta configuració precedeix el fitxer d'entorn (load_dotenv no sobreescriu
les variables existents). No afecta el broker d'adquisició.

## Instal·lació i activació

Des d'Asterix, una vegada preparat el CT-120:

```bash
deployment/scripts/deploy-release.sh 0.1.0
```

Transfereix, verifica i instal·la offline la release. No canvia current,
no atura serveis ni publica MQTT.

Aturar només la instància de proves de LGT-TIC-Supervisor a Asterix abans
de l'activació, ja que utilitza el mateix MQTT client ID. No aturar
HN-Supervisor ni LagaliaNET.

```bash
deployment/scripts/deploy-release.sh 0.1.0 --activate
```

Valida les configuracions externes i el broker sense publicar; activa
la release i comprova l'estat de systemd. En cas de fallada, restaura
la release anterior, si existeix. En la primera activació deixa el
servei aturat. La comprovació d'estat no substitueix la verificació
de tots els collectors i de les publicacions a HA-dev.

Després de validar funcionalment els cicles, habilitar l'arrencada
automàtica del servei dedicat al CT-120.

## Rollback

```bash
deployment/scripts/rollback-release.sh
```

Requereix una release anterior conservada. Només afecta el servei
lgt-tic-supervisor i els enllaços current i previous de LagaliaTIC.
Les actualitzacions no modifiquen la configuració, les credencials
ni la unitat systemd. Conservar les releases activa i anterior.
