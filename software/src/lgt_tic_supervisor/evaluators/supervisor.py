"""Avaluació de l'estat global del Supervisor LagaliaTIC."""

PRIORITATS = {
    "verd": 0,
    "groc": 1,
    "vermell": 2,
}


def calcular_estat_global(estats):
    """
    Calcula l'estat global de LGT-TIC-Supervisor a partir
    dels estats dels serveis supervisats.
    """

    estat_global = "verd"

    for estat in estats:
        if estat not in PRIORITATS:
            continue

        if PRIORITATS[estat] > PRIORITATS[estat_global]:
            estat_global = estat

    return estat_global
