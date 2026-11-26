"""SQLAlchemy database models for TRACE-X Verify."""

from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class User(db.Model):
    """Demo application user with role-based permissions."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(32), nullable=False, default="operator")
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    def set_password(self, raw_password: str) -> None:
        """Hash and store a plaintext password using Werkzeug."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify a plaintext password against the stored hash."""
        return check_password_hash(self.password_hash, raw_password)

    def can_review(self) -> bool:
        """Return True if the user is permitted to submit human review decisions."""
        return self.role in {"reviewer", "admin"}

    def is_admin(self) -> bool:
        """Return True if the user has administrator privileges."""
        return self.role == "admin"


class Record(db.Model):
    """Academic demonstration test-kit scan record."""

    __tablename__ = "records"

    id = db.Column(db.Integer, primary_key=True)
    demo_id = db.Column(db.String(32), unique=True, nullable=False, index=True)
    kit_type = db.Column(db.String(64), nullable=False)
    image_filename = db.Column(db.String(255), nullable=False)
    image_sha256 = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    # Smart image quality evaluation fields
    quality_status = db.Column(db.String(32), nullable=False)
    quality_json = db.Column(db.Text, nullable=False)

    # Simulated AI analysis & explainability fields
    analysis_status = db.Column(db.String(32), nullable=False, default="Not Run")
    demo_label = db.Column(db.String(32), nullable=True)
    confidence = db.Column(db.Float, nullable=True)
    uncertainty = db.Column(db.String(32), nullable=True)
    explanation_json = db.Column(db.Text, nullable=True)
    overlay_filename = db.Column(db.String(255), nullable=True)

    # Human verification fields
    review_status = db.Column(db.String(32), nullable=False, default="Pending")
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    reviewer_comment = db.Column(db.Text, nullable=True)
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    creator = db.relationship("User", foreign_keys=[created_by], lazy="joined")
    reviewer = db.relationship("User", foreign_keys=[reviewer_id], lazy="joined")
    audit_entries = db.relationship(
        "AuditEntry",
        backref="record",
        order_by="AuditEntry.id.asc()",
        lazy="select",
    )

    @property
    def is_uncertain_case(self) -> bool:
        """Return True if the simulated result is low-confidence or Inconclusive."""
        if self.demo_label == "Inconclusive":
            return True
        if self.confidence is not None and self.confidence < 70.0:
            return True
        return False


class AuditEntry(db.Model):
    """Append-only, SHA-256 hash-chained audit log entry."""

    __tablename__ = "audit_entries"

    id = db.Column(db.Integer, primary_key=True)
    record_id = db.Column(
        db.Integer, db.ForeignKey("records.id"), nullable=True, index=True
    )
    actor_username = db.Column(db.String(64), nullable=False)
    actor_role = db.Column(db.String(32), nullable=False)
    action = db.Column(db.String(64), nullable=False)
    details = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.String(40), nullable=False)
    prev_hash = db.Column(db.String(64), nullable=False)
    entry_hash = db.Column(db.String(64), nullable=False, unique=True)
