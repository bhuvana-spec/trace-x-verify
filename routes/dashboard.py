"""Dashboard overview routes."""

from __future__ import annotations

import json
from flask import Blueprint, render_template
from models import AuditEntry, Record
from routes.helpers import login_required

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
@login_required
def index():
    """Render the main overview dashboard with KPI cards and recent activity."""
    total_records = Record.query.count()
    pending_reviews = Record.query.filter(
        Record.review_status.in_(["Pending", "Requires Further Review"])
    ).count()
    completed_reviews = Record.query.filter_by(review_status="Reviewed").count()
    retakes_needed = Record.query.filter_by(quality_status="Needs Retake").count()

    latest_entries = AuditEntry.query.order_by(AuditEntry.id.desc()).limit(8).all()
    recent_activity = []
    for entry in latest_entries:
        try:
            parsed_details = json.loads(entry.details)
        except ValueError:
            parsed_details = {}
        recent_activity.append(
            {
                "id": entry.id,
                "record_id": entry.record_id,
                "actor_username": entry.actor_username,
                "actor_role": entry.actor_role,
                "action": entry.action,
                "details": parsed_details,
                "timestamp": entry.timestamp,
            }
        )

    stats = {
        "total_records": total_records,
        "pending_reviews": pending_reviews,
        "completed_reviews": completed_reviews,
        "retakes_needed": retakes_needed,
    }
    return render_template(
        "dashboard.html",
        stats=stats,
        recent_activity=recent_activity,
    )
