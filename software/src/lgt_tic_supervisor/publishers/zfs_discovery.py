from lgt_tic_supervisor.publishers.discovery_common import sensors_comuns
from lgt_tic_supervisor.publishers.mqtt import publicar


STATE_TOPIC = "lagaliatic/dev/supervisio/zfs/estat"

DEVICE = {
    "identifiers": ["lagaliatic_zfs"],
    "name": "LagaliaTIC - ZFS",
    "manufacturer": "LagaliaTIC",
    "model": "ZFS",
}


SENSORS = {
    "estat": {
        "name": "Estat legacy",
        "value_template": "{{ value_json.estat }}",
        "icon": "mdi:harddisk",
    },

    "hddpool_capacitat": {
        "name": "hddpool Capacitat",
        "value_template":
            "{{ value_json.dades.pools.hddpool.capacitat.us_pct }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.pools.hddpool.capacitat.estat} | tojson }}",
        "unit_of_measurement": "%",
        "state_class": "measurement",
        "icon": "mdi:chart-donut",
    },

    "rpool_capacitat": {
        "name": "rpool Capacitat",
        "value_template":
            "{{ value_json.dades.pools.rpool.capacitat.us_pct }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.pools.rpool.capacitat.estat} | tojson }}",

        "unit_of_measurement": "%",
        "state_class": "measurement",
        "icon": "mdi:chart-donut",
    },

    "hddpool_errors_read": {
        "name": "hddpool Errors lectura",
        "value_template":
            "{{ value_json.dades.pools.hddpool.errors.read }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.pools.hddpool.errors.read.estat} | tojson }}",
        "state_class": "total",
        "icon": "mdi:alert-circle-outline",
    },

    "hddpool_errors_write": {
        "name": "hddpool Errors escriptura",
        "value_template":
            "{{ value_json.dades.pools.hddpool.errors.write }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.pools.hddpool.errors.write.estat} | tojson }}",
        "state_class": "total",
        "icon": "mdi:alert-circle-outline",
    },

    "hddpool_errors_checksum": {
        "name": "hddpool Errors checksum",
        "value_template":
            "{{ value_json.dades.pools.hddpool.errors.checksum }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.pools.hddpool.errors.checksum.estat} | tojson }}",
        "state_class": "total",
        "icon": "mdi:alert-circle-outline",
    },

    "hddpool_scrub": {
        "name": "hddpool Scrub",
        "value_template":
            "{{ value_json.dades.pools.hddpool.scrub.estat }}",
        "icon": "mdi:database-check",
    },

    "rpool_errors_read": {
        "name": "rpool Errors lectura",
        "value_template":
            "{{ value_json.dades.pools.rpool.errors.read }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.pools.rpool.errors.read.estat} | tojson }}",
        "state_class": "total",
        "icon": "mdi:alert-circle-outline",
    },

    "rpool_errors_write": {
        "name": "rpool Errors escriptura",
        "value_template":
            "{{ value_json.dades.pools.rpool.errors.write }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.pools.rpool.errors.write.estat} | tojson }}",
        "state_class": "total",
        "icon": "mdi:alert-circle-outline",
    },

    "rpool_errors_checksum": {
        "name": "rpool Errors checksum",
        "value_template":
            "{{ value_json.dades.pools.rpool.errors.checksum }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.pools.rpool.errors.checksum.estat} | tojson }}",
        "state_class": "total",
        "icon": "mdi:alert-circle-outline",
    },

    "rpool_scrub": {
        "name": "rpool Scrub",
        "value_template":
            "{{ value_json.dades.pools.rpool.scrub.estat }}",
        "icon": "mdi:database-check",
    },
}


def publicar_discovery_zfs():
    """Publica MQTT Discovery dels sensors ZFS."""

    for sensor_id, sensor in {**SENSORS, **sensors_comuns()}.items():

        payload = {
            **sensor,

            "unique_id":
                f"lagaliatic_zfs_{sensor_id}",

            "state_topic":
                STATE_TOPIC,

            "device":
                DEVICE,
        }

        if sensor_id in SENSORS or "json_attributes_template" in sensor:
            payload["json_attributes_topic"] = STATE_TOPIC

        topic = (
            "homeassistant/sensor/"
            f"lagaliatic_zfs_{sensor_id}/config"
        )

        publicar(topic, payload)

