"""Image upload, smart quality check, and simulated AI analysis routes."""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from PIL import Image, UnidentifiedImageError
from models import Record, db, utc_now
from routes.helpers import (
    DEMO_ID_PATTERN,
    KIT_TYPE_CHOICES,
    allowed_extension,
    generate_secure_upload_name,
    login_required,
    safe_upload_path,
    suggest_next_demo_id,
)
from services.analysis import run_simulated_analysis
from services.audit import log_audit_event
from services.quality import evaluate_image_quality

scan_bp = Blueprint("scan", __name__)


@scan_bp.route("/scan", methods=["GET", "POST"])
@login_required
def upload_scan():
    """Handle test-kit image upload and run the real Pillow/NumPy quality check."""
    suggested_id = suggest_next_demo_id()

    if request.method == "POST":
        demo_id = request.form.get("demo_id", "").strip().upper()
        kit_type = request.form.get("kit_type", "").strip()
        uploaded_file = request.files.get("kit_image")

        # Validate required fields & formats
        if not demo_id or not DEMO_ID_PATTERN.match(demo_id):
            flash(
                "Demo Record ID must follow the format DEMO-YYYY-NNNN (e.g., DEMO-2026-0013).",
                "danger",
            )
            return render_template(
                "scan.html",
                suggested_id=demo_id or suggested_id,
                selected_kit=kit_type,
                kit_types=KIT_TYPE_CHOICES,
            )

        if Record.query.filter_by(demo_id=demo_id).first() is not None:
            flash(
                f"Demo Record ID '{demo_id}' already exists. Please use a unique ID.",
                "danger",
            )
            return render_template(
                "scan.html",
                suggested_id=suggest_next_demo_id(),
                selected_kit=kit_type,
                kit_types=KIT_TYPE_CHOICES,
            )

        if kit_type not in KIT_TYPE_CHOICES:
            flash("Please select a valid test-kit type.", "danger")
            return render_template(
                "scan.html",
                suggested_id=demo_id,
                selected_kit=kit_type,
                kit_types=KIT_TYPE_CHOICES,
            )

        if uploaded_file is None or not uploaded_file.filename:
            flash("Please choose a PNG or JPG test-kit image to upload.", "danger")
            return render_template(
                "scan.html",
                suggested_id=demo_id,
                selected_kit=kit_type,
                kit_types=KIT_TYPE_CHOICES,
            )

        if not allowed_extension(uploaded_file.filename):
            flash("Unsupported file extension. Only PNG, JPG, and JPEG images are allowed.", "danger")
            return render_template(
                "scan.html",
                suggested_id=demo_id,
                selected_kit=kit_type,
                kit_types=KIT_TYPE_CHOICES,
            )

        raw_bytes = uploaded_file.read()
        max_bytes = current_app.config["MAX_CONTENT_LENGTH"]
        if not raw_bytes or len(raw_bytes) > max_bytes:
            flash("Image file is empty or exceeds the 5 MB limit.", "danger")
            return render_template(
                "scan.html",
                suggested_id=demo_id,
                selected_kit=kit_type,
                kit_types=KIT_TYPE_CHOICES,
            )

        upload_folder = current_app.config["UPLOAD_FOLDER"]
        os.makedirs(upload_folder, exist_ok=True)
        stored_filename = generate_secure_upload_name(uploaded_file.filename, prefix="scan")
        saved_path = safe_upload_path(stored_filename)

        with open(saved_path, "wb") as out_file:
            out_file.write(raw_bytes)

        # Verify actual image integrity using Pillow (not just extension)
        try:
            with Image.open(saved_path) as probe:
                probe.verify()
            with Image.open(saved_path) as img:
                if img.format not in {"PNG", "JPEG"}:
                    raise UnidentifiedImageError("Unsupported image format")
        except Exception:
            if os.path.exists(saved_path):
                os.remove(saved_path)
            flash(
                "The uploaded file could not be verified as a valid PNG or JPEG image.",
                "danger",
            )
            return render_template(
                "scan.html",
                suggested_id=demo_id,
                selected_kit=kit_type,
                kit_types=KIT_TYPE_CHOICES,
            )

        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        quality_result = evaluate_image_quality(saved_path, current_app.config)

        needs_retake = quality_result["status"] == "Needs Retake"
        record = Record(
            demo_id=demo_id,
            kit_type=kit_type,
            image_filename=stored_filename,
            image_sha256=sha256_hex,
            created_at=utc_now(),
            created_by=g.current_user.id,
            quality_status=quality_result["status"],
            quality_json=json.dumps(quality_result),
            analysis_status="Blocked (Retake Needed)" if needs_retake else "Not Run",
            review_status="Retake Needed" if needs_retake else "Pending",
        )
        db.session.add(record)
        db.session.flush()

        log_audit_event(
            action="record_created",
            actor_username=g.current_user.username,
            actor_role=g.current_user.role,
            record_id=record.id,
            details={"demo_id": demo_id, "kit_type": kit_type},
        )
        log_audit_event(
            action="image_uploaded",
            actor_username=g.current_user.username,
            actor_role=g.current_user.role,
            record_id=record.id,
            details={"image_filename": stored_filename, "sha256": sha256_hex[:16]},
        )
        log_audit_event(
            action="quality_checked",
            actor_username=g.current_user.username,
            actor_role=g.current_user.role,
            record_id=record.id,
            details={
                "quality_status": quality_result["status"],
                "overall_score": quality_result["overall_score"],
            },
        )
        db.session.commit()

        flash(f"Quality check completed for {record.demo_id}: {record.quality_status}.", "info")
        return redirect(url_for("scan.quality_result", record_id=record.id))

    return render_template(
        "scan.html",
        suggested_id=suggested_id,
        selected_kit=KIT_TYPE_CHOICES[0],
        kit_types=KIT_TYPE_CHOICES,
    )


