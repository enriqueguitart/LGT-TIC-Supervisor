from lgt_tic_supervisor.publishers.discovery_common import sensors_comuns
from lgt_tic_supervisor.publishers.mqtt import publicar


STATE_TOPIC = "lagaliatic/dev/supervisio/pc-asterix/estat"

DEVICE = {
    "identifiers": ["lagaliatic_pc_asterix"],
    "name": "LagaliaTIC - PC Asterix",
    "manufacturer": "LagaliaTIC",
    "model": "PC Fedora",
}


SENSORS = {
    "eines_estat": {
        "name": "Estat eines",
        "value_template":
            "{{ value_json.informacio.eines.estat }}",
        "json_attributes_template":
            "{{ value_json.informacio.eines | tojson }}",
        "icon": "mdi:tools",
    },

    "eines_darrera_execucio": {
        "name": "Darrera execucio eines",
        "value_template":
            "{{ value_json.informacio.eines.darrera_execucio }}",
        "device_class": "timestamp",
        "icon": "mdi:clock-check-outline",
    },

    "eines_antiguitat": {
        "name": "Antiguitat sincronitzacio eines",
        "value_template":
            "{{ value_json.informacio.eines.antiguitat_hores }}",
        "unit_of_measurement": "h",
        "device_class": "duration",
        "state_class": "measurement",
        "icon": "mdi:clock-outline",
    },

    "eines_total": {
        "name": "Eines supervisades",
        "value_template":
            "{{ value_json.informacio.eines.total }}",
        "icon": "mdi:application-cog-outline",
    },

    "eines_errors": {
        "name": "Errors sincronitzacio eines",
        "value_template":
            "{{ value_json.informacio.eines.errors }}",
        "json_attributes_template":
            "{{ {'estat': value_json.informacio.eines.estat} | tojson }}",
        "icon": "mdi:alert-circle-outline",
    },

    "estat": {
        "name": "Estat legacy",
        "value_template": "{{ value_json.estat }}",
        "icon": "mdi:desktop-tower",
    },

    "cpu_temperatura": {
        "name": "Temperatura CPU",
        "value_template":
            "{{ value_json.informacio.cpu_package_c }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.cpu_package.estat} | tojson }}",
        "unit_of_measurement": "°C",
        "device_class": "temperature",
        "state_class": "measurement",
        "icon": "mdi:thermometer",
    },

    "nvme_temperatura": {
        "name": "Temperatura NVMe",
        "value_template":
            "{{ value_json.informacio.nvme_c }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.nvme.estat} | tojson }}",
        "unit_of_measurement": "°C",
        "device_class": "temperature",
        "state_class": "measurement",
        "icon": "mdi:harddisk",
    },

    "acpi_temperatura": {
        "name": "Temperatura ACPI",
        "value_template":
            "{{ value_json.informacio.acpi_c }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.acpi.estat} | tojson }}",
        "unit_of_measurement": "°C",
        "device_class": "temperature",
        "state_class": "measurement",
        "icon": "mdi:thermometer",
    },

    "kopia_versio": {
        "name": "Versió Kopia",
        "value_template":
            "{{ value_json.kopia.versio | default(none) }}",
        "icon": "mdi:backup-restore",
    },

    "kopia_fonts": {
        "name": "Fonts Kopia",
        "value_template":
            "{{ value_json.informacio.kopia | count }}",
        "state_class": "measurement",
        "icon": "mdi:folder-multiple",
    },

    "incidencies": {
        "name": "Incidències legacy",
        "value_template":
            "{{ value_json.incidencies | count }}",
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.incidencies.estat} | tojson }}",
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
        "json_attributes_template":
            "{{ {'estat': value_json.metriques.incidencies.estat} | tojson }}",
        "icon": "mdi:alert-outline",
    },
}


def publicar_discovery_pc_asterix():
    """Publica MQTT Discovery del PC Asterix."""

    for sensor_id, sensor in {**SENSORS, **sensors_comuns()}.items():

        payload = {
            **sensor,

            "unique_id":
                f"lagaliatic_pc_asterix_{sensor_id}",

            "state_topic":
                STATE_TOPIC,

            "device":
                DEVICE,
        }

        if "json_attributes_template" in sensor:
            payload["json_attributes_topic"] = STATE_TOPIC

        topic = (
            "homeassistant/sensor/"
            f"lagaliatic_pc_asterix_{sensor_id}/config"
        )

        publicar(topic, payload)

