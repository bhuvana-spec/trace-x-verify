"""Analytics dashboard view and JSON API endpoints for Chart.js."""

from __future__ import annotations

from collections import Counter, defaultdict
from flask import Blueprint, jsonify, render_template
from models import Record
from routes.helpers import login_required

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/analytics")
@login_required
def analytics_page():
    """Render the technology and review analytics page."""
    reviewed_records = (
        Record.query.filter(Record.reviewed_at.isnot(None))
        .order_by(Record.reviewed_at.desc())
        .limit(15)
        .all()
    )
    return render_template("analytics.html", reviewed_records=reviewed_records)


@analytics_bp.route("/api/analytics/summary")
@login_required
def api_summary():
    """Return high-level summary metrics for analytics cards."""
    records = Record.query.all()
    total_scans = len(records)
    good_count = sum(1 for r in records if r.quality_status == "Good")
    retake_count = sum(1 for r in records if r.quality_status == "Needs Retake")
    pending_count = sum(
        1 for r in records if r.review_status in {"Pending", "Requires Further Review"}
    )
    reviewed_count = sum(1 for r in records if r.review_status == "Reviewed")

    return jsonify(
        {
            "total_scans": total_scans,
            "quality_good": good_count,
            "quality_retake": retake_count,
            "reviews_pending": pending_count,
            "reviews_completed": reviewed_count,
        }
    )


@analytics_bp.route("/api/analytics/quality")
@login_required
def api_quality():
    """Return Good vs Needs Retake counts for the doughnut chart."""
    good_count = Record.query.filter_by(quality_status="Good").count()
    retake_count = Record.query.filter_by(quality_status="Needs Retake").count()
    return jsonify(
        {
            "labels": ["Good", "Needs Retake"],
            "values": [good_count, retake_count],
        }
    )


@analytics_bp.route("/api/analytics/reviews")
@login_required
def api_reviews():
    """Return review status counts for the bar chart."""
    counts = Counter(r.review_status for r in Record.query.all())
    labels = ["Pending", "Requires Further Review", "Reviewed", "Retake Needed"]
    values = [counts.get(lbl, 0) for lbl in labels]
    return jsonify({"labels": labels, "values": values})


@analytics_bp.route("/api/analytics/classifications")
@login_required
def api_classifications():
    """Return simulated demo classification counts for the pie chart."""
    analysed = Record.query.filter_by(analysis_status="Complete").all()
    counts = Counter(r.demo_label for r in analysed if r.demo_label)
    labels = ["Negative", "Positive", "Inconclusive"]
    values = [counts.get(lbl, 0) for lbl in labels]
    return jsonify(
        {
            "simulated": True,
            "note": "Simulated demo classifications only (no trained medical model).",
            "labels": labels,
            "values": values,
        }
    )


@analytics_bp.route("/api/analytics/timeline")
@login_required
def api_timeline():
    """Return scans per day counts for the line chart."""
    per_day: dict[str, int] = defaultdict(int)
    for record in Record.query.order_by(Record.created_at.asc()).all():
        day_str = record.created_at.strftime("%Y-%m-%d")
        per_day[day_str] += 1

    sorted_days = sorted(per_day.keys())
    return jsonify(
        {
            "labels": sorted_days,
            "values": [per_day[d] for d in sorted_days],
        }
    )
