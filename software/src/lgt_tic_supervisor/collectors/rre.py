"""Adquisició de dades de supervisió de RRE."""

from lgt_tic_supervisor.acquisition.mqtt import (
    rebre_mqtt,
)

from lgt_tic_supervisor.configuration.connections import (
    obtenir_mqtt_adquisicio,
)

from lgt_tic_supervisor.configuration.mqtt import (
    obtenir_topic_rre,
)


def recollir_rre() -> dict:
    """Recull les dades de RRE mitjançant MQTT."""

    return rebre_mqtt(
        config=obtenir_mqtt_adquisicio(),
        topic=obtenir_topic_rre(),
    )
