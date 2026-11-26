"""End-to-end integration test exercising the full TRACE-X Verify workflow with CSRF enabled."""

from __future__ import annotations

import re
import pytest
from app import create_app
from models import Record, db
from services.seed import _draw_synthetic_cassette


def _extract_csrf(html_bytes: bytes) -> str:
    match = re.search(
        rb'name="csrf_token"\s+value="([^"]+)"',
        html_bytes,
    )
    assert match is not None, "CSRF token hidden input not found in response HTML"
    return match.group(1).decode("utf-8")


@pytest.fixture()
def e2e_app(tmp_path):
    db_file = tmp_path / "e2e_tracex.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "UPLOAD_FOLDER": str(upload_dir),
            "SKIP_SEED": False,
        }
    )
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


def test_full_role_workflow_with_csrf(e2e_app, tmp_path):
    client = e2e_app.test_client()

    # 1. Login page loads and renders disclaimer + logo
    login_page = client.get("/login")
    assert login_page.status_code == 200
    assert b"TRACE-X Verify" in login_page.data
    assert b"Academic demonstration prototype" in login_page.data
    csrf = _extract_csrf(login_page.data)

    # 2. Operator logs in and checks Dashboard
    dash = client.post(
        "/login",
        data={"csrf_token": csrf, "username": "operator", "password": "Operator@123"},
        follow_redirects=True,
    )
    assert dash.status_code == 200
    assert b"Welcome to TRACE-X Verify" in dash.data

    # 3. Operator uploads a good synthetic cassette image
    good_img = tmp_path / "good.png"
    _draw_synthetic_cassette(str(good_img), "Cassette 5-panel", "DEMO-2026-0013", variant="good", show_test_line=True)

    scan_page = client.get("/scan")
    assert scan_page.status_code == 200
    scan_csrf = _extract_csrf(scan_page.data)

    with open(good_img, "rb") as fh:
        quality_resp = client.post(
            "/scan",
            data={
                "csrf_token": scan_csrf,
                "demo_id": "DEMO-2026-0013",
                "kit_type": "Cassette 5-panel",
                "kit_image": (fh, "good_cassette.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
    assert quality_resp.status_code == 200
    assert b"Quality: Good" in quality_resp.data
    assert b"Continue to AI Demo Analysis" in quality_resp.data

    # 4. Run simulated AI analysis + verify overlay image serves to logged-in user
    with e2e_app.app_context():
        rec = Record.query.filter_by(demo_id="DEMO-2026-0013").first()
        assert rec is not None
        rec_id = rec.id

    analyze_csrf = _extract_csrf(quality_resp.data)
    analysis_resp = client.post(
        f"/scan/{rec_id}/analyze",
        data={"csrf_token": analyze_csrf},
        follow_redirects=True,
    )
    assert analysis_resp.status_code == 200
    assert b"SIMULATED DEMO RESULT" in analysis_resp.data
    assert b"SIMULATED EXPLANATION" in analysis_resp.data

    with e2e_app.app_context():
        rec = db.session.get(Record, rec_id)
        assert rec.overlay_filename is not None
        overlay_name = rec.overlay_filename

    overlay_resp = client.get(f"/uploads/{overlay_name}")
    assert overlay_resp.status_code == 200

    # 5. Operator uploads a deliberately blurry image -> blocked from analysis
    blur_img = tmp_path / "blurry.png"
    _draw_synthetic_cassette(str(blur_img), "Saliva swab strip", "DEMO-2026-0014", variant="blurry", show_test_line=True)
    scan_page2 = client.get("/scan")
    scan_csrf2 = _extract_csrf(scan_page2.data)
    with open(blur_img, "rb") as fh:
        retake_resp = client.post(
            "/scan",
            data={
                "csrf_token": scan_csrf2,
                "demo_id": "DEMO-2026-0014",
                "kit_type": "Saliva swab strip",
                "kit_image": (fh, "blur_cassette.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
    assert retake_resp.status_code == 200
    assert b"Quality: Needs Retake" in retake_resp.data
    assert b"Retake / Upload another image" in retake_resp.data

    # 6. Operator logs out, Reviewer logs in and reviews DEMO-2026-0013
    logout_csrf = _extract_csrf(retake_resp.data)
    client.post("/logout", data={"csrf_token": logout_csrf}, follow_redirects=True)

    rev_login_page = client.get("/login")
    rev_csrf = _extract_csrf(rev_login_page.data)
    client.post(
        "/login",
        data={"csrf_token": rev_csrf, "username": "reviewer", "password": "Review@123"},
        follow_redirects=True,
    )

    rev_detail = client.get(f"/review/{rec_id}")
    assert rev_detail.status_code == 200
    rev_form_csrf = _extract_csrf(rev_detail.data)
    rev_submit = client.post(
        f"/review/{rec_id}",
        data={
            "csrf_token": rev_form_csrf,
            "review_status": "Reviewed",
            "comment": "Verified simulated demo cassette overlay and quality check.",
        },
        follow_redirects=True,
    )
    assert rev_submit.status_code == 200
    assert b"Reviewed" in rev_submit.data

    # 7. Reviewer logs out, Admin logs in and verifies audit chain + analytics + future
    logout_csrf2 = _extract_csrf(rev_submit.data)
    client.post("/logout", data={"csrf_token": logout_csrf2}, follow_redirects=True)

    adm_login = client.get("/login")
    adm_csrf = _extract_csrf(adm_login.data)
    client.post(
        "/login",
        data={"csrf_token": adm_csrf, "username": "admin", "password": "Admin@123"},
        follow_redirects=True,
    )

    assert client.get("/records").status_code == 200
    assert client.get(f"/records/{rec_id}").status_code == 200

    audit_resp = client.get("/audit/verify")
    assert audit_resp.status_code == 200
    assert b"Chain intact" in audit_resp.data

    assert client.get("/analytics").status_code == 200
    for endpoint in (
        "/api/analytics/summary",
        "/api/analytics/quality",
        "/api/analytics/reviews",
        "/api/analytics/classifications",
        "/api/analytics/timeline",
    ):
        api_resp = client.get(endpoint)
        assert api_resp.status_code == 200
        assert api_resp.is_json

    future_resp = client.get("/future")
    assert future_resp.status_code == 200
    assert b"Planned" in future_resp.data

    assert client.get("/nonexistent-page").status_code == 404
