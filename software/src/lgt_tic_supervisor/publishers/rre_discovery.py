from lgt_tic_supervisor.publishers.mqtt import publicar


STATE_TOPIC = "homenetwork/supervisio/rre/estat"

DEVICE = {
    "identifiers": ["homenetwork_rre"],
    "name": "HomeNetwork - RRE",
    "manufacturer": "HomeNetwork",
    "model": "Repositori de Recuperació Extern",
}


SENSORS = {
    "estat": {
        "name": "Estat",
        "value_template": "{{ value_json.estat }}",
        "icon": "mdi:backup-restore",
    },

    "incidencies": {
        "name": "Incidències",
        "value_template":
            "{{ value_json.incidencies | count }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.estat.estat} | tojson }}",
        "icon": "mdi:alert-circle-outline",
    },

    "exit_code": {
        "name": "Exit code",
        "value_template":
            "{{ value_json.dades.exit_code }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.backup.estat} | tojson }}",
        "icon": "mdi:code-tags",
    },

    "motiu": {
        "name": "Motiu última execució",
        "value_template":
            "{{ value_json.dades.exit_motiu }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.backup.estat} | tojson }}",
        "icon": "mdi:information-outline",
    },

    "timestamp": {
        "name": "Última execució",
        "value_template":
            "{{ value_json.dades.timestamp }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.frescor.estat} | tojson }}",
        "icon": "mdi:clock-check-outline",
    },
}


def publicar_discovery_rre():
    """Publica MQTT Discovery dels sensors RRE."""

    for sensor_id, sensor in SENSORS.items():

        payload = {
            **sensor,

            "unique_id":
                f"homenetwork_rre_{sensor_id}",

            "state_topic":
                STATE_TOPIC,

            "device":
                DEVICE,
        }

        if "json_attributes_template" in sensor:
            payload["json_attributes_topic"] = STATE_TOPIC

        topic = (
            "homeassistant/sensor/"
            f"homenetwork_rre_{sensor_id}/config"
        )

        publicar(topic, payload)

