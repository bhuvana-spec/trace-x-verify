"""Tests for the Pillow + NumPy Smart Image Quality Checker."""

from __future__ import annotations

from config import Config
from services.quality import evaluate_image_quality
from services.seed import _draw_synthetic_cassette


def _cfg_dict() -> dict:
    return {
        "QUALITY_MIN_WIDTH": Config.QUALITY_MIN_WIDTH,
        "QUALITY_MIN_HEIGHT": Config.QUALITY_MIN_HEIGHT,
        "QUALITY_MAX_ANALYSIS_DIM": Config.QUALITY_MAX_ANALYSIS_DIM,
        "QUALITY_BLUR_MIN_VARIANCE": Config.QUALITY_BLUR_MIN_VARIANCE,
        "QUALITY_BRIGHTNESS_MIN": Config.QUALITY_BRIGHTNESS_MIN,
        "QUALITY_BRIGHTNESS_MAX": Config.QUALITY_BRIGHTNESS_MAX,
        "QUALITY_CONTRAST_MIN_STD": Config.QUALITY_CONTRAST_MIN_STD,
        "QUALITY_EDGE_DENSITY_MIN": Config.QUALITY_EDGE_DENSITY_MIN,
        "QUALITY_EDGE_GRADIENT_THRESHOLD": Config.QUALITY_EDGE_GRADIENT_THRESHOLD,
    }


def test_sharp_synthetic_image_passes(tmp_path):
    path = tmp_path / "sharp.png"
    _draw_synthetic_cassette(str(path), "Cassette 5-panel", "DEMO-2026-9001", variant="good", show_test_line=True)
    result = evaluate_image_quality(str(path), _cfg_dict())
    assert result["status"] == "Good"
    assert all(m["passed"] for m in result["metrics"])


def test_blurry_synthetic_image_fails_blur_check(tmp_path):
    path = tmp_path / "blurry.png"
    _draw_synthetic_cassette(str(path), "Cassette 5-panel", "DEMO-2026-9002", variant="blurry", show_test_line=True)
    result = evaluate_image_quality(str(path), _cfg_dict())
    assert result["status"] == "Needs Retake"
    blur_metric = next(m for m in result["metrics"] if m["key"] == "blur")
    assert blur_metric["passed"] is False


def test_dark_and_bright_images_fail_brightness(tmp_path):
    dark_path = tmp_path / "dark.png"
    _draw_synthetic_cassette(str(dark_path), "Urine cup panel", "DEMO-2026-9003", variant="dark")
    dark_res = evaluate_image_quality(str(dark_path), _cfg_dict())
    assert dark_res["status"] == "Needs Retake"
    assert any("too dark" in r.lower() for r in dark_res["reasons"])

    bright_path = tmp_path / "bright.png"
    _draw_synthetic_cassette(str(bright_path), "Urine cup panel", "DEMO-2026-9004", variant="bright")
    bright_res = evaluate_image_quality(str(bright_path), _cfg_dict())
    assert bright_res["status"] == "Needs Retake"
    assert any("too bright" in r.lower() for r in bright_res["reasons"])


def test_low_resolution_image_fails_resolution_check(tmp_path):
    from PIL import Image

    small_path = tmp_path / "small.png"
    Image.new("RGB", (240, 240), (140, 140, 140)).save(small_path)
    result = evaluate_image_quality(str(small_path), _cfg_dict())
    assert result["status"] == "Needs Retake"
    res_metric = next(m for m in result["metrics"] if m["key"] == "resolution")
    assert res_metric["passed"] is False
