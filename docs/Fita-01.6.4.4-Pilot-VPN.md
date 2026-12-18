# Fita 01.6.4.4 — Adaptació del servei VPN al model comú d'avaluació

**Projecte:** LGT-TIC-Supervisor · **Data:** 18/12/2026  
**Estat:** validació tècnica completada; documentació i commit pendents d'incorporació.

## 1. Objectiu i abast

Adaptar el primer servei al model comú de cinc severitats (NORMAL, LOW, MEDIUM, HIGH, CRITICAL), mantenint temporalment el contracte de tres colors del nucli i MQTT. El pilot VPN estableix el patró per a Docker, RRE, ZFS, Proxmox, Eines i PC Asterix. No s'ha modificat el servei de producció ni s'ha provocat una fallada real de Headscale.

## 2. Decisions de disseny

La taula sintetitza les decisions aprovades durant el treball; no és una transcripció literal de les actes originals.

| ID | Decisió |
|---|---|
| D01 | Reutilitzar el model comú d'avaluació. |
| D02 | Centralitzar les regles i els llindars. |
| D03 | Limitar els avaluadors específics a la interpretació del servei. |
| D04 | Separar disponibilitat, qualitat i severitat. |
| D05 | Fer una migració incremental. |
| D06 | Incorporar un adaptador temporal. |
| D07 | Modificar els collectors només quan sigui imprescindible. |
| D08 | Revisar individualment les severitats de cada servei. |
| D09 | Utilitzar l'agregació i les incidències comunes. |
| D10 | Homogeneïtzar els identificadors de mètrica. |
| D11 | No convertir dades absents en zeros. |
| D12 | Preservar el contracte MQTT durant la migració. |
| D13 | Incorporar ServiceEvaluation. |
| D14 | No forçar cinc severitats per a totes les mètriques. |
| D15 | Eliminar la configuració de latència VPN no utilitzada. |
| D16 | Corregir el tractament de dades VPN absents o invàlides. |
| D17 | Ajornar la refactorització general de l'adquisició parcial. |
| D18 | Incorporar la qualitat a la conversió de l'estat global antic. |
| D19 | Centralitzar la conversió a compatibility.py. |
| D20 | Mantenir l'estructura del payload MQTT. |
| D21 | Eliminar la lògica antiga d'avaluació VPN. |
| D22 | No generar incidències de severitat artificials per dades invàlides. |
| D23 | Interpretar health=fail com a CRITICAL. |
| D24 | Acceptar HTTP 500 de /health només quan el cos confirma status=fail. |
| D25 | Propagar els errors d'adquisició no reconeguts, amb l'excepció D26. |
| D26 | Preservar la fallada confirmada encara que fallin les consultes complementàries. |
| D27 | Simular les fallades a les proves, sense provocar una interrupció real. |
| D28 | Eliminar l'import duplicat de EvaluationQuality. |
| D29 | Eliminar la dependència posicional de les regles en els missatges. |
| D30 | Mantenir la construcció del motor per cicle fins a adaptar el nucli. |
| D31 | No generalitzar encara el criteri de disponibilitat. |
| D32 | Mantenir el tractament de PENDING fins a la revisió temporal i global. |
| D33 | No ampliar innecessàriament l'adaptador temporal. |
| D34 | Utilitzar identificadors estables i instàncies diferenciades. |
| D35 | No introduir abstraccions sense una necessitat demostrada. |

## 3. Components comuns

- `evaluation/models.py`: incorpora `ServiceEvaluation`, amb identificador del servei, resultats individuals i resum.
- `evaluation/summary.py`: incorpora `build_incidents`, `build_summary` i `build_service_evaluation`.
- `evaluation/compatibility.py`: conversió temporal de severitats, estats, incidències i resultat del servei.
- `evaluation/__init__.py`: exporta els nous components permanents; l'adaptador queda fora de la interfície pública.
- `evaluation/rules.py` i `evaluation/evaluator.py`: es reutilitzen sense modificacions en aquest pilot.

El resum agrega la màxima severitat de les mètriques avaluades. Les dades invàlides afecten la qualitat, però no generen per si soles incidències d'anomalia. Les mètriques sense regla no penalitzen la qualitat. PENDING compta actualment com a vàlid a efectes de qualitat; la seva semàntica global queda pendent de revisió.

### Compatibilitat temporal

| Condició | Estat antic |
|---|---|
| NORMAL, GOOD, disponible | verd |
| NORMAL, PARTIAL, disponible | groc |
| LOW o MEDIUM, qualitat GOOD o PARTIAL, disponible | groc |
| HIGH o CRITICAL | vermell |
| No disponible, severitat indeterminada o qualitat INSUFFICIENT | vermell |

