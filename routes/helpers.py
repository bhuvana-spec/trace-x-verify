"""Shared authentication, authorization, and validation helpers for routes."""

from __future__ import annotations

import os
import re
import uuid
from functools import wraps
from typing import Any, Callable
from flask import abort, current_app, flash, g, redirect, request, session, url_for
from werkzeug.utils import secure_filename
from models import Record, User, db
from services.audit import log_audit_event

DEMO_ID_PATTERN = re.compile(r"^DEMO-\d{4}-\d{4}$")

KIT_TYPE_CHOICES = [
    "Urine cup panel",
    "Saliva swab strip",
    "Cassette 5-panel",
    "Other demo kit",
]


def load_current_user() -> User | None:
    """Load the logged-in User object onto flask.g if present in session."""
    user_id = session.get("user_id")
    if not user_id:
        g.current_user = None
        return None
    user = db.session.get(User, user_id)
    if user is None:
        session.clear()
    g.current_user = user
    return user


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Require an authenticated session to access the route."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = getattr(g, "current_user", None) or load_current_user()
        if user is None:
            if request.path.startswith("/api/"):
                return {"error": "Authentication required"}, 401
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def roles_required(*allowed_roles: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Restrict access to users whose role is in allowed_roles."""

    def decorator(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            user = getattr(g, "current_user", None) or load_current_user()
            if user is None:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if user.role not in allowed_roles:
                log_audit_event(
                    action="failed_verification_attempt",
                    actor_username=user.username,
                    actor_role=user.role,
                    details={
                        "reason": "insufficient_role",
                        "required_roles": list(allowed_roles),
                        "path": request.path,
                    },
                    commit=True,
                )
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def allowed_extension(filename: str) -> bool:
    """Check if filename has an allowed image extension."""
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


def generate_secure_upload_name(original_filename: str, prefix: str = "kit") -> str:
    """Generate a non-predictable filename preserving a safe lowercase extension."""
    cleaned = secure_filename(original_filename)
    ext = cleaned.rsplit(".", 1)[1].lower() if "." in cleaned else "png"
    if ext not in current_app.config["ALLOWED_EXTENSIONS"]:
        ext = "png"
    return f"{prefix}_{uuid.uuid4().hex}.{ext}"


def suggest_next_demo_id() -> str:
    """Suggest the next free DEMO-YYYY-NNNN identifier."""
    year = 2026
    existing = Record.query.with_entities(Record.demo_id).all()
    max_seq = 0
    prefix = f"DEMO-{year}-"
    for (demo_id,) in existing:
        if demo_id.startswith(prefix):
            tail = demo_id[len(prefix):]
            if tail.isdigit():
                max_seq = max(max_seq, int(tail))
    return f"{prefix}{max_seq + 1:04d}"


def safe_upload_path(filename: str) -> str:
    """Resolve an upload path safely inside the configured UPLOAD_FOLDER."""
    safe_name = os.path.basename(filename)
    return os.path.join(current_app.config["UPLOAD_FOLDER"], safe_name)
