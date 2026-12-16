from lgt_tic_supervisor.publishers.mqtt import publicar


STATE_TOPIC = "homenetwork/supervisio/vpn/estat"


DEVICE = {
    "identifiers": ["homenetwork_vpn"],
    "name": "HomeNetwork - VPN",
    "manufacturer": "HomeNetwork",
    "model": "Headscale",
}


SENSORS = {
    "estat": {
        "name": "Estat",
        "value_template": "{{ value_json.estat }}",
        "icon": "mdi:vpn",
    },

    "headscale": {
        "name": "Headscale",
        "value_template": "{{ value_json.dades.headscale.health }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.headscale.estat} | tojson }}",
        "icon": "mdi:server-network",
    },

    "versio": {
        "name": "Versió Headscale",
        "value_template": "{{ value_json.dades.headscale.versio }}",
        "icon": "mdi:tag-outline",
    },

    "nodes_actius": {
        "name": "Nodes actius",
        "value_template": "{{ value_json.dades.nodes.actius }}",
        "state_class": "measurement",
        "icon": "mdi:lan-connect",
    },

    "nodes_no_actius": {
        "name": "Nodes no actius",
        "value_template": "{{ value_json.dades.nodes.no_actius }}",
        "state_class": "measurement",
        "icon": "mdi:lan-disconnect",
    },
}


def publicar_discovery_vpn():
    """Publica MQTT Discovery dels sensors VPN."""

    for sensor_id, sensor in SENSORS.items():

        payload = {
            **sensor,

            "unique_id":
                f"homenetwork_vpn_{sensor_id}",

            "state_topic":
                STATE_TOPIC,

            "json_attributes_topic":
                STATE_TOPIC,

            "device":
                DEVICE,
        }

        topic = (
            "homeassistant/sensor/"
            f"homenetwork_vpn_{sensor_id}/config"
        )

        publicar(topic, payload)

