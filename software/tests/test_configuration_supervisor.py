"""Proves de configuració general del Supervisor."""

import pytest

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.configuration.supervisor import (
    DEFAULT_INTERVAL,
    obtenir_interval,
)


def test_interval_per_defecte(monkeypatch):
    monkeypatch.delenv(
        "SUPERVISOR_INTERVAL",
        raising=False,
    )

    assert DEFAULT_INTERVAL == 60
    assert obtenir_interval() == 60


@pytest.mark.parametrize(
    "valor, esperat",
    (
        ("30", 30),
        ("120", 120),
        (" 60 ", 60),
        ("1", 1),
    ),
)
def test_interval_valid(monkeypatch, valor, esperat):
    monkeypatch.setenv(
        "SUPERVISOR_INTERVAL",
        valor,
    )

    assert obtenir_interval() == esperat


@pytest.mark.parametrize(
    "valor",
    (
        "",
        "abc",
        "2.5",
        "0",
        "-10",
    ),
)
def test_interval_invalid(monkeypatch, valor):
    monkeypatch.setenv(
        "SUPERVISOR_INTERVAL",
        valor,
    )

    with pytest.raises(
        ErrorConfiguracio,
        match="SUPERVISOR_INTERVAL",
    ):
        obtenir_interval()
