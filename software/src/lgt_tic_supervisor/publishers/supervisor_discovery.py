from lgt_tic_supervisor.publishers.discovery_common import sensors_comuns
from lgt_tic_supervisor.publishers.mqtt import publicar


STATE_TOPIC = "lagaliatic/dev/supervisio/estat"
UPTIME_TOPIC = "lagaliatic/dev/supervisio/uptime"


DEVICE = {
    "identifiers": ["lagaliatic_supervisor"],
    "name": "LagaliaTIC - LGT-TIC-Supervisor",
    "manufacturer": "LagaliaTIC",
    "model": "LGT-TIC-Supervisor",
}


def publicar_discovery_supervisor():

    sensors = {
        "estat": {
            "name": "Estat legacy",
            "value_template": "{{ value_json.estat }}",
            "json_attributes_topic": STATE_TOPIC,
            "json_attributes_template": "{{ {'timestamp': value_json.timestamp} | tojson }}",
            "icon": "mdi:monitor-dashboard",
            "state_topic": STATE_TOPIC,
        },

        "uptime": {
            "name": "Uptime",
            "value_template": "{{ value_json.uptime_s }}",
            "unit_of_measurement": "s",
            "device_class": "duration",
            "state_class": "total_increasing",
            "icon": "mdi:timer-outline",
            "state_topic": UPTIME_TOPIC,
        },
    }

    for sensor_id, sensor in {**sensors, **sensors_comuns("incidencies")}.items():

        payload = {
            "state_topic": STATE_TOPIC,
            **sensor,

            "unique_id":
                f"lagaliatic_supervisor_{sensor_id}",

            "device":
                DEVICE,
        }

        if "json_attributes_template" in sensor:
            payload["json_attributes_topic"] = STATE_TOPIC

        topic = (
            "homeassistant/sensor/"
            f"lagaliatic_supervisor_{sensor_id}/config"
        )

        publicar(topic, payload)

