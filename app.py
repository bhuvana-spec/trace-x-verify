"""Flask application factory and entry point for TRACE-X Verify."""

from __future__ import annotations

import os
from flask import Flask, g, render_template
from flask_wtf.csrf import CSRFProtect
from config import Config
from models import db
from routes.analytics import analytics_bp
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.future import future_bp
from routes.helpers import load_current_user
from routes.records import records_bp
from routes.review import review_bp
from routes.scan import scan_bp
import services.audit  # noqa: F401  (registers SQLAlchemy append-only event listeners)
from services.seed import seed_initial_data

csrf = CSRFProtect()


def create_app(test_config: dict | None = None) -> Flask:
    """Create, configure, initialize, and return the Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(scan_bp)
    app.register_blueprint(review_bp)
    app.register_blueprint(records_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(future_bp)

    @app.before_request
    def _attach_user() -> None:
        load_current_user()

    @app.context_processor
    def _inject_globals() -> dict:
        return {
            "current_user": getattr(g, "current_user", None),
            "app_disclaimer": (
                "Academic demonstration prototype. Not a certified medical diagnostic system. "
                "Do not use for real drug-use decisions."
            ),
        }

    # Custom themed error pages
    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def payload_too_large(_err):
        return render_template("errors/413.html"), 413

    @app.errorhandler(500)
    def internal_error(_err):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    with app.app_context():
        db.create_all()
        if not app.config.get("SKIP_SEED", False):
            seed_initial_data(app.config)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
