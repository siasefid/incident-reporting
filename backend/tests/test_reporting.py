import asyncio
import json
import sqlite3
from pathlib import Path
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient

from app.db.database import DatabaseError
from app.main import create_app


def request(app, method: str, url: str, **kwargs):
    async def perform():
        async with app.router.lifespan_context(app):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                return await client.request(method, url, **kwargs)

    return asyncio.run(perform())


def make_app(tmp_path: Path):
    database_path = tmp_path / "reports.sqlite3"
    content_path = Path(__file__).parents[1] / "app" / "content" / "incident_types.json"
    return create_app(database_path=database_path, incident_types_path=content_path), database_path


EXPECTED_ROUTES = {
    "suspicious_email_or_message": "it_support",
    "lost_or_stolen_device": "it_support",
    "suspicious_account_activity": "it_support",
    "accidental_information_disclosure": "information_security_contact",
    "suspicious_computer_behaviour": "it_support",
    "other_or_unsure": "information_security_contact",
}
DESTINATION_LABELS = {
    "it_support": "IT Support",
    "information_security_contact": "Information Security Contact",
}


def test_all_six_categories_have_complete_guidance_and_expected_destinations(tmp_path):
    app, _ = make_app(tmp_path)
    response = request(app, "GET", "/api/v1/incident-types")

    assert response.status_code == 200
    categories = response.json()["incident_types"]
    assert {category["id"] for category in categories} == set(EXPECTED_ROUTES)
    assert len(categories) == len(EXPECTED_ROUTES)
    for category in categories:
        assert category["title"].strip()
        assert category["description"].strip()
        for field in (
            "recognition_indicators",
            "practical_examples",
            "recommended_actions",
            "actions_to_avoid",
        ):
            assert category[field]
            assert all(value.strip() for value in category[field])
        assert category["next_step_instructions"].strip()
        route_key = EXPECTED_ROUTES[category["id"]]
        assert category["destination"] == {
            "key": route_key,
            "label": DESTINATION_LABELS[route_key],
        }

    email_guidance = next(
        category
        for category in categories
        if category["id"] == "suspicious_email_or_message"
    )
    assert "Do not click unfamiliar links" in " ".join(email_guidance["actions_to_avoid"])


