"""Smart Image Quality Checker using Pillow and NumPy.

Evaluates photo quality (resolution, blur, brightness, contrast/edge clarity)
before simulated demo analysis. It cannot validate medical test results.
"""

from __future__ import annotations

from typing import Any, Mapping
import numpy as np
from PIL import Image, ImageOps


def _resize_for_analysis(gray_img: Image.Image, max_dim: int) -> Image.Image:
    """Resize grayscale image proportionally so its largest side <= max_dim."""
    width, height = gray_img.size
    largest = max(width, height)
    if largest <= max_dim:
        return gray_img
    scale = max_dim / float(largest)
    new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    return gray_img.resize(new_size, Image.Resampling.BILINEAR)


def _laplacian_variance(arr: np.ndarray) -> float:
    """Compute variance of a 3x3 Laplacian filter using NumPy slicing."""
    if arr.shape[0] < 3 or arr.shape[1] < 3:
        return 0.0
    lap = (
        arr[:-2, 1:-1]
        + arr[2:, 1:-1]
        + arr[1:-1, :-2]
        + arr[1:-1, 2:]
        - 4.0 * arr[1:-1, 1:-1]
    )
    return float(np.var(lap))


def _edge_density(arr: np.ndarray, grad_threshold: float) -> float:
    """Compute fraction of pixels with Sobel gradient magnitude above threshold."""
    if arr.shape[0] < 3 or arr.shape[1] < 3:
        return 0.0
    gx = (
        -arr[:-2, :-2]
        + arr[:-2, 2:]
        - 2.0 * arr[1:-1, :-2]
        + 2.0 * arr[1:-1, 2:]
        - arr[2:, :-2]
        + arr[2:, 2:]
    )
    gy = (
        -arr[:-2, :-2]
        - 2.0 * arr[:-2, 1:-1]
        - arr[:-2, 2:]
        + arr[2:, :-2]
        + 2.0 * arr[2:, 1:-1]
        + arr[2:, 2:]
    )
    magnitude = np.sqrt(gx * gx + gy * gy)
    return float(np.mean(magnitude > grad_threshold))


