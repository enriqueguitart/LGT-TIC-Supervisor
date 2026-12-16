from datetime import datetime, timezone


def avaluar_eines(recollida, config, marcar):

    informacio = {
        "estat": "verd",
        "disponible": False,
        "resultat": None,
        "darrera_execucio": None,
        "antiguitat_hores": None,
        "total": 0,
        "correctes": 0,
        "errors": 0,
        "eines": {},
    }

    if not config.get("enabled", True):
        informacio["estat"] = "none"
        return informacio

    prioritats = {
        "verd": 0,
        "groc": 1,
        "vermell": 2,
    }

    def incidencia(nivell, missatge):
        if prioritats[nivell] > prioritats[informacio["estat"]]:
            informacio["estat"] = nivell

        marcar(nivell, missatge)

    if not recollida.get("disponible"):
        incidencia(
            "vermell",
            "No es pot llegir l'estat de les eines",
        )
        return informacio

    dades = recollida.get("dades", {})
    freshness = config.get("freshness", {})
    warning = freshness.get("warning_hours", 30)
    critical = freshness.get("critical_hours", 48)

    ara = datetime.now(timezone.utc)

    def antiguitat(data):
        moment = datetime.fromisoformat(
            data.replace("Z", "+00:00")
        )

        if moment.tzinfo is None:
            raise ValueError("Data sense zona horaria")

        hores = (
            ara - moment.astimezone(timezone.utc)
        ).total_seconds() / 3600

        if hores < -0.1:
            raise ValueError("Data futura")

        return max(0, hores)

    def nivell_antiguitat(hores):
        if hores >= critical:
            return "vermell"

        if hores >= warning:
            return "groc"

        return "verd"

    try:
        eines = dades["eines"]
        resultat = dades["resultat"]
        darrera_execucio = dades["darrera_execucio"]

        if not isinstance(eines, dict) or not eines:
            raise ValueError("Inventari incorrecte")

        if resultat not in ("ok", "parcial", "error"):
            raise ValueError("Resultat desconegut")

        hores = antiguitat(darrera_execucio)

        informacio.update({
            "disponible": True,
            "resultat": resultat,
            "darrera_execucio": darrera_execucio,
            "antiguitat_hores": round(hores, 2),
            "total": len(eines),
        })

        nivell = nivell_antiguitat(hores)

        if nivell != "verd":
            incidencia(
                nivell,
                f"Sincronitzador d'eines: "
                f"darrera execucio fa {hores:.1f} hores",
            )

        for identificador, eina in eines.items():

            nom = eina["nom"]
            resultat_eina = eina["resultat"]
            darrera_copia = eina.get(
                "darrera_copia_correcta"
            )

            if resultat_eina not in ("ok", "error"):
                raise ValueError("Resultat incorrecte")

            if resultat_eina == "ok":
                informacio["correctes"] += 1
            else:
                informacio["errors"] += 1

            hores_eina = None
            nivell_eina = "verd"

            if not darrera_copia:
                nivell_eina = "vermell"

                incidencia(
                    "vermell",
                    f"{nom}: sense cap copia correcta",
                )

            else:
                hores_eina = antiguitat(darrera_copia)

                nivell_eina = nivell_antiguitat(
                    hores_eina
                )

                if nivell_eina != "verd":
                    incidencia(
                        nivell_eina,
                        f"{nom}: darrera copia correcta "
                        f"fa {hores_eina:.1f} hores",
                    )

            if resultat_eina == "error":

                if nivell_eina == "verd":
                    nivell_eina = "groc"

                incidencia(
                    nivell_eina,
                    f"{nom}: error de sincronitzacio",
                )

            informacio["eines"][identificador] = {
                "nom": nom,
                "versio": eina.get("versio"),
                "resultat": resultat_eina,
                "estat": nivell_eina,
                "darrera_copia_correcta": darrera_copia,
                "antiguitat_hores": (
                    round(hores_eina, 2)
                    if hores_eina is not None
                    else None
                ),
                "canvis": eina.get("canvis"),
            }

        if informacio["errors"] == 0:
            resultat_calculat = "ok"

        elif informacio["correctes"] == 0:
            resultat_calculat = "error"

        else:
            resultat_calculat = "parcial"

        if resultat != resultat_calculat:
            raise ValueError("Resultat inconsistent")

        resum = dades["resum"]

        for camp in ("total", "correctes", "errors"):
            if resum[camp] != informacio[camp]:
                raise ValueError("Resum inconsistent")

        if resultat == "error":
            incidencia(
                "vermell",
                "Error global de sincronitzacio d'eines",
            )

        elif resultat == "parcial":
            incidencia(
                "groc",
                "Sincronitzacio parcial de les eines",
            )

    except (ValueError, TypeError, KeyError, AttributeError):
        informacio["disponible"] = False
        informacio["resultat"] = None
        informacio["darrera_execucio"] = None
        informacio["antiguitat_hores"] = None
        informacio["total"] = 0
        informacio["correctes"] = 0
        informacio["errors"] = 0
        informacio["eines"] = {}

        incidencia(
            "vermell",
            "Fitxer d'estat de les eines invalid",
        )

    return informacio

