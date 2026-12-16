from pathlib import Path


HWMON_PATH = Path("/sys/class/hwmon")


def recollir_temperatura():
    """
    Retorna la temperatura del package de la CPU en °C.

    Busca dinàmicament el dispositiu hwmon anomenat 'coretemp'
    i el sensor etiquetat 'Package id 0'.
    """

    for hwmon in HWMON_PATH.glob("hwmon*"):
        name_file = hwmon / "name"

        if not name_file.exists():
            continue

        try:
            name = name_file.read_text().strip()
        except OSError:
            continue

        if name != "coretemp":
            continue

        for label_file in hwmon.glob("temp*_label"):
            try:
                label = label_file.read_text().strip()
            except OSError:
                continue

            if label != "Package id 0":
                continue

            input_file = label_file.with_name(
                label_file.name.replace("_label", "_input")
            )

            try:
                value = int(input_file.read_text().strip())
            except (OSError, ValueError):
                return None

            return value / 1000.0

    return None

