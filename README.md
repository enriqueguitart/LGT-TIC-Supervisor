# LGT-TIC-Supervisor

## Descripció

Sistema de supervisió de la infraestructura i els serveis TIC de Lagalia, integrat dins del projecte LagaliaTIC.

LGT-TIC-Supervisor evoluciona a partir de l'anterior HN-Supervisor, amb l'objectiu de consolidar el programari, modernitzar l'entorn de desenvolupament i homogeneïtzar els criteris de supervisió amb LagaliaNET.

## Objectius

- Supervisió de la infraestructura de virtualització Proxmox.
- Supervisió de contenidors i serveis Docker.
- Supervisió dels sistemes d'emmagatzematge ZFS.
- Supervisió dels sistemes RRE.
- Supervisió dels serveis VPN.
- Supervisió dels equips TIC.
- Homogeneïtzació dels cinc nivells de supervisió.
- Publicació dels estats i incidències mitjançant MQTT.
- Integració amb Home Assistant.

## Estructura

- `docs/` — Documentació del projecte.
- `HA/` — Configuració i integració amb Home Assistant.
- `hardware/` — Documentació i dissenys de maquinari.
- `recursos/` — Recursos i materials de suport.
- `software/conf/` — Configuració del Supervisor.
- `software/scripts/` — Scripts de diagnòstic i utilitats.
- `software/src/lgt_tic_supervisor/` — Codi font.
- `software/tests/` — Proves automatitzades.

## Entorn de desenvolupament

- Python 3.14.
- uv.
- pytest.
- Git.
- Antigravity.

El projecte Python està ubicat al directori `software/`.

## Preparació de l'entorn

Des del directori `software/`:

```bash
uv sync
```

## Execució de les proves

```bash
uv run pytest
```

## Estat

En desenvolupament.

Actualment en fase de recuperació, revisió i modernització del programari de l'HN-Supervisor.

El servei HN-Supervisor existent es manté operatiu en producció fins a la validació i el desplegament de la nova aplicació.