def test_report_is_routed_and_saved_with_unknown_optional_values_as_null(tmp_path):
    app, database_path = make_app(tmp_path)
    response = request(
        app,
        "POST",
        "/api/v1/reports",
        json={
            "incident_type": "suspicious_email_or_message",
            "description": "Received an unexpected message at work.",
            "noticed_at": "",
            "affected_resource": "  ",
            "actions_taken": None,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["destination"] == {"key": "it_support", "label": "IT Support"}
    assert body["storage_notice"].startswith("Stored locally")
    with sqlite3.connect(database_path) as connection:
        row = connection.execute(
            "SELECT id, incident_type, noticed_at, description, affected_resource, "
            "actions_taken, route_key FROM incident_reports"
        ).fetchone()
    assert row == (
        body["id"],
        "suspicious_email_or_message",
        None,
        "Received an unexpected message at work.",
        None,
        None,
        "it_support",
    )


def test_unknown_category_is_not_saved(tmp_path):
    app, database_path = make_app(tmp_path)
    response = request(
        app,
        "POST",
        "/api/v1/reports",
        json={"incident_type": "not_a_configured_category", "description": "A fictional report."},
    )

    assert response.status_code == 422
    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM incident_reports").fetchone()[0] == 0


def test_every_category_submits_to_its_configured_destination_and_persists(tmp_path):
    app, database_path = make_app(tmp_path)
    categories = {
        item["id"]: item
        for item in request(app, "GET", "/api/v1/incident-types").json()["incident_types"]
    }
    submitted_ids = []

    for category_id, route_key in EXPECTED_ROUTES.items():
        response = request(
            app,
            "POST",
            "/api/v1/reports",
            json={
                "incident_type": category_id,
                "description": f"Fictional report for {category_id}.",
            },
        )

        assert response.status_code == 201
        receipt = response.json()
        submitted_ids.append(receipt["id"])
        assert receipt["incident_type"] == category_id
        assert receipt["destination"] == {
            "key": route_key,
            "label": DESTINATION_LABELS[route_key],
        }
        assert receipt["next_step_instructions"] == categories[category_id][
            "next_step_instructions"
        ]
        assert receipt["storage_notice"].startswith("Stored locally")
        with sqlite3.connect(database_path) as connection:
            stored = connection.execute(
                "SELECT incident_type, noticed_at, affected_resource, actions_taken, route_key "
                "FROM incident_reports WHERE id = ?",
                (receipt["id"],),
            ).fetchone()
        assert stored == (category_id, None, None, None, route_key)

    assert len(set(submitted_ids)) == len(EXPECTED_ROUTES)


def test_required_description_and_unapproved_fields_are_rejected(tmp_path):
    app, database_path = make_app(tmp_path)
    missing_description = request(
        app,
        "POST",
        "/api/v1/reports",
        json={"incident_type": "suspicious_email_or_message", "description": "  "},
    )
    extra_field = request(
        app,
        "POST",
        "/api/v1/reports",
        json={
            "incident_type": "suspicious_email_or_message",
            "description": "Fictional details.",
            "employee_email": "person@example.invalid",
        },
    )

    assert missing_description.status_code == 422
    assert extra_field.status_code == 422
    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM incident_reports").fetchone()[0] == 0


def test_client_cannot_supply_server_generated_or_routing_fields(tmp_path):
    app, database_path = make_app(tmp_path)
    for field, value in (
        ("id", "IR-CLIENT-CONTROLLED"),
        ("submitted_at", "2000-01-01T00:00:00Z"),
        ("route_key", "information_security_contact"),
        ("destination", {"key": "information_security_contact", "label": "Other"}),
    ):
        response = request(
            app,
            "POST",
            "/api/v1/reports",
            json={
                "incident_type": "suspicious_email_or_message",
                "description": "Fictional override attempt.",
                field: value,
            },
        )
        assert response.status_code == 422

    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM incident_reports").fetchone()[0] == 0


def test_sql_like_text_is_persisted_as_report_data(tmp_path):
    app, database_path = make_app(tmp_path)
    probe = "'; DROP TABLE incident_reports; --"
    response = request(
        app,
        "POST",
        "/api/v1/reports",
        json={
            "incident_type": "suspicious_email_or_message",
            "description": f"Fictional input: {probe}",
        },
    )

    assert response.status_code == 201
    with sqlite3.connect(database_path) as connection:
        row = connection.execute(
            "SELECT description FROM incident_reports WHERE id = ?", (response.json()["id"],)
        ).fetchone()
        assert row == (f"Fictional input: {probe}",)
        assert connection.execute("SELECT COUNT(*) FROM incident_reports").fetchone()[0] == 1


def test_invalid_datetime_and_overlength_values_are_rejected(tmp_path):
    app, database_path = make_app(tmp_path)
    invalid_date = request(
        app,
        "POST",
        "/api/v1/reports",
        json={
            "incident_type": "suspicious_email_or_message",
            "description": "Fictional details.",
            "noticed_at": "PRIVATE_INVALID_DATE_VALUE",
        },
    )
    overlength = request(
        app,
        "POST",
        "/api/v1/reports",
        json={
            "incident_type": "suspicious_email_or_message",
            "description": "x" * 2001,
        },
    )

    assert invalid_date.status_code == 422
    assert overlength.status_code == 422
    assert "PRIVATE_INVALID_DATE_VALUE" not in invalid_date.text
    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM incident_reports").fetchone()[0] == 0


def test_server_generates_distinct_references_for_separate_reports(tmp_path):
    app, database_path = make_app(tmp_path)
    first = request(
        app,
        "POST",
        "/api/v1/reports",
        json={
            "incident_type": "suspicious_email_or_message",
            "description": "First fictional report.",
        },
    )
    second = request(
        app,
        "POST",
        "/api/v1/reports",
        json={
            "incident_type": "suspicious_email_or_message",
            "description": "Second fictional report.",
        },
    )

    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    with sqlite3.connect(database_path) as connection:
        routes = connection.execute(
            "SELECT route_key FROM incident_reports ORDER BY rowid"
        ).fetchall()
    assert routes == [("it_support",), ("it_support",)]


def test_invalid_content_configuration_fails_closed(tmp_path):
    app, _ = make_app(tmp_path)
    config_path = tmp_path / "bad.json"
    config_path.write_text(
        json.dumps({"destinations": {}, "category_routes": {}, "incident_types": []})
    )
    app.state.incident_types_path = config_path

    response = request(
        app,
        "POST",
        "/api/v1/reports",
        json={"incident_type": "suspicious_email_or_message", "description": "Fictional details."},
    )

    assert response.status_code == 503
    assert "No report was submitted" in response.json()["detail"]


def test_database_failure_does_not_return_a_success_receipt_or_log_report_content(
    tmp_path, caplog
):
    app, _ = make_app(tmp_path)
    report_text = "Fictional no-log verification content."
    with patch("app.services.reporting.insert_report", side_effect=DatabaseError("failed")):
        response = request(
            app,
            "POST",
            "/api/v1/reports",
            json={
                "incident_type": "suspicious_email_or_message",
                "description": report_text,
            },
        )

    assert response.status_code == 503
    assert "not been submitted" in response.json()["detail"]
    assert report_text not in caplog.text
