import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, status

from app.api.schemas import IncidentTypesResponse, ReportCreate, ReportReceipt
from app.content.incident_types import IncidentConfigurationError, load_incident_types
from app.db.database import DatabaseError
from app.services.reporting import InvalidIncidentTypeError, ReportingError, submit_report

logger = logging.getLogger(__name__)
router = APIRouter()


def _configuration_path(request: Request) -> Path:
    return request.app.state.incident_types_path


@router.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Return a minimal liveness response without environment details."""
    return {"status": "ok"}


@router.get("/incident-types", response_model=IncidentTypesResponse, tags=["incident-types"])
def incident_types(request: Request) -> IncidentTypesResponse:
    """Return active categories and guidance from the backend-owned JSON source."""
    try:
        configured = load_incident_types(_configuration_path(request))
    except IncidentConfigurationError as error:
        logger.error("Incident guidance configuration is unavailable: %s", error.code)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Incident guidance is temporarily unavailable.",
        ) from None

    categories = [
        {
            **category,
            "destination": {
                "key": configured["category_routes"][category["id"]],
                "label": configured["destinations"][configured["category_routes"][category["id"]]][
                    "label"
                ],
            },
        }
        for category in configured["incident_types"]
    ]
    return IncidentTypesResponse(incident_types=categories)


@router.post(
    "/reports",
    response_model=ReportReceipt,
    status_code=status.HTTP_201_CREATED,
    tags=["reports"],
)
def create_report(payload: ReportCreate, request: Request) -> ReportReceipt:
    """Persist a report before returning its receipt and simulated destination."""
    try:
        configured = load_incident_types(_configuration_path(request))
        result = submit_report(
            payload=payload,
            configuration=configured,
            database_path=request.app.state.database_path,
        )
    except IncidentConfigurationError as error:
        logger.error("Incident routing configuration is unavailable: %s", error.code)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Reports cannot be routed right now. No report was submitted.",
        ) from None
    except InvalidIncidentTypeError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Select an available incident category.",
        ) from None
    except (DatabaseError, ReportingError):
        logger.error("Report persistence failed; no report was submitted.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The report could not be saved. It has not been submitted; please try again.",
        ) from None

    return ReportReceipt.model_validate(result)