Una mètrica INVALID_DATA es representa com a vermell en el contracte antic, sense crear una incidència artificial. Les mètriques no avaluades restants es representen com a none. Aquesta conversió és temporal.

## 4. Adaptació VPN

| Mètrica | Regla |
|---|---|
| `vpn.headscale.health` | pass → NORMAL; fail → CRITICAL; altres valors → INVALID_DATA quan la regla està activa |
| `vpn.nodes.active` | CRITICAL si el recompte és inferior a minim_actius; NORMAL altrament, si és vàlid |
| `vpn.nodes.inactive` | Informativa, sense regla |
| `vpn.headscale.version` | Informativa, sense regla |

El mínim de nodes actius és configurable, amb valor per defecte 1. El motor utilitza un llindar inferior inclusiu de minim_actius − 1, aplicat només a recomptes enters no negatius. La configuració de latència no utilitzada s'ha eliminat.

L'avaluador es divideix en `construir_regles_vpn`, `avaluar_servei_vpn` i `avaluar_vpn` (adaptador temporal). Els missatges d'incidència específics es construeixen sense dependre de la posició de les regles.

## 5. Integritat de l'adquisició i fallades Headscale

Una llista de nodes buida vàlida produeix recomptes zero. Una llista absent, malformada o amb camps online no booleans produeix recomptes desconeguts (None).

El collector reconeix HTTP 500 de /health amb cos JSON status=fail. En aquest cas conserva la fallada confirmada i intenta adquirir versió i nodes; els errors OSError o ValueError de les consultes complementàries es tradueixen en dades desconegudes. Altres errors no es capturen indiscriminadament. Amb salut normal es manté la propagació dels errors de consulta. No es tracta qualsevol HTTP 500 o 503 com una fallada de salut confirmada.

| Escenari | Severitat | Qualitat | Incidències |
|---|---|---|---|
| pass i nodes suficients | NORMAL | GOOD | 0 |
| fail i nodes suficients | CRITICAL | GOOD | 1 |
| fail i nodes desconeguts | CRITICAL | PARTIAL | 1 |
| fail i nodes insuficients | CRITICAL | GOOD | 2 |
| salut desconeguda i nodes suficients | NORMAL | PARTIAL | 0 |
| salut i nodes desconeguts | Indeterminada | INSUFFICIENT | 0 |

La disponibilitat indica adquisició d'informació, no salut del servei. La comprovació provisional VPN considera disponible un diccionari no buit; no s'ha generalitzat aquest criteri.

## 6. Validació

| Conjunt | Proves superades |
|---|---:|
| Inicial global | 721 |
| Components comuns, control intermedi | 853 |
| Collector VPN final | 58 |
| Avaluador VPN | 99 |
| Compatibilitat | 88 |
| Aïllament i integració del nucli | 33 |
| Global final | 1.049 |

Increment global: 328 proves (45,5%). Darrera execució global: 0,85 s. Compilació, verificació de dependències i git diff --check correctes en les validacions reportades. Les dues proves integrals HTTP simulades cobreixen el recorregut collector–avaluador–adaptador; les proves del nucli cobreixen separadament la integració amb l'orquestració.

### Validació real

Headscale v0.27.1+dirty; salut pass; 3 nodes actius i 6 inactius; disponible True; severitat NORMAL; qualitat GOOD; 0 incidències; estat antic verd. El resultat coincideix amb la validació anterior als canvis de tractament de fallades. No es van fer publicacions MQTT en aquest diagnòstic.

## 7. Patró de migració consolidat

1. Auditar collector, avaluador i configuració.
2. Identificar mètriques, instàncies, regles i severitats.
3. Adaptar configuració i collector només si és necessari.
4. Implementar construcció de regles, avaluació comuna i adaptador temporal.
5. Afegir proves unitàries i d'integració, incloent dades invàlides i límits.
6. Validar amb dades reals i executar la bateria global.

No duplicar comparacions, agregació ni conversió de severitats. No ampliar l'abast funcional sense justificació. Preservar el contracte actual fins a l'adaptació del nucli.

## 8. Pendents i continuació

La subfita VPN està tècnicament validada. Resta incorporar aquest document i fer el commit. La migració global, la revisió de PENDING i disponibilitat, el cicle de vida del motor i la retirada de l'adaptador temporal continuen pendents. La fallada real de Headscale no s'ha provocat: la validació d'aquest escenari és simulada.

Proper pas: Fita 01.6.4.5 — Adaptació de l'avaluador Docker.
