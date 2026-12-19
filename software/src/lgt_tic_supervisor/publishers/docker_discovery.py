from lgt_tic_supervisor.publishers.discovery_common import sensors_comuns
from lgt_tic_supervisor.publishers.mqtt import publicar


STATE_TOPIC = "lagaliatic/dev/supervisio/docker/estat"

DEVICE = {
    "identifiers": ["lagaliatic_docker"],
    "name": "LagaliaTIC - Docker",
    "manufacturer": "LagaliaTIC",
    "model": "Docker Engine",
}


def publicar_discovery_docker():
    """Publica MQTT Discovery de Docker per Home Assistant."""

    sensors = {
        "estat": {
            "name": "Estat legacy",
            "value_template": "{{ value_json.estat }}",
            "icon": "mdi:docker",
        },

        "cpu": {
            "name": "CPU",
            "value_template":
                "{{ value_json.dades.recursos.cpu_pct }}",
            "json_attributes_template":
                "{{ {'estat': value_json.metriques.recursos.cpu.estat} | tojson }}",
            "unit_of_measurement": "%",
            "state_class": "measurement",
            "icon": "mdi:cpu-64-bit",
        },

        "memoria": {
            "name": "Memòria",
            "value_template":
                "{{ value_json.dades.recursos.memoria_pct }}",
            "json_attributes_template":
                "{{ {'estat': value_json.metriques.recursos.memoria.estat} | tojson }}",
            "unit_of_measurement": "%",
            "state_class": "measurement",
            "icon": "mdi:memory",
        },

        "memoria_usada": {
            "name": "Memòria usada",
            "value_template":
                "{{ value_json.dades.recursos.memoria_usada_bytes }}",
            "unit_of_measurement": "B",
            "device_class": "data_size",
            "state_class": "measurement",
            "icon": "mdi:memory",
        },

        "memoria_total": {
            "name": "Memòria total",
            "value_template":
                "{{ value_json.dades.recursos.memoria_total_bytes }}",
            "unit_of_measurement": "B",
            "device_class": "data_size",
            "state_class": "measurement",
            "icon": "mdi:memory",
        },

        "contenidors": {
            "name": "Contenidors",
            "value_template":
                "{{ value_json.dades.docker.contenidors }}",
            "state_class": "measurement",
            "icon": "mdi:docker",
        },

        "incidencies": {
            "name": "Incidències legacy",
            "value_template":
                "{{ value_json.incidencies | count }}",
            "json_attributes_template":
                "{{ {'estat': value_json.estat} | tojson }}",
            "icon": "mdi:alert-circle-outline",
        },
    }

    for sensor_id, sensor in {**sensors, **sensors_comuns()}.items():

        payload = {
            **sensor,

            "unique_id":
                f"lagaliatic_docker_{sensor_id}",

            "state_topic":
                STATE_TOPIC,

            "device":
                DEVICE,
        }

        if sensor_id in sensors or "json_attributes_template" in sensor:
            payload["json_attributes_topic"] = STATE_TOPIC

        topic = (
            "homeassistant/sensor/"
            f"lagaliatic_docker_{sensor_id}/config"
        )

        publicar(topic, payload)

