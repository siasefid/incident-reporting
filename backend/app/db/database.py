import sqlite3
from pathlib import Path

from app.db.models import IncidentReport


class DatabaseError(Exception):
    """Raised when local report storage cannot be initialized or written."""


_CREATE_REPORTS_TABLE = """
CREATE TABLE IF NOT EXISTS incident_reports (
    id TEXT PRIMARY KEY NOT NULL,
    submitted_at TEXT NOT NULL,
    incident_type TEXT NOT NULL,
    noticed_at TEXT NULL,
    description TEXT NOT NULL CHECK (length(trim(description)) > 0),
    affected_resource TEXT NULL,
    actions_taken TEXT NULL,
    route_key TEXT NOT NULL
)
"""


def initialize_database(database_path: Path) -> None:
    """Create the database directory and minimal report table if absent."""
    try:
        database_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(database_path, timeout=5) as connection:
            connection.execute(_CREATE_REPORTS_TABLE)
    except (OSError, sqlite3.Error) as error:
        raise DatabaseError("database initialization failed") from error


def insert_report(database_path: Path, report: IncidentReport) -> None:
    """Insert a report in one transaction using bound SQL parameters."""
    sql = """
    INSERT INTO incident_reports (
        id, submitted_at, incident_type, noticed_at,
        description, affected_resource, actions_taken, route_key
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """
    values = (
        report.id,
        report.submitted_at,
        report.incident_type,
        report.noticed_at,
        report.description,
        report.affected_resource,
        report.actions_taken,
        report.route_key,
    )

    try:
        with sqlite3.connect(database_path, timeout=5) as connection:
            connection.execute(sql, values)
    except (OSError, sqlite3.Error) as error:
        raise DatabaseError("report persistence failed") from error
