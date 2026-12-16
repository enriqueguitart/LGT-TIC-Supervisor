from datetime import datetime, timezone
from lgt_tic_supervisor.evaluators.eines import avaluar_eines

def avaluar_pc(dades, config):
    estat_global = "verd"
    incidencies = []

    prioritats = {
        "verd": 0,
        "groc": 1,
        "vermell": 2,
    }

    def marcar(nivell, missatge):
        nonlocal estat_global

        if prioritats[nivell] > prioritats[estat_global]:
            estat_global = nivell

        incidencies.append({
            "nivell": nivell,
            "missatge": missatge,
        })

    def avaluar_temperatura(
        valor,
        temperatura_config,
        nom,
    ):
        enabled = temperatura_config.get(
            "enabled",
            True,
        )

        if not enabled:
            return {
                "valor": valor,
                "estat": "verd",
            }

        if valor is None:
            marcar(
                "vermell",
                f"No s'ha pogut obtenir la temperatura {nom}",
            )
            return {
                "valor": None,
                "estat": "vermell",
            }

        warning = temperatura_config.get(
            "warning",
            80,
        )

        critical = temperatura_config.get(
            "critical",
            100,
        )

        if valor >= critical:
            estat = "vermell"
            marcar(
                "vermell",
                (
                    f"Temperatura {nom} crítica: "
                    f"{valor:.1f} °C"
                ),
            )

        elif valor >= warning:
            estat = "groc"
            marcar(
                "groc",
                (
                    f"Temperatura {nom} elevada: "
                    f"{valor:.1f} °C"
                ),
            )

        else:
            estat = "verd"

        return {
            "valor": valor,
            "estat": estat,
        }

    # ---------------------------------------------------------
    # TEMPERATURES
    # ---------------------------------------------------------

    temperatures = dades.get(
        "temperatures",
        {},
    )

    coretemp = temperatures.get(
        "coretemp-isa-0000",
        {},
    )

    cpu_package = coretemp.get(
        "Package id 0",
        {},
    )

    package_temp = cpu_package.get(
        "temp1_input"
    )

    nvme = temperatures.get(
        "nvme-pci-0100",
        {},
    )

    nvme_temp = (
        nvme
        .get("Composite", {})
        .get("temp1_input")
    )

    acpi = temperatures.get(
        "acpitz-acpi-0",
        {},
    )

    acpi_temp = (
        acpi
        .get("temp1", {})
        .get("temp1_input")
    )

    temperatura_config = config.get(
        "temperatura",
        {},
    )

    cpu_config = temperatura_config.get(
        "cpu",
        {},
    )

    nvme_config = temperatura_config.get(
        "nvme",
        {},
    )

    acpi_config = temperatura_config.get(
        "acpi",
        {},
    )

    cpu_metriques = avaluar_temperatura(
        package_temp,
        cpu_config,
        "CPU",
    )

    nvme_metriques = avaluar_temperatura(
        nvme_temp,
        nvme_config,
        "NVMe",
    )

    acpi_metriques = avaluar_temperatura(
        acpi_temp,
        acpi_config,
        "ACPI",
    )

    # ---------------------------------------------------------
    # KOPIA
    # ---------------------------------------------------------

    kopia = dades.get(
        "kopia",
        {},
    )

    snapshots = kopia.get(
        "snapshots",
        [],
    )

    sources = {}

    for snapshot in snapshots:
        source = snapshot.get(
            "source",
            {},
        )

        path = source.get("path")

        if not path:
            continue

        start_time = snapshot.get(
            "startTime"
        )

        if not start_time:
            continue

        try:
            moment = datetime.fromisoformat(
                start_time.replace(
                    "Z",
                    "+00:00",
                )
            )
        except ValueError:
            continue

        actual = sources.get(path)

        if (
            actual is None
            or moment > actual["moment"]
        ):
            sources[path] = {
                "moment": moment,
                "snapshot_id": snapshot.get("id"),
            }

    freshness = (
        config
        .get("kopia", {})
        .get("freshness", {})
    )

    warning_hours = freshness.get(
        "warning_hours",
        6,
    )

    critical_hours = freshness.get(
        "critical_hours",
        8,
    )

    ara = datetime.now(timezone.utc)

    kopia_informacio = {}

    for path, info in sources.items():

        antiguitat = (
            ara - info["moment"].astimezone(
                timezone.utc
            )
        ).total_seconds() / 3600

        if antiguitat >= critical_hours:
            frescor = "vermell"

        elif antiguitat >= warning_hours:
            frescor = "groc"

        else:
            frescor = "verd"

        if frescor != "verd":
            marcar(
                frescor,
                (
                    f"Backup Kopia de {path} "
                    f"fa {antiguitat:.1f} hores"
                ),
            )

        kopia_informacio[path] = {
            "estat": frescor,
            "antiguitat_hores": round(
                antiguitat,
                2,
            ),
            "snapshot_id": info["snapshot_id"],
        }

    if not sources:
        marcar(
            "vermell",
            "Kopia no ha retornat cap snapshot",
        )

    # ---------------------------------------------------------
    # METRIQUES
    # ---------------------------------------------------------

    eines_informacio = avaluar_eines(
        dades.get("eines", {}),
        config.get("eines", {}),
        marcar,
    )

    metriques = {
        "cpu_package": cpu_metriques,
        "nvme": nvme_metriques,
        "acpi": acpi_metriques,
        "eines": {
            "valor": eines_informacio["total"],
            "estat": eines_informacio["estat"],
        },
        "incidencies": {
            "valor": len(incidencies),
            "estat": estat_global,
        },
    }

    return {
        "estat": estat_global,
        "incidencies": incidencies,
        "metriques": metriques,
        "informacio": {
            "cpu_package_c": package_temp,
            "nvme_c": nvme_temp,
            "acpi_c": acpi_temp,
            "kopia": kopia_informacio,
            "eines": eines_informacio,
        },
    }

