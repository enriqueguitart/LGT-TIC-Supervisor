from lgt_tic_supervisor.publishers.mqtt import publicar


STATE_TOPIC = "homenetwork/supervisio/estat"
UPTIME_TOPIC = "homenetwork/supervisio/uptime"


DEVICE = {
    "identifiers": ["homenetwork_supervisor"],
    "name": "HomeNetwork - HN-Supervisor",
    "manufacturer": "HomeNetwork",
    "model": "HN-Supervisor",
}


def publicar_discovery_supervisor():

    sensors = {
        "estat": {
            "name": "Estat",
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

    for sensor_id, sensor in sensors.items():

        payload = {
            **sensor,

            "unique_id":
                f"homenetwork_supervisor_{sensor_id}",

            "device":
                DEVICE,
        }

        topic = (
            "homeassistant/sensor/"
            f"homenetwork_supervisor_{sensor_id}/config"
        )

        publicar(topic, payload)

