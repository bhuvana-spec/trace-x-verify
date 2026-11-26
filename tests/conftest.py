"""Pytest fixtures for TRACE-X Verify."""

from __future__ import annotations

import pytest
from app import create_app
from models import db


@pytest.fixture()
def app(tmp_path):
    """Create an isolated Flask app backed by a temporary SQLite DB and uploads folder."""
    db_file = tmp_path / "test_tracex.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    flask_app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "UPLOAD_FOLDER": str(upload_dir),
            "SKIP_SEED": False,
        }
    )
    yield flask_app

    with flask_app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Return a Flask test client."""
    return app.test_client()
