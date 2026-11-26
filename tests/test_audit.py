"""Tests for the tamper-evident SHA-256 hash-chained audit log."""

from __future__ import annotations

import pytest
from sqlalchemy import text
from models import AuditEntry, db
from services.audit import verify_audit_chain


def test_seeded_audit_chain_is_intact(app):
    with app.app_context():
        result = verify_audit_chain()
        assert result["intact"] is True
        assert result["total_entries"] > 0
        assert result["broken_entry_id"] is None


def test_manual_sql_tampering_is_detected(app):
    with app.app_context():
        target = AuditEntry.query.order_by(AuditEntry.id.asc()).offset(2).first()
        assert target is not None

        db.session.execute(
            text("UPDATE audit_entries SET action = 'tampered_action' WHERE id = :eid"),
            {"eid": target.id},
        )
        db.session.commit()

        result = verify_audit_chain()
        assert result["intact"] is False
        assert result["broken_entry_id"] == target.id


def test_orm_update_and_delete_are_blocked(app):
    with app.app_context():
        entry = AuditEntry.query.first()
        assert entry is not None

        entry.action = "modified_via_orm"
        with pytest.raises(RuntimeError, match="append-only"):
            db.session.commit()
        db.session.rollback()

        db.session.delete(entry)
        with pytest.raises(RuntimeError, match="append-only"):
            db.session.commit()
        db.session.rollback()
