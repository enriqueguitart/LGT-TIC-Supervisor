# Fita 01.6.4.8 — Adaptació de l'avaluador Proxmox al model comú

## Objectiu

Migrar l'avaluació de Proxmox als cinc nivells de severitat del Supervisor LagaliaTIC, mantenint el contracte legacy i prioritzant la simplicitat i el manteniment.

## Implementació

L'avaluador `evaluators/proxmox.py` reutilitza el motor comú de regles, l'agregació i els adaptadors de compatibilitat. Una única funció interna genera l'avaluació comuna i el resultat legacy. Es manté `avaluar_proxmox()` i s'incorpora `avaluar_servei_proxmox()`.

La configuració `conf/serveis/proxmox.yaml` incorpora els quatre llindars següents (inclusius):

| Mètrica | LOW | MEDIUM | HIGH | CRITICAL |
|---|---:|---:|---:|---:|
| CPU (%) | 80 | 90 | 95 | 99 |
| Memòria node i CT (%) | 80 | 90 | 95 | 99 |
| Temperatura (°C) | 70 | 80 | 85 | 95 |
| Storage (%) | 80 | 85 | 90 | 95 |

Per sota de LOW, el resultat és NORMAL. LOW i HIGH preserven les transicions legacy originals. Els nous llindars són criteris operatius, no límits certificats del maquinari.

## Criteris funcionals

- Node online: NORMAL; estat textual no online: CRITICAL.
- VM i CT en execució: estat normal; estat textual anòmal: HIGH; aturats: NOT_APPLICABLE.
- La memòria de les VM i l'uptime són informatius. La memòria dels CT en execució s'avalua quan està habilitada.
- Storage habilitat i inactiu: HIGH; habilitat i actiu: avaluació de l'ocupació; deshabilitat: NOT_APPLICABLE.
- Temperatura absent: NOT_APPLICABLE.
- Dades avaluables invàlides: INVALID_DATA, sense severitat artificial. La interfície legacy les indica en vermell.
- Inventari de nodes buit: servei no disponible, qualitat INSUFFICIENT i estat legacy vermell.

## Compatibilitat i abast

Es conserva l'estructura de les mètriques i del resultat legacy (`estat`, `incidencies`, `metriques`). No es modifica el collector, el nucli, MQTT ni Discovery. NORMAL correspon a verd, LOW i MEDIUM a groc, HIGH i CRITICAL a vermell.

No s'introdueixen mòduls, fitxers de proves ni dependències noves. El canvi inicial de l'avaluador i el YAML suma 284 insercions i 289 eliminacions.

## Validació

- Proves existents del collector i l'avaluador: 45 superades.
- Vuit casos addicionals al fitxer de proves existent: cinc severitats, storage deshabilitat, qualitat parcial i absència de nodes.
- Validació global: 3.859 proves superades en 3,63 segons.
- Comprovació de dependències, compilació i `git diff --check` correctes.

## Limitacions pendents

Es conserva el contracte actual del collector, inclosos els zeros per defecte en determinades dades absents. No es pot distingir una temperatura no configurada d'una lectura fallida quan el collector retorna None. No s'ha introduït validació exhaustiva de les estructures internes. La validació operativa amb Proxmox, MQTT i Home Assistant queda per a la implantació.
