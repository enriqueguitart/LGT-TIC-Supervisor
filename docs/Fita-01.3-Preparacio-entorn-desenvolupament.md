# Fita 01.3 — Preparació de l'entorn de desenvolupament

**Projecte:** LGT-TIC-Supervisor  
**Data:** 15/12/2026  
**Estat:** Validació tècnica completada

## 1. Objectiu

Preparar un entorn de desenvolupament modern, reproduïble i coherent amb els criteris adoptats als projectes de LagaliaNET.

## 2. Situació de partida

L'anterior HN-Supervisor s'executa en un contenidor LXC amb Debian 13 i Python 3.13.5.

El programari no disposa d'un control de versions efectiu i el fitxer requirements.txt està buit.

Les dependències s'han identificat mitjançant l'inventari de l'entorn de producció i l'anàlisi de les importacions del codi font.

## 3. Decisions adoptades

- Creació d'un projecte Python independent.
- Adopció de Python 3.14.
- Gestió de dependències mitjançant uv.
- Utilització de uv_build com a sistema de construcció.
- Organització del codi font mitjançant l'estructura src.
- Incorporació de pytest.
- Separació entre desenvolupament i producció.
- Exclusió de credencials i entorns virtuals del repositori Git.

## 4. Entorn validat

| Component | Versió |
|---|---|
| Python | 3.14.10 |
| uv | 0.13.7 |
| paho-mqtt | 2.2.0 |
| proxmoxer | 2.3.0 |
| python-dotenv | 1.2.4 |
| PyYAML | 6.0.5 |
| requests | 2.34.2 |
| pytest | 9.2.0 |

## 5. Estructura del programari

```text
software/
├── .python-version
├── .venv/
├── conf/
├── pyproject.toml
├── scripts/
├── src/
│   └── lgt_tic_supervisor/
│       └── __init__.py
├── tests/
└── uv.lock
```

## 6. Validacions efectuades

| Validació | Resultat |
|---|---|
| Inicialització del paquet Python | Correcte |
| Creació de l'entorn virtual | Correcte |
| Resolució de dependències | Correcte |
| Importació de biblioteques externes | Correcte |
| Execució del punt d'entrada | Correcte |
| Disponibilitat de pytest | Correcte |
| Coherència del fitxer uv.lock | Correcte |

## 7. Aspectes pendents

- Recuperació del codi font de producció.
- Adaptació de les importacions internes.
- Validació de compatibilitat amb Python 3.14.
- Validació funcional de les noves versions de les dependències.
- Incorporació i execució de les proves automatitzades.
- Revisió de l'arquitectura del Supervisor.

## 8. Conclusions

L'entorn de desenvolupament de LGT-TIC-Supervisor ha estat preparat i validat tècnicament.

El projecte disposa d'una base reproduïble i independent de l'entorn de producció.

La compatibilitat funcional amb el programari de l'anterior HN-Supervisor es validarà durant les fites següents.

No s'ha modificat el servei HN-Supervisor en producció.
