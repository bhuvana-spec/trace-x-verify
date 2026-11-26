"""Digital records catalog, timeline detail, and admin audit verification routes."""

from __future__ import annotations

import json
from flask import Blueprint, abort, render_template, request
from models import AuditEntry, Record, db
from routes.helpers import login_required, roles_required
from services.audit import verify_audit_chain

records_bp = Blueprint("records", __name__)


@records_bp.route("/records")
@login_required
def records_list():
    """Searchable, sortable, and paginated table of digital demo records."""
    search_query = request.args.get("q", "").strip()
    sort_by = request.args.get("sort", "created_at").strip()
    sort_dir = request.args.get("dir", "desc").strip().lower()
    page = request.args.get("page", 1, type=int)
    per_page = 8

    sort_columns = {
        "demo_id": Record.demo_id,
        "created_at": Record.created_at,
        "kit_type": Record.kit_type,
        "quality_status": Record.quality_status,
        "analysis_status": Record.analysis_status,
        "review_status": Record.review_status,
    }
    column = sort_columns.get(sort_by, Record.created_at)
    order_clause = column.asc() if sort_dir == "asc" else column.desc()

    query = Record.query
    if search_query:
        like = f"%{search_query}%"
        query = query.filter(
            db.or_(
                Record.demo_id.ilike(like),
                Record.kit_type.ilike(like),
                Record.review_status.ilike(like),
                Record.reviewer_comment.ilike(like),
            )
        )

    pagination = query.order_by(order_clause).paginate(
        page=max(1, page), per_page=per_page, error_out=False
    )

    return render_template(
        "records_list.html",
        records=pagination.items,
        pagination=pagination,
        search_query=search_query,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@records_bp.route("/records/<int:record_id>")
@login_required
def record_detail(record_id: int):
    """Display full record metadata and chronological audit timeline."""
    record = db.session.get(Record, record_id)
    if record is None:
        abort(404)

    quality = json.loads(record.quality_json)
    explanation = (
        json.loads(record.explanation_json)
        if record.explanation_json
        else None
    )
    timeline = []
    for entry in record.audit_entries:
        try:
            details = json.loads(entry.details)
        except ValueError:
            details = {}
        timeline.append(
            {
                "id": entry.id,
                "actor_username": entry.actor_username,
                "actor_role": entry.actor_role,
                "action": entry.action,
                "details": details,
                "timestamp": entry.timestamp,
                "entry_hash": entry.entry_hash,
            }
        )

    return render_template(
        "record_detail.html",
        record=record,
        quality=quality,
        explanation=explanation,
        timeline=timeline,
    )


@records_bp.route("/audit/verify")
@login_required
@roles_required("admin")
def audit_verify():
    """Admin-only view that recomputes and verifies the entire SHA-256 audit chain."""
    verification = verify_audit_chain()
    recent_entries = AuditEntry.query.order_by(AuditEntry.id.desc()).limit(25).all()
    return render_template(
        "audit_verify.html",
        verification=verification,
        recent_entries=recent_entries,
    )
