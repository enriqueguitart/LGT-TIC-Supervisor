# Fita 01.6.4.7 — Adaptació de l’avaluador PC Asterix al model comú

**Projecte:** LGT-TIC-Supervisor  
**Estat:** desenvolupament i validació tècnica completats; implantació pendent.

## Objectiu

Migrar l’avaluació de PC Asterix al model comú de cinc nivells (NORMAL, LOW, MEDIUM, HIGH i CRITICAL), mantenint la funcionalitat existent i la compatibilitat amb el Supervisor i Home Assistant.

## Implementació

- Reutilització del motor de regles, el tractament temporal i l’agregació comuns, amb separació entre severitat, qualitat i disponibilitat.
- Adaptació de temperatures, backups Kopia i sincronització d’eines, respectant els indicadors d’activació de la configuració.
- Referència temporal UTC única per a cada avaluació.
- Interfície comuna `avaluar_servei_pc` i adaptador legacy `avaluar_pc`.
- Conservació del contracte MQTT, dels topics i dels 13 sensors Discovery. Correcció de la plantilla de versió Kopia quan el camp és absent.

## Llindars

Els llindars són inclusius i creixents. Es preserven les transicions de color legacy originals; els nous nivells intermedis són criteris de supervisió configurables, no límits certificats pel fabricant.

| Mètrica | Unitat | LOW | MEDIUM | HIGH | CRITICAL |
|---|---|---:|---:|---:|---:|
| CPU Package | °C | 80 | 90 | 100 | 105 |
| NVMe | °C | 60 | 65 | 70 | 80 |
| ACPI | °C | 50 | 55 | 60 | 70 |
| Frescor Kopia | h | 6 | 7 | 8 | 12 |
| Execució i còpies d’eines | h | 30 | 36 | 48 | 72 |

Kopia selecciona el snapshot vàlid més recent de cada origen identificat dinàmicament. Els registres invàlids afecten la qualitat de les dades sense descartar els snapshots vàlids. Una llista buida vàlida es considera HIGH.

La sincronització d’eines valida la coherència de l’inventari, els comptadors i les dates. Un resultat global parcial és MEDIUM; un error global o l’absència de còpia correcta és HIGH. Un error individual de sincronització és MEDIUM. Es manté la tolerància temporal de sis minuts per a les eines; Kopia no admet dates futures.

## Compatibilitat i publicació

NORMAL es projecta a verd, LOW i MEDIUM a groc, HIGH i CRITICAL a vermell. Les dades invàlides i la disponibilitat es tracten separadament; la projecció legacy conserva els estats degradats. Les mètriques deshabilitades es representen com a no aplicables (`none`).

Es mantenen els camps `estat`, `incidencies`, `metriques`, `informacio`, `kopia` i `timestamp` del payload MQTT. El constructor admet l’absència de dades Kopia. Els camps informatius `versio` i `canvis` de les eines es converteixen a nul quan tenen un tipus invàlid, sense alterar l’avaluació.

El publisher compartit utilitza `allow_nan=False` per rebutjar JSON amb valors numèrics no finits abans d’establir la connexió MQTT. Jinja2 s’utilitza únicament com a dependència de desenvolupament per validar les plantilles Discovery.

## Validació

| Comprovació | Resultat |
|---|---|
| Proves globals | 3.851 superades (3,55 s en l’última execució) |
| Discovery PC Asterix | 408 superades |
| Avaluador PC Asterix | 115 superades |
| Motor del Supervisor | 100 superades |
| MQTT | 47 superades |
| Dependències, compilació i comprovació Git | Correctes en la validació conjunta |
| JSON estricte sense connexió MQTT | Correcte |
| Construcció del payload sense dades | Correcte |
| Camps informatius invàlids de les eines | Correcte |

Les proves específiques formen part del total global. La publicació MQTT s’ha validat amb clients simulats i les plantilles amb Jinja2, no amb una instància real de Home Assistant.

## Limitacions i continuïtat

- Validació operativa amb el broker i Home Assistant pendent de la implantació.
- No es detecta la desaparició d’un origen Kopia si no existeix un inventari esperat.
- Un valor no finit en el document Kopia original pot provocar el rebuig de la publicació. No s’introdueix un normalitzador genèric mentre no hi hagi una necessitat operativa demostrada.

Es dona per finalitzada l’adaptació tècnica. Els desenvolupaments següents prioritzaran simplicitat, eficiència, llegibilitat i proporcionalitat, reutilitzant els components existents i limitant les proves i la documentació al valor que aporten.
