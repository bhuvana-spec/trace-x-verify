"""Authentication routes (login and logout) with audit logging."""

from __future__ import annotations

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from models import User
from services.audit import log_audit_event

auth_bp = Blueprint("auth", __name__)


def _safe_next_url(next_url: str | None) -> str | None:
    """Allow only local relative redirect paths."""
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return next_url
    return None


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate a demo user and establish a Flask session."""
    if getattr(g, "current_user", None) is not None:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        next_target = _safe_next_url(request.form.get("next") or request.args.get("next"))

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session.clear()
            session["user_id"] = user.id
            log_audit_event(
                action="login",
                actor_username=user.username,
                actor_role=user.role,
                details={"method": "password"},
                commit=True,
            )
            flash(f"Signed in as {user.full_name}.", "success")
            return redirect(next_target or url_for("dashboard.index"))

        log_audit_event(
            action="failed_verification_attempt",
            actor_username=username or "anonymous",
            actor_role="unknown",
            details={"reason": "invalid_credentials", "path": "/login"},
            commit=True,
        )
        flash("Invalid username or password. Please try again.", "danger")

    return render_template("login.html", next_url=request.args.get("next", ""))


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Log out the current user and record the audit event."""
    user = getattr(g, "current_user", None)
    if user is not None:
        log_audit_event(
            action="logout",
            actor_username=user.username,
            actor_role=user.role,
            details={"method": "user_action"},
            commit=True,
        )
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
