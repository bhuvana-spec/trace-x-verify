"""Future scope roadmap view."""

from __future__ import annotations

from flask import Blueprint, render_template
from routes.helpers import login_required

future_bp = Blueprint("future", __name__)

PLANNED_FEATURES = [
    {
        "title": "AI Reliability Monitor",
        "description": (
            "Track model confidence drift, out-of-distribution image flags, and "
            "calibration shifts across different lighting and camera sensors over time."
        ),
        "category": "Model Governance",
    },
    {
        "title": "Model Disagreement Alert",
        "description": (
            "Cross-check primary predictions against an ensemble shadow model and "
            "automatically escalate conflicting outputs to senior human reviewers."
        ),
        "category": "Safety Guardrails",
    },
    {
        "title": "Explanation Stability Checker",
        "description": (
            "Verify that Grad-CAM or saliency attributions remain consistent under "
            "small image perturbations before displaying explainability overlays."
        ),
        "category": "Explainable AI",
    },
    {
        "title": "Offline Record Synchronization",
        "description": (
            "Queue encrypted scan drafts locally on mobile devices in low-connectivity "
            "field environments and reconcile hash-chained audit logs on reconnect."
        ),
        "category": "Field Operations",
    },
    {
        "title": "Advanced Analytics",
        "description": (
            "Provide cohort-level turnaround SLAs, reviewer inter-rater agreement "
            "metrics, and exportable compliance audit packages."
        ),
        "category": "Reporting",
    },
]


@future_bp.route("/future")
@login_required
def future_scope():
    """Render planned future scope items clearly labelled as not implemented."""
    return render_template("future.html", features=PLANNED_FEATURES)
