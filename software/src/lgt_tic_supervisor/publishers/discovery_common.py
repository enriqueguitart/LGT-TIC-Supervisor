"""Sensors MQTT Discovery del model comú d'avaluació."""


def sensors_comuns(camp_incidencies: str = "incidencies_comunes") -> dict:
    """Retorna els quatre sensors comuns d'un servei o del Supervisor."""

    return {
        "severitat": {
            "name": "Severitat",
            "value_template": (
                "{{ value_json.severitat if value_json.severitat is not none "
                "else 'unknown' }}"
            ),
            "json_attributes_template":
                "{{ {'timestamp': value_json.timestamp} | tojson }}",
            "icon": "mdi:alert-circle-outline",
        },
        "qualitat": {
            "name": "Qualitat",
            "value_template": "{{ value_json.qualitat }}",
            "icon": "mdi:check-decagram-outline",
        },
        "disponibilitat": {
            "name": "Disponibilitat",
            "value_template": "{{ 'true' if value_json.disponible else 'false' }}",
            "icon": "mdi:lan-connect",
        },
        "incidencies_comunes": {
            "name": "Incidències comunes",
            "value_template":
                "{{ value_json." + camp_incidencies + " | count }}",
            "json_attributes_template":
                "{{ {'incidencies': value_json." + camp_incidencies + "} | tojson }}",
            "icon": "mdi:alert-outline",
        },
    }
