"""Human verification queue and decision submission routes."""

from __future__ import annotations

import json
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from models import AuditEntry, Record, db, utc_now
from routes.helpers import login_required, roles_required
from services.audit import log_audit_event

review_bp = Blueprint("review", __name__)

ALLOWED_REVIEW_STATUSES = {"Pending", "Requires Further Review", "Reviewed"}


@review_bp.route("/review")
@login_required
def review_list():
    """List analysed cases with status filters and record ID search."""
    status_filter = request.args.get("status", "awaiting").strip()
    search_query = request.args.get("q", "").strip()

    query = Record.query.filter(Record.analysis_status == "Complete")

    if status_filter == "awaiting":
        query = query.filter(Record.review_status.in_(["Pending", "Requires Further Review"]))
    elif status_filter in ALLOWED_REVIEW_STATUSES:
        query = query.filter(Record.review_status == status_filter)

    if search_query:
        query = query.filter(Record.demo_id.ilike(f"%{search_query}%"))

    records = query.order_by(Record.created_at.desc()).all()
    return render_template(
        "review_list.html",
        records=records,
        status_filter=status_filter,
        search_query=search_query,
    )


@review_bp.route("/review/<int:record_id>", methods=["GET", "POST"])
@login_required
def review_detail(record_id: int):
    """Display full scan context and allow reviewers/admins to submit decisions."""
    record = db.session.get(Record, record_id)
    if record is None:
        abort(404)

    if request.method == "POST":
        if not g.current_user.can_review():
            log_audit_event(
                action="failed_verification_attempt",
                actor_username=g.current_user.username,
                actor_role=g.current_user.role,
                record_id=record.id,
                details={"reason": "operator_attempted_review_submit"},
                commit=True,
            )
            abort(403)

        if record.analysis_status != "Complete":
            flash("Cannot review a record until simulated analysis is complete.", "danger")
            return redirect(url_for("review.review_detail", record_id=record.id))

        new_status = request.form.get("review_status", "").strip()
        comment = request.form.get("comment", "").strip()

        if new_status not in ALLOWED_REVIEW_STATUSES:
            flash("Invalid review status selected.", "danger")
            return redirect(url_for("review.review_detail", record_id=record.id))

        if new_status == "Requires Further Review" and not comment:
            flash(
                "A reviewer comment is required when setting status to 'Requires Further Review'.",
                "danger",
            )
            return redirect(url_for("review.review_detail", record_id=record.id))

        if new_status == "Reviewed" and record.is_uncertain_case and len(comment) < 10:
            flash(
                "Uncertain, Inconclusive, or low-confidence (<70%) cases cannot be marked 'Reviewed' "
                "without a comment of at least 10 characters.",
                "danger",
            )
            return redirect(url_for("review.review_detail", record_id=record.id))

        old_status = record.review_status
        record.review_status = new_status
        record.reviewer_id = g.current_user.id
        if comment:
            record.reviewer_comment = comment
        record.reviewed_at = utc_now()

        log_audit_event(
            action="review_status_change",
            actor_username=g.current_user.username,
            actor_role=g.current_user.role,
            record_id=record.id,
            details={"old_status": old_status, "new_status": new_status},
        )
        if comment:
            log_audit_event(
                action="comment_added",
                actor_username=g.current_user.username,
                actor_role=g.current_user.role,
                record_id=record.id,
                details={"comment": comment},
            )
        db.session.commit()

        flash(f"Review decision saved for {record.demo_id} ({new_status}).", "success")
        return redirect(url_for("review.review_detail", record_id=record.id))

    quality = json.loads(record.quality_json)
    explanation = (
        json.loads(record.explanation_json)
        if record.explanation_json
        else {"regions": [], "label": ""}
    )
    history = (
        AuditEntry.query.filter_by(record_id=record.id)
        .filter(AuditEntry.action.in_(["review_status_change", "comment_added"]))
        .order_by(AuditEntry.id.desc())
        .all()
    )
    parsed_history = []
    for item in history:
        try:
            details = json.loads(item.details)
        except ValueError:
            details = {}
        parsed_history.append(
            {
                "actor_username": item.actor_username,
                "actor_role": item.actor_role,
                "action": item.action,
                "details": details,
                "timestamp": item.timestamp,
            }
        )

    return render_template(
        "review_detail.html",
        record=record,
        quality=quality,
        explanation=explanation,
        review_history=parsed_history,
    )
