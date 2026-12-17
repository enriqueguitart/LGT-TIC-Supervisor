"""Proves de càrrega i validació YAML."""

import pytest

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
    carregar_config,
)


def test_configuracio_valida(tmp_path):
    path = tmp_path / "servei.yaml"

    path.write_text(
        "metriques:\n  cpu:\n    enabled: true\n    avis: 80\n",
        encoding="utf-8",
    )

    assert carregar_config(path) == {
        "metriques": {
            "cpu": {
                "enabled": True,
                "avis": 80,
            }
        }
    }


def test_fitxer_inexistent(tmp_path):
    path = tmp_path / "inexistent.yaml"

    with pytest.raises(
        ErrorConfiguracio,
        match="inexistent",
    ):
        carregar_config(path)


def test_fitxer_no_llegible(tmp_path):
    path = tmp_path / "directori.yaml"
    path.mkdir()

    with pytest.raises(
        ErrorConfiguracio,
        match="No es pot llegir",
    ):
        carregar_config(path)


def test_codificacio_invalida(tmp_path):
    path = tmp_path / "servei.yaml"
    path.write_bytes(b"\xff\xfe\xff")

    with pytest.raises(
        ErrorConfiguracio,
        match="No es pot llegir",
    ):
        carregar_config(path)


def test_sintaxi_yaml_incorrecta(tmp_path):
    path = tmp_path / "servei.yaml"

    path.write_text(
        "metriques: [cpu, memoria\n",
        encoding="utf-8",
    )

    with pytest.raises(
        ErrorConfiguracio,
        match="Sintaxi YAML incorrecta",
    ):
        carregar_config(path)


@pytest.mark.parametrize(
    "contingut",
    (
        "",
        "# Només un comentari\n",
        "{}",
        "null",
    ),
)
def test_configuracio_buida(tmp_path, contingut):
    path = tmp_path / "servei.yaml"
    path.write_text(contingut, encoding="utf-8")

    with pytest.raises(
        ErrorConfiguracio,
        match="Configuració buida",
    ):
        carregar_config(path)


@pytest.mark.parametrize(
    "contingut",
    (
        "- cpu\n- memoria\n",
        "123",
        "true",
        "text",
    ),
)
def test_configuracio_no_diccionari(tmp_path, contingut):
    path = tmp_path / "servei.yaml"
    path.write_text(contingut, encoding="utf-8")

    with pytest.raises(
        ErrorConfiguracio,
        match="ha de ser un diccionari",
    ):
        carregar_config(path)


def test_claus_no_textuals(tmp_path):
    path = tmp_path / "servei.yaml"

    path.write_text(
        "123: valor\n",
        encoding="utf-8",
    )

    with pytest.raises(
        ErrorConfiguracio,
        match="Claus de configuració no vàlides",
    ):
        carregar_config(path)
