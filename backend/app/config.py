import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_name: str = "Incident Reporting Guide API"
    app_version: str = "0.1.0"
    environment: str = "development"
    database_path: Path = Path("./data/incident_reports.sqlite3")
    frontend_dist_path: Path = Path("/app/frontend")
    incident_types_path: Path = Path(__file__).parent / "content" / "incident_types.json"


settings = Settings(
    app_name=os.getenv("APP_NAME", "Incident Reporting Guide API"),
    app_version=os.getenv("APP_VERSION", "0.1.0"),
    environment=os.getenv("APP_ENV", "development"),
    database_path=Path(os.getenv("DATABASE_PATH", "./data/incident_reports.sqlite3")),
    frontend_dist_path=Path(os.getenv("FRONTEND_DIST_PATH", "/app/frontend")),
    incident_types_path=Path(
        os.getenv(
            "INCIDENT_TYPES_PATH",
            str(Path(__file__).parent / "content" / "incident_types.json"),
        )
    ),
)
