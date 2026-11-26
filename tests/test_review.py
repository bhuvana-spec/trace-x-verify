"""Tests for role permissions and human review validation rules."""

from __future__ import annotations

import json
from models import Record, User, db
from services.audit import verify_audit_chain


def _login(client, username: str, password: str):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=True,
    )


def test_uncertain_case_requires_10_char_comment_to_mark_reviewed(app, client):
    with app.app_context():
        operator = User.query.filter_by(username="operator").first()
        rec = Record(
            demo_id="DEMO-2026-8888",
            kit_type="Cassette 5-panel",
            image_filename="dummy.png",
            image_sha256="a" * 64,
            created_by=operator.id,
            quality_status="Good",
            quality_json=json.dumps({"overall_score": 90, "metrics": [], "reasons": []}),
            analysis_status="Complete",
            demo_label="Inconclusive",
            confidence=54.2,
            uncertainty="High",
            explanation_json=json.dumps({"label": "SIMULATED", "regions": []}),
            review_status="Requires Further Review",
        )
        db.session.add(rec)
        db.session.commit()
        rec_id = rec.id

    _login(client, "reviewer", "Review@123")

    # Too short comment (< 10 chars) must not mark Reviewed
    resp = client.post(
        f"/review/{rec_id}",
        data={"review_status": "Reviewed", "comment": "ok"},
        follow_redirects=True,
    )
    assert b"at least 10 characters" in resp.data
    with app.app_context():
        assert db.session.get(Record, rec_id).review_status == "Requires Further Review"

    # Valid >= 10 char comment marks Reviewed and writes audit events
    resp2 = client.post(
        f"/review/{rec_id}",
        data={
            "review_status": "Reviewed",
            "comment": "Inspected synthetic cassette window and confirmed inconclusive demo flag.",
        },
        follow_redirects=True,
    )
    assert resp2.status_code == 200
    with app.app_context():
        assert db.session.get(Record, rec_id).review_status == "Reviewed"
        assert verify_audit_chain()["intact"] is True


def test_operator_cannot_submit_review_or_view_audit_verify(app, client):
    with app.app_context():
        rec = Record.query.filter_by(analysis_status="Complete").first()
        assert rec is not None
        rec_id = rec.id

    _login(client, "operator", "Operator@123")

    r_review = client.post(
        f"/review/{rec_id}",
        data={"review_status": "Reviewed", "comment": "Attempt by operator"},
    )
    assert r_review.status_code == 403

    r_audit = client.get("/audit/verify")
    assert r_audit.status_code == 403