def evaluate_image_quality(
    image_path: str, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Evaluate photo quality of an uploaded test-kit image.

    Returns a dictionary containing status ('Good' or 'Needs Retake'),
    individual metric cards, plain-language reasons, and an academic disclaimer.
    """
    min_width = int(settings.get("QUALITY_MIN_WIDTH", 400))
    min_height = int(settings.get("QUALITY_MIN_HEIGHT", 400))
    max_dim = int(settings.get("QUALITY_MAX_ANALYSIS_DIM", 800))
    blur_min = float(settings.get("QUALITY_BLUR_MIN_VARIANCE", 65.0))
    bright_min = float(settings.get("QUALITY_BRIGHTNESS_MIN", 60.0))
    bright_max = float(settings.get("QUALITY_BRIGHTNESS_MAX", 200.0))
    contrast_min = float(settings.get("QUALITY_CONTRAST_MIN_STD", 20.0))
    edge_min = float(settings.get("QUALITY_EDGE_DENSITY_MIN", 0.012))
    edge_grad_thresh = float(settings.get("QUALITY_EDGE_GRADIENT_THRESHOLD", 25.0))

    with Image.open(image_path) as raw_img:
        img = ImageOps.exif_transpose(raw_img)
        orig_width, orig_height = img.size
        gray = img.convert("L")

    resized = _resize_for_analysis(gray, max_dim)
    arr = np.asarray(resized, dtype=np.float64)

    blur_var = _laplacian_variance(arr)
    brightness = float(np.mean(arr))
    contrast_std = float(np.std(arr))
    edge_dens = _edge_density(arr, edge_grad_thresh)

    res_ok = orig_width >= min_width and orig_height >= min_height
    blur_ok = blur_var >= blur_min
    bright_ok = bright_min <= brightness <= bright_max
    clarity_ok = contrast_std >= contrast_min and edge_dens >= edge_min

    reasons: list[str] = []
    if not res_ok:
        reasons.append(
            f"Resolution is too low ({orig_width}x{orig_height}px). "
            f"Minimum required is {min_width}x{min_height}px."
        )
    if not blur_ok:
        reasons.append(
            f"Image appears blurry (sharpness score {blur_var:.1f}, minimum {blur_min:.0f}). "
            "Hold the camera steady and tap to focus before capturing."
        )
    if brightness < bright_min:
        reasons.append(
            f"Image is too dark (brightness {brightness:.0f}/255). "
            "Retake in brighter, even lighting."
        )
    elif brightness > bright_max:
        reasons.append(
            f"Image is overexposed / too bright (brightness {brightness:.0f}/255). "
            "Avoid direct glare or harsh flash."
        )
    if not clarity_ok:
        reasons.append(
            f"Low clarity or contrast (contrast {contrast_std:.1f}, edge density {edge_dens * 100:.1f}%). "
            "Place the test cassette on a plain contrasting surface."
        )

    all_passed = res_ok and blur_ok and bright_ok and clarity_ok
    status = "Good" if all_passed else "Needs Retake"
    if all_passed:
        reasons.append(
            "All photo quality checks passed. Image is suitable for simulated demo analysis."
        )

    # Normalized 0-100 gauge scores for UI display
    res_pct = min(100, int(round(min(orig_width / min_width, orig_height / min_height) * 80)))
    blur_pct = min(100, int(round((blur_var / (blur_min * 2.2)) * 100)))
    if bright_min <= brightness <= bright_max:
        center = (bright_min + bright_max) / 2.0
        half_span = (bright_max - bright_min) / 2.0
        bright_pct = max(55, int(round(100 - (abs(brightness - center) / half_span) * 35)))
    else:
        bright_pct = max(10, min(45, int(round(brightness / 255.0 * 100)) if brightness < bright_min else int(round((255 - brightness) / 55.0 * 45))))
    clarity_pct = min(
        100,
        int(
            round(
                50 * min(1.5, contrast_std / max(1.0, contrast_min)) / 1.5
                + 50 * min(1.5, edge_dens / max(0.001, edge_min)) / 1.5
            )
        ),
    )

    metrics = [
        {
            "key": "resolution",
            "label": "Resolution",
            "value_display": f"{orig_width} × {orig_height} px",
            "score_pct": res_pct,
            "passed": res_ok,
            "threshold_hint": f"Min {min_width} × {min_height} px",
            "tip": "Move closer so the cassette fills most of the frame." if not res_ok else "Clear sensor dimensions.",
        },
        {
            "key": "blur",
            "label": "Sharpness (Focus)",
            "value_display": f"{blur_var:.1f} (Laplacian var.)",
            "score_pct": blur_pct,
            "passed": blur_ok,
            "threshold_hint": f"Min {blur_min:.0f}",
            "tip": "Rest elbows on a table and avoid camera shake." if not blur_ok else "Crisp edges detected.",
        },
        {
            "key": "brightness",
            "label": "Lighting / Brightness",
            "value_display": f"{brightness:.0f} / 255",
            "score_pct": bright_pct,
            "passed": bright_ok,
            "threshold_hint": f"Target {bright_min:.0f} – {bright_max:.0f}",
            "tip": "Use soft overhead lighting without flash glare." if not bright_ok else "Balanced exposure.",
        },
        {
            "key": "clarity",
            "label": "Contrast & Clarity",
            "value_display": f"Std {contrast_std:.1f} · Edges {edge_dens * 100:.1f}%",
            "score_pct": clarity_pct,
            "passed": clarity_ok,
            "threshold_hint": f"Std ≥ {contrast_min:.0f}, Edges ≥ {edge_min * 100:.1f}%",
            "tip": "Avoid washed-out shadows or reflections over the strip." if not clarity_ok else "Good foreground separation.",
        },
    ]

    return {
        "status": status,
        "overall_score": int(round(sum(m["score_pct"] for m in metrics) / len(metrics))),
        "metrics": metrics,
        "reasons": reasons,
        "raw": {
            "width": orig_width,
            "height": orig_height,
            "blur_variance": round(blur_var, 2),
            "brightness": round(brightness, 2),
            "contrast_std": round(contrast_std, 2),
            "edge_density": round(edge_dens, 4),
        },
        "notice": "The quality checker only evaluates photo quality. It cannot validate the actual medical test result.",
    }