@scan_bp.route("/scan/<int:record_id>/quality")
@login_required
def quality_result(record_id: int):
    """Display the Smart Image Quality Checker metrics and pass/fail guidance."""
    record = db.session.get(Record, record_id)
    if record is None:
        abort(404)
    quality = json.loads(record.quality_json)
    return render_template("quality_result.html", record=record, quality=quality)


@scan_bp.route("/scan/<int:record_id>/analyze", methods=["POST"])
@login_required
def run_analysis(record_id: int):
    """Run deterministic SIMULATED AI analysis if image quality passed."""
    record = db.session.get(Record, record_id)
    if record is None:
        abort(404)

    if record.quality_status != "Good":
        flash(
            "Image quality is marked 'Needs Retake'. Please upload a clearer photo before running simulated analysis.",
            "warning",
        )
        return redirect(url_for("scan.quality_result", record_id=record.id))

    if record.analysis_status != "Complete":
        image_path = safe_upload_path(record.image_filename)
        overlay_filename = f"overlay_{uuid.uuid4().hex}.png"
        overlay_path = safe_upload_path(overlay_filename)

        analysis = run_simulated_analysis(image_path, record.image_sha256, overlay_path)
        record.analysis_status = "Complete"
        record.demo_label = analysis["demo_label"]
        record.confidence = analysis["confidence"]
        record.uncertainty = analysis["uncertainty"]
        record.explanation_json = json.dumps(analysis["explanation"])
        record.overlay_filename = overlay_filename

        if record.review_status != "Reviewed":
            record.review_status = (
                "Requires Further Review" if analysis["flagged_uncertain"] else "Pending"
            )

        log_audit_event(
            action="analysis_run",
            actor_username=g.current_user.username,
            actor_role=g.current_user.role,
            record_id=record.id,
            details={
                "simulated": True,
                "demo_label": record.demo_label,
                "confidence": record.confidence,
                "uncertainty": record.uncertainty,
            },
            commit=True,
        )

    return redirect(url_for("scan.analysis_result", record_id=record.id))


@scan_bp.route("/scan/<int:record_id>/analysis")
@login_required
def analysis_result(record_id: int):
    """Render the SIMULATED AI result and explainability view."""
    record = db.session.get(Record, record_id)
    if record is None:
        abort(404)

    if record.analysis_status != "Complete":
        flash("Simulated analysis has not been run for this record yet.", "warning")
        return redirect(url_for("scan.quality_result", record_id=record.id))

    quality = json.loads(record.quality_json)
    explanation = json.loads(record.explanation_json) if record.explanation_json else {"regions": [], "label": ""}
    return render_template(
        "analysis_result.html",
        record=record,
        quality=quality,
        explanation=explanation,
    )


@scan_bp.route("/uploads/<path:filename>")
@login_required
def serve_upload(filename: str):
    """Serve stored scan and heatmap images only to authenticated users."""
    safe_name = os.path.basename(filename)
    if safe_name != filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], safe_name)
