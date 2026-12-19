from lgt_tic_supervisor.publishers.discovery_common import sensors_comuns
from lgt_tic_supervisor.publishers.mqtt import publicar


STATE_TOPIC = "lagaliatic/dev/supervisio/proxmox/estat"

DEVICE = {
    "identifiers": ["lagaliatic_proxmox"],
    "name": "LagaliaTIC - Proxmox",
    "manufacturer": "LagaliaTIC",
    "model": "Proxmox VE",
}


def publicar_discovery_proxmox():

    sensors = {
        "estat": {
            "name": "Estat legacy",
            "value_template": "{{ value_json.estat }}",
            "icon": "mdi:server",
        },

        "cpu": {
            "name": "CPU",
            "value_template":
                "{{ value_json.dades.nodes['HN-pve01'].cpu_pct }}",
            "json_attributes_template":
                "{{ {'estat': value_json.metriques['HN-pve01'].cpu.estat} | tojson }}",
            "unit_of_measurement": "%",
            "state_class": "measurement",
            "icon": "mdi:cpu-64-bit",
        },

        "memoria": {
            "name": "Memòria",
            "value_template":
                "{{ value_json.dades.nodes['HN-pve01'].memoria_pct }}",
            "json_attributes_template":
                "{{ {'estat': value_json.metriques['HN-pve01'].memoria.estat} | tojson }}",
            "unit_of_measurement": "%",
            "state_class": "measurement",
            "icon": "mdi:memory",
        },

        "temperatura": {
            "name": "Temperatura CPU",
            "value_template":
                "{{ value_json.dades.nodes['HN-pve01'].temperatura }}",
            "json_attributes_template":
                "{{ {'estat': value_json.metriques['HN-pve01'].temperatura.estat} | tojson }}",
            "unit_of_measurement": "°C",
            "device_class": "temperature",
            "state_class": "measurement",
            "icon": "mdi:thermometer",
        },

        "uptime": {
            "name": "Uptime",
            "value_template":
                "{{ value_json.dades.nodes['HN-pve01'].uptime_s }}",
            "json_attributes_template":
                "{{ {'estat': value_json.metriques['HN-pve01'].uptime.estat} | tojson }}",
            "unit_of_measurement": "s",
            "device_class": "duration",
            "state_class": "total_increasing",
            "icon": "mdi:timer-outline",
        },

        "incidencies": {
            "name": "Incidències legacy",
            "value_template":
                "{{ value_json.incidencies | count }}",
            "icon": "mdi:alert-circle-outline",
        },

        "detall_incidencies": {
            "name": "Detall incidències legacy",
            "value_template": (
                "{% if value_json.incidencies | count == 0 %}"
                "Cap incidència"
                "{% else %}"
                "{% for incidencia in value_json.incidencies %}"
                "{{ incidencia.missatge }}"
                "{% if not loop.last %}\n{% endif %}"
                "{% endfor %}"
                "{% endif %}"
            ),
            "icon": "mdi:alert-outline",
        },

    }

    for sensor_id, sensor in {**sensors, **sensors_comuns()}.items():

        payload = {
            **sensor,

            "unique_id":
                f"lagaliatic_proxmox_{sensor_id}",

            "state_topic":
                STATE_TOPIC,

            "device":
                DEVICE,
        }

        if sensor_id in sensors or "json_attributes_template" in sensor:
            payload["json_attributes_topic"] = STATE_TOPIC

        topic = (
            "homeassistant/sensor/"
            f"lagaliatic_proxmox_{sensor_id}/config"
        )

        publicar(topic, payload)

