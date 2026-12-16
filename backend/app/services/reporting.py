"""Report validation, simulated routing, and persistence orchestration."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.api.schemas import ReportCreate
from app.db.database import insert_report
from app.db.models import IncidentReport


class InvalidIncidentTypeError(Exception):
    """The selected category is not currently exposed by the guide."""


class ReportingError(Exception):
    """The report could not be completed safely."""


def submit_report(
    payload: ReportCreate,
    configuration: dict,
    database_path: Path,
) -> dict:
    active_categories = {category["id"]: category for category in configuration["incident_types"]}
    category = active_categories.get(payload.incident_type)
    if category is None:
        raise InvalidIncidentTypeError

    route_key = configuration["category_routes"].get(payload.incident_type)
    destination = configuration["destinations"].get(route_key)
    if not route_key or destination is None:
        raise ReportingError("configured destination is unavailable")

    reference = f"IR-{uuid4().hex.upper()}"
    submitted_at = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    noticed_at = payload.noticed_at.isoformat() if payload.noticed_at else None
    report = IncidentReport(
        id=reference,
        submitted_at=submitted_at,
        incident_type=payload.incident_type,
        noticed_at=noticed_at,
        description=payload.description,
        affected_resource=payload.affected_resource or None,
        actions_taken=payload.actions_taken or None,
        route_key=route_key,
    )

    insert_report(database_path, report)

    return {
        "id": reference,
        "submitted_at": submitted_at,
        "incident_type": payload.incident_type,
        "destination": {"key": route_key, "label": destination["label"]},
        "next_step_instructions": category["next_step_instructions"],
        "storage_notice": (
            "Stored locally in this research prototype; not delivered to a real incident responder."
        ),
    }
