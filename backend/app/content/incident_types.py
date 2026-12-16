import json
from pathlib import Path
from typing import Any


class IncidentConfigurationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_LIST_FIELDS = (
    "recognition_indicators",
    "practical_examples",
    "recommended_actions",
    "actions_to_avoid",
)
_TEXT_FIELDS = ("id", "title", "description", "next_step_instructions")


def load_incident_types(path: Path) -> dict[str, Any]:
    """Load and validate category content, destinations, and the complete route map."""
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise IncidentConfigurationError("unavailable") from error

    if not isinstance(content, dict):
        raise IncidentConfigurationError("invalid_shape")

    destinations = content.get("destinations")
    routes = content.get("category_routes")
    categories = content.get("incident_types")
    if not isinstance(destinations, dict) or not isinstance(routes, dict):
        raise IncidentConfigurationError("invalid_routing")
    if not isinstance(categories, list):
        raise IncidentConfigurationError("invalid_categories")

    for key, destination in destinations.items():
        if not isinstance(key, str) or not isinstance(destination, dict):
            raise IncidentConfigurationError("invalid_destination")
        label = destination.get("label")
        if not isinstance(label, str) or not label.strip():
            raise IncidentConfigurationError("invalid_destination")

    for category_id, route_key in routes.items():
        if not isinstance(category_id, str) or not isinstance(route_key, str):
            raise IncidentConfigurationError("invalid_routing")
        if route_key not in destinations:
            raise IncidentConfigurationError("invalid_routing")

    category_ids: set[str] = set()
    for category in categories:
        if not isinstance(category, dict):
            raise IncidentConfigurationError("invalid_category")
        for field in _TEXT_FIELDS:
            value = category.get(field)
            if not isinstance(value, str) or not value.strip():
                raise IncidentConfigurationError("invalid_category")

        category_id = category["id"]
        if category_id in category_ids or category_id not in routes:
            raise IncidentConfigurationError("invalid_category_route")
        category_ids.add(category_id)

        for field in _LIST_FIELDS:
            values = category.get(field)
            if not isinstance(values, list) or not values:
                raise IncidentConfigurationError("invalid_category_content")
            if any(not isinstance(item, str) or not item.strip() for item in values):
                raise IncidentConfigurationError("invalid_category_content")

    if not categories:
        raise IncidentConfigurationError("no_active_categories")

    return content
