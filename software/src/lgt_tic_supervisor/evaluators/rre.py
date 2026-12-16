from datetime import datetime, timezone


def avaluar_rre(dades, config):
    """Avalua l'estat del repositori de recuperació extern."""

    estat_global = "verd"
    incidencies = []
    metriques = {}

    def marcar(nivell, missatge):
        nonlocal estat_global

        prioritats = {
            "verd": 0,
            "groc": 1,
            "vermell": 2,
        }

        if prioritats[nivell] > prioritats[estat_global]:
            estat_global = nivell

        incidencies.append({
            "nivell": nivell,
            "missatge": missatge,
        })

    # ---------------------------------------------------------
    # RESULTAT TÈCNIC DEL BACKUP
    # ---------------------------------------------------------

    exit_code = dades.get("exit_code")
    exit_motiu = dades.get("exit_motiu")

    if exit_code == 0:
        estat_backup = "verd"

    elif exit_code in (70, 130):
        estat_backup = "groc"

        marcar(
            "groc",
            (
                f"Backup RRE no completat "
                f"(exit_code {exit_code})"
            ),
        )

    else:
        estat_backup = "vermell"

        marcar(
            "vermell",
            (
                f"Error en backup RRE "
                f"(exit_code {exit_code})"
            ),
        )

    metriques["backup"] = {
        "valor": exit_code,
        "unitat": None,
        "estat": estat_backup,
        "motiu": exit_motiu,
    }

    # ---------------------------------------------------------
    # FRESCOR DEL RESULTAT
    # ---------------------------------------------------------

    timestamp = dades.get("timestamp")

    if not timestamp:
        estat_frescor = "vermell"

        marcar(
            "vermell",
            "El resultat RRE no conté timestamp",
        )

        metriques["frescor"] = {
            "valor": None,
            "valor_formatat": None,
            "unitat": "h",
            "estat": estat_frescor,
            "timestamp": None,
        }

    else:
        try:
            moment = datetime.strptime(
                timestamp,
                "%Y-%m-%dT%H:%M:%S%z",
            )

            ara = datetime.now(timezone.utc)

            antiguitat = (
                ara - moment.astimezone(timezone.utc)
            ).total_seconds() / 3600

            freshness = config["freshness"]

            warning_hours = freshness["warning_hours"]
            critical_hours = freshness["critical_hours"]

            if antiguitat >= critical_hours:
                estat_frescor = "vermell"

                marcar(
                    "vermell",
                    (
                        f"Últim backup RRE fa "
                        f"{antiguitat:.1f} hores"
                    ),
                )

            elif antiguitat >= warning_hours:
                estat_frescor = "groc"

                marcar(
                    "groc",
                    (
                        f"Últim backup RRE fa "
                        f"{antiguitat:.1f} hores"
                    ),
                )

            else:
                estat_frescor = "verd"

            metriques["frescor"] = {
                "valor": round(antiguitat, 1),
                "valor_formatat": (
                    f"{antiguitat:.1f} h"
                ),
                "unitat": "h",
                "estat": estat_frescor,
                "timestamp": timestamp,
            }

        except (ValueError, TypeError, KeyError) as exc:
            estat_frescor = "vermell"

            marcar(
                "vermell",
                f"Timestamp RRE invàlid: {exc}",
            )

            metriques["frescor"] = {
                "valor": None,
                "valor_formatat": None,
                "unitat": "h",
                "estat": estat_frescor,
                "timestamp": timestamp,
            }

    # ---------------------------------------------------------
    # ESTAT GLOBAL
    # ---------------------------------------------------------

    metriques["estat"] = {
        "valor": estat_global,
        "unitat": None,
        "estat": estat_global,
    }

    return {
        "estat": estat_global,
        "incidencies": incidencies,
        "metriques": metriques,
    }

