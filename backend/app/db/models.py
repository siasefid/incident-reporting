from dataclasses import dataclass


@dataclass(frozen=True)
class IncidentReport:
    id: str
    submitted_at: str
    incident_type: str
    noticed_at: str | None
    description: str
    affected_resource: str | None
    actions_taken: str | None
    route_key: str
