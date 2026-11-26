"""Tamper-evident hash-chained audit logging service."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any
from sqlalchemy import event
from models import AuditEntry, db

GENESIS_HASH = "0" * 64


def compute_entry_hash(
    prev_hash: str,
    record_id: int | None,
    actor_username: str,
    actor_role: str,
    action: str,
    details_json: str,
    timestamp_iso: str,
) -> str:
    """Compute the SHA-256 hash linking an audit entry to its predecessor."""
    record_token = str(record_id) if record_id is not None else "NONE"
    payload = (
        f"{prev_hash}|{record_token}|{actor_username}|"
        f"{actor_role}|{action}|{details_json}|{timestamp_iso}"
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def log_audit_event(
    action: str,
    actor_username: str,
    actor_role: str,
    details: dict[str, Any] | None = None,
    record_id: int | None = None,
    commit: bool = False,
) -> AuditEntry:
    """Append a new tamper-evident audit entry to the hash chain."""
    last_entry = AuditEntry.query.order_by(AuditEntry.id.desc()).first()
    prev_hash = last_entry.entry_hash if last_entry else GENESIS_HASH

    details_json = json.dumps(details or {}, sort_keys=True, separators=(",", ":"))
    timestamp_iso = datetime.now(timezone.utc).isoformat()
    entry_hash = compute_entry_hash(
        prev_hash=prev_hash,
        record_id=record_id,
        actor_username=actor_username,
        actor_role=actor_role,
        action=action,
        details_json=details_json,
        timestamp_iso=timestamp_iso,
    )

    entry = AuditEntry(
        record_id=record_id,
        actor_username=actor_username,
        actor_role=actor_role,
        action=action,
        details=details_json,
        timestamp=timestamp_iso,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )
    db.session.add(entry)
    db.session.flush()
    if commit:
        db.session.commit()
    return entry


def verify_audit_chain() -> dict[str, Any]:
    """Recompute every entry hash from genesis and verify chain integrity."""
    entries = AuditEntry.query.order_by(AuditEntry.id.asc()).all()
    expected_prev = GENESIS_HASH
    checked_at = datetime.now(timezone.utc).isoformat()

    for entry in entries:
        if entry.prev_hash != expected_prev:
            return {
                "intact": False,
                "total_entries": len(entries),
                "broken_entry_id": entry.id,
                "reason": (
                    f"Entry #{entry.id} prev_hash mismatch "
                    f"(expected {expected_prev[:12]}..., found {entry.prev_hash[:12]}...)."
                ),
                "checked_at": checked_at,
            }

        recomputed = compute_entry_hash(
            prev_hash=entry.prev_hash,
            record_id=entry.record_id,
            actor_username=entry.actor_username,
            actor_role=entry.actor_role,
            action=entry.action,
            details_json=entry.details,
            timestamp_iso=entry.timestamp,
        )
        if recomputed != entry.entry_hash:
            return {
                "intact": False,
                "total_entries": len(entries),
                "broken_entry_id": entry.id,
                "reason": (
                    f"Entry #{entry.id} ({entry.action}) payload hash mismatch. "
                    "Record content appears modified outside the application."
                ),
                "checked_at": checked_at,
            }

        expected_prev = entry.entry_hash

    return {
        "intact": True,
        "total_entries": len(entries),
        "broken_entry_id": None,
        "reason": None,
        "checked_at": checked_at,
    }


@event.listens_for(AuditEntry, "before_update")
def _prevent_audit_update(mapper: Any, connection: Any, target: AuditEntry) -> None:
    """Enforce append-only audit semantics through the SQLAlchemy ORM."""
    raise RuntimeError("AuditEntry rows are append-only and cannot be updated.")


@event.listens_for(AuditEntry, "before_delete")
def _prevent_audit_delete(mapper: Any, connection: Any, target: AuditEntry) -> None:
    """Prevent deletion of audit entries through the SQLAlchemy ORM."""
    raise RuntimeError("AuditEntry rows are append-only and cannot be deleted.")
