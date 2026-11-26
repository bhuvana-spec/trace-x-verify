"""SIMULATED AI analysis and explainability generator.

IMPORTANT: No trained or validated diagnostic model is connected.
All predictions, confidence values, and heatmaps are deterministic simulations
seeded from the uploaded image's SHA-256 hash for academic demonstration only.
"""

from __future__ import annotations

import random
from typing import Any
import numpy as np
from PIL import Image, ImageOps


def real_model_predict(image_path: str) -> dict[str, Any]:
    """Placeholder integration hook for a future validated ML inference model.

    Where a real model would be plugged in later:
    1. Load an approved, clinically validated computer-vision model (e.g., ONNX Runtime,
       TorchScript, or TFLite) trained on consented, calibrated test-cassette imagery.
    2. Run standardized preprocessing (perspective crop of cassette window, color
       calibration against reference fiducials, normalization).
    3. Compute calibrated probabilities and a real explainability map (e.g., Grad-CAM
       or Integrated Gradients) alongside out-of-distribution / drift checks.
    4. Pass regulatory validation before any clinical or operational deployment.
    """
    raise NotImplementedError(
        "No real diagnostic model is connected in this academic prototype."
    )


def _colorize_heatmap(heat: np.ndarray) -> np.ndarray:
    """Map normalized [0, 1] heat values to a teal -> amber -> coral RGB colormap."""
    # Stops: 0.0 -> (19, 168, 158) teal, 0.55 -> (245, 158, 11) amber, 1.0 -> (220, 38, 38) coral
    h = np.clip(heat, 0.0, 1.0)
    rgb = np.zeros((h.shape[0], h.shape[1], 3), dtype=np.float64)

    low_mask = h <= 0.55
    t_low = np.where(low_mask, h / 0.55, 0.0)
    t_high = np.where(~low_mask, (h - 0.55) / 0.45, 0.0)

    c0 = np.array([19.0, 168.0, 158.0])
    c1 = np.array([245.0, 158.0, 11.0])
    c2 = np.array([220.0, 38.0, 38.0])

    for ch in range(3):
        rgb[:, :, ch] = np.where(
            low_mask,
            c0[ch] + (c1[ch] - c0[ch]) * t_low,
            c1[ch] + (c2[ch] - c1[ch]) * t_high,
        )
    return rgb


def _generate_simulated_overlay(
    image_path: str,
    overlay_output_path: str,
    rng: random.Random,
) -> list[dict[str, Any]]:
    """Create a deterministic simulated Gaussian heatmap overlay and region weights."""
    with Image.open(image_path) as raw_img:
        img = ImageOps.exif_transpose(raw_img).convert("RGB")
        # Cap overlay rendering at 800px for crisp UI & fast disk I/O
        img.thumbnail((800, 800), Image.Resampling.BILINEAR)
        width, height = img.size
        base_arr = np.asarray(img, dtype=np.float64)

    yy, xx = np.mgrid[0:height, 0:width]

    # Define 3 deterministic cassette regions and sample weights
    regions_spec = [
        ("Region A (control line area)", rng.uniform(0.32, 0.44), rng.uniform(0.28, 0.42), rng.uniform(0.65, 0.95)),
        ("Region C (test line area)", rng.uniform(0.52, 0.66), rng.uniform(0.45, 0.62), rng.uniform(0.40, 0.88)),
        ("Region B (sample window border)", rng.uniform(0.40, 0.60), rng.uniform(0.70, 0.82), rng.uniform(0.18, 0.48)),
    ]

    heat = np.zeros((height, width), dtype=np.float64)
    explanation_items: list[dict[str, Any]] = []

    sigma_x = max(20.0, width * 0.13)
    sigma_y = max(20.0, height * 0.10)

    for label, cx_frac, cy_frac, weight in regions_spec:
        cx = cx_frac * width
        cy = cy_frac * height
        blob = np.exp(-(((xx - cx) ** 2) / (2.0 * sigma_x ** 2) + ((yy - cy) ** 2) / (2.0 * sigma_y ** 2)))
        heat += weight * blob

        pct = int(round(weight * 100))
        if pct >= 70:
            strength = "strongly"
        elif pct >= 45:
            strength = "moderately"
        else:
            strength = "lightly"

        explanation_items.append(
            {
                "region": label,
                "weight_pct": pct,
                "strength": strength,
                "description": f"{label} considered {strength}",
            }
        )

    explanation_items.sort(key=lambda item: item["weight_pct"], reverse=True)

    max_heat = float(np.max(heat))
    if max_heat > 0:
        heat = heat / max_heat

    heatmap_rgb = _colorize_heatmap(heat)
    # Blend heatmap with base image proportionally to local heat intensity
    alpha = np.clip(heat * 0.78 + 0.12, 0.12, 0.85)[:, :, None]
    blended = np.clip(base_arr * (1.0 - alpha) + heatmap_rgb * alpha, 0, 255).astype(np.uint8)
    Image.fromarray(blended, mode="RGB").save(overlay_output_path, format="PNG")

    return explanation_items


def run_simulated_analysis(
    image_path: str,
    image_sha256: str,
    overlay_output_path: str,
) -> dict[str, Any]:
    """Run deterministic SIMULATED AI analysis and generate placeholder explainability."""
    rng = random.Random(int(image_sha256, 16))

    demo_label = rng.choices(
        ["Negative", "Positive", "Inconclusive"],
        weights=[0.50, 0.30, 0.20],
        k=1,
    )[0]

    if demo_label == "Inconclusive":
        confidence = round(rng.uniform(38.0, 66.0), 1)
    else:
        confidence = round(rng.uniform(58.0, 96.5), 1)

    if demo_label == "Inconclusive" or confidence < 65.0:
        uncertainty = "High"
    elif confidence < 80.0:
        uncertainty = "Moderate"
    else:
        uncertainty = "Low"

    flagged_uncertain = demo_label == "Inconclusive" or confidence < 70.0
    explanation_items = _generate_simulated_overlay(image_path, overlay_output_path, rng)

    return {
        "simulated": True,
        "demo_label": demo_label,
        "confidence": confidence,
        "uncertainty": uncertainty,
        "flagged_uncertain": flagged_uncertain,
        "requires_human_review": True,
        "banner_text": (
            "SIMULATED DEMO RESULT. No trained or validated model is connected. "
            "This is not a real drug-test result."
        ),
        "explanation": {
            "label": (
                "SIMULATED EXPLANATION. Placeholder heatmap shown until a real "
                "explainability method (e.g. Grad-CAM) is integrated."
            ),
            "regions": explanation_items,
        },
    }
