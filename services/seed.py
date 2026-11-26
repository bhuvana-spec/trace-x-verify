"""Synthetic sample data generator for TRACE-X Verify.

Creates 3 demo accounts and 12 synthetic Pillow test-strip images (no real
medical or personal data) along with valid hash-chained audit entries.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import timedelta
from typing import Any
from PIL import Image, ImageDraw, ImageFilter
from models import AuditEntry, Record, User, db, utc_now
from services.analysis import run_simulated_analysis
from services.audit import log_audit_event
from services.quality import evaluate_image_quality


def _draw_synthetic_cassette(
    output_path: str,
    kit_type: str,
    demo_id: str,
    variant: str = "good",
    show_test_line: bool = False,
    faint_line: bool = False,
) -> str:
    """Render a synthetic test-strip cassette image with Pillow and return SHA-256."""
    width, height = 720, 520
    # Matte slate lab-bench background for balanced exposure and cassette contrast
    bg_color = (108, 122, 138)
    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # Subtle bench grid lines for realistic texture & edge density
    for gx in range(40, width, 60):
        draw.line([(gx, 0), (gx, height)], fill=(96, 110, 126), width=1)
    for gy in range(40, height, 60):
        draw.line([(0, gy), (width, gy)], fill=(96, 110, 126), width=1)

    # Cassette outer shadow + plastic housing
    draw.rounded_rectangle([118, 128, 608, 402], radius=28, fill=(186, 196, 208))
    draw.rounded_rectangle([110, 120, 600, 394], radius=28, fill=(249, 250, 252), outline=(148, 163, 184), width=3)

    # Header bar on cassette
    draw.rounded_rectangle([130, 140, 580, 182], radius=10, fill=(11, 37, 69))
    draw.text((146, 153), f"TRACE-X SYNTHETIC DEMO | {kit_type[:22]}", fill=(255, 255, 255))
    draw.text((468, 153), demo_id, fill=(153, 246, 228))

    # Sample well on left ("S")
    draw.ellipse([148, 228, 224, 304], fill=(226, 232, 240), outline=(100, 116, 139), width=3)
    draw.ellipse([162, 242, 210, 290], fill=(241, 245, 249), outline=(148, 163, 184), width=2)
    draw.text((181, 314), "S", fill=(15, 23, 42))

    # Result window in middle/right
    draw.rounded_rectangle([258, 212, 548, 320], radius=12, fill=(255, 255, 255), outline=(71, 85, 105), width=3)
    # Strip membrane inside window
    draw.rectangle([274, 232, 532, 300], fill=(252, 250, 246), outline=(203, 213, 225), width=1)

    # Control line ("C")
    draw.rectangle([338, 234, 348, 298], fill=(190, 24, 93))
    draw.text((339, 326), "C", fill=(15, 23, 42))

    # Test line ("T")
    if show_test_line:
        line_color = (225, 160, 175) if faint_line else (190, 24, 93)
        draw.rectangle([442, 234, 452, 298], fill=line_color)
    draw.text((443, 326), "T", fill=(15, 23, 42))

    # Footer markings
    draw.text((140, 358), "ACADEMIC SYNTHETIC TEST-KIT SPECIMEN - NOT MEDICAL", fill=(100, 116, 139))

    # Apply deliberate quality degradations for retake demos
    if variant == "blurry":
        img = img.filter(ImageFilter.GaussianBlur(radius=5.0))
    elif variant == "dark":
        img = img.point(lambda p: int(p * 0.20))
    elif variant == "bright":
        img = img.point(lambda p: int(218 + (p / 255.0) * 35))

    img.save(output_path, format="PNG")
    with open(output_path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def seed_initial_data(app_config: dict[str, Any]) -> None:
    """Seed 3 demo users and 12 synthetic records if the database is empty."""
    if User.query.first() is not None:
        return

    upload_folder = app_config["UPLOAD_FOLDER"]
    os.makedirs(upload_folder, exist_ok=True)

    # 1. Seed 3 demo users
    admin = User(username="admin", full_name="Dr. Elena Vance (Admin)", role="admin")
    admin.set_password("Admin@123")

    reviewer = User(username="reviewer", full_name="Marcus Chen (Reviewer)", role="reviewer")
    reviewer.set_password("Review@123")

    operator = User(username="operator", full_name="Priya Nair (Operator)", role="operator")
    operator.set_password("Operator@123")

    db.session.add_all([admin, reviewer, operator])
    db.session.flush()

    log_audit_event(
        action="system_seeded",
        actor_username="system",
        actor_role="system",
        details={"users_seeded": ["admin", "reviewer", "operator"]},
    )

    now = utc_now()
    sample_specs = [
        ("DEMO-2026-0001", "Cassette 5-panel", "good", True, False, "Reviewed", "Verified simulated negative control line visibility; academic demo approved.", 5),
        ("DEMO-2026-0002", "Urine cup panel", "good", False, False, "Reviewed", "Clear control band in demo fixture. Logged for baseline demonstration.", 5),
        ("DEMO-2026-0003", "Saliva swab strip", "blurry", True, False, "Retake Needed", None, 4),
        ("DEMO-2026-0004", "Cassette 5-panel", "good", True, True, "Requires Further Review", "Simulated confidence borderline; requesting secondary human inspection.", 4),
        ("DEMO-2026-0005", "Urine cup panel", "good", False, False, "Pending", None, 3),
        ("DEMO-2026-0006", "Other demo kit", "dark", False, False, "Retake Needed", None, 3),
        ("DEMO-2026-0007", "Saliva swab strip", "good", True, False, "Reviewed", "Reviewed simulated explanation overlay and confirmed demo record.", 2),
        ("DEMO-2026-0008", "Cassette 5-panel", "good", True, True, "Pending", None, 2),
        ("DEMO-2026-0009", "Urine cup panel", "bright", True, False, "Retake Needed", None, 1),
        ("DEMO-2026-0010", "Cassette 5-panel", "good", False, False, "Reviewed", "Completed human review check on synthetic cassette fixture.", 1),
        ("DEMO-2026-0011", "Saliva swab strip", "good", True, True, "Requires Further Review", "Faint synthetic band simulation flagged for supervisor review.", 0),
        ("DEMO-2026-0012", "Other demo kit", "good", True, False, "Pending", None, 0),
    ]

    for (
        demo_id,
        kit_type,
        variant,
        show_t,
        faint_t,
        target_review_status,
        review_comment,
        days_ago,
    ) in sample_specs:
        filename = f"seed_{uuid.uuid4().hex[:12]}.png"
        filepath = os.path.join(upload_folder, filename)
        sha256_hex = _draw_synthetic_cassette(
            output_path=filepath,
            kit_type=kit_type,
            demo_id=demo_id,
            variant=variant,
            show_test_line=show_t,
            faint_line=faint_t,
        )

        quality = evaluate_image_quality(filepath, app_config)
        created_at = now - timedelta(days=days_ago, hours=len(demo_id) % 5)

        record = Record(
            demo_id=demo_id,
            kit_type=kit_type,
            image_filename=filename,
            image_sha256=sha256_hex,
            created_at=created_at,
            created_by=operator.id,
            quality_status=quality["status"],
            quality_json=json.dumps(quality),
            analysis_status="Blocked (Retake Needed)" if quality["status"] == "Needs Retake" else "Not Run",
            review_status="Retake Needed" if quality["status"] == "Needs Retake" else "Pending",
        )
        db.session.add(record)
        db.session.flush()

        log_audit_event(
            action="record_created",
            actor_username=operator.username,
            actor_role=operator.role,
            record_id=record.id,
            details={"demo_id": demo_id, "kit_type": kit_type, "seeded": True},
        )
        log_audit_event(
            action="image_uploaded",
            actor_username=operator.username,
            actor_role=operator.role,
            record_id=record.id,
            details={"image_filename": filename, "sha256": sha256_hex[:16]},
        )
        log_audit_event(
            action="quality_checked",
            actor_username=operator.username,
            actor_role=operator.role,
            record_id=record.id,
            details={"quality_status": quality["status"], "overall_score": quality["overall_score"]},
        )

        if quality["status"] == "Good":
            overlay_filename = f"overlay_{uuid.uuid4().hex[:12]}.png"
            overlay_path = os.path.join(upload_folder, overlay_filename)
            analysis = run_simulated_analysis(filepath, sha256_hex, overlay_path)

            record.analysis_status = "Complete"
            record.demo_label = analysis["demo_label"]
            record.confidence = analysis["confidence"]
            record.uncertainty = analysis["uncertainty"]
            record.explanation_json = json.dumps(analysis["explanation"])
            record.overlay_filename = overlay_filename

            # Respect automatic flagging for uncertain/inconclusive cases unless already Reviewed
            if target_review_status == "Pending" and analysis["flagged_uncertain"]:
                record.review_status = "Requires Further Review"
            else:
                record.review_status = target_review_status

            log_audit_event(
                action="analysis_run",
                actor_username=operator.username,
                actor_role=operator.role,
                record_id=record.id,
                details={
                    "simulated": True,
                    "demo_label": analysis["demo_label"],
                    "confidence": analysis["confidence"],
                },
            )

            if target_review_status in {"Reviewed", "Requires Further Review"}:
                record.reviewer_id = reviewer.id
                record.reviewer_comment = review_comment
                record.reviewed_at = created_at + timedelta(hours=1)
                log_audit_event(
                    action="review_status_change",
                    actor_username=reviewer.username,
                    actor_role=reviewer.role,
                    record_id=record.id,
                    details={"new_status": record.review_status},
                )
                if review_comment:
                    log_audit_event(
                        action="comment_added",
                        actor_username=reviewer.username,
                        actor_role=reviewer.role,
                        record_id=record.id,
                        details={"comment_length": len(review_comment)},
                    )

    db.session.commit()
