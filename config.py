"""Application configuration for TRACE-X Verify."""

import os
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _default_database_url() -> str:
    """Build the default SQLite URI inside the instance directory."""
    db_path = os.path.join(BASE_DIR, "instance", "tracex.db")
    return f"sqlite:///{db_path}"


def _normalize_database_url(url: str) -> str:
    """Normalize legacy postgres:// URLs for SQLAlchemy 2.x compatibility."""
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


class Config:
    """Default configuration with tunable image quality thresholds."""

    SECRET_KEY = os.environ.get(
        "SECRET_KEY", "dev-tracex-verify-secret-change-in-prod"
    )

    raw_db_url = os.environ.get("DATABASE_URL") or _default_database_url()
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(raw_db_url)
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.environ.get(
        "UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads")
    )
    MAX_CONTENT_LENGTH = int(
        os.environ.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024)
    )
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg"}

    # --- Smart Image Quality Checker Thresholds (tunable by students) ---
    QUALITY_MIN_WIDTH = int(os.environ.get("QUALITY_MIN_WIDTH", 400))
    QUALITY_MIN_HEIGHT = int(os.environ.get("QUALITY_MIN_HEIGHT", 400))
    QUALITY_MAX_ANALYSIS_DIM = int(
        os.environ.get("QUALITY_MAX_ANALYSIS_DIM", 800)
    )
    # Laplacian variance below this value indicates a blurry photo
    QUALITY_BLUR_MIN_VARIANCE = float(
        os.environ.get("QUALITY_BLUR_MIN_VARIANCE", 65.0)
    )
    # Mean grayscale brightness (0..255): outside [min, max] fails
    QUALITY_BRIGHTNESS_MIN = float(
        os.environ.get("QUALITY_BRIGHTNESS_MIN", 60.0)
    )
    QUALITY_BRIGHTNESS_MAX = float(
        os.environ.get("QUALITY_BRIGHTNESS_MAX", 200.0)
    )
    # Contrast (grayscale standard deviation) and edge density minimums
    QUALITY_CONTRAST_MIN_STD = float(
        os.environ.get("QUALITY_CONTRAST_MIN_STD", 20.0)
    )
    QUALITY_EDGE_DENSITY_MIN = float(
        os.environ.get("QUALITY_EDGE_DENSITY_MIN", 0.012)
    )
    QUALITY_EDGE_GRADIENT_THRESHOLD = float(
        os.environ.get("QUALITY_EDGE_GRADIENT_THRESHOLD", 25.0)
    )

    # Simulated AI confidence threshold below which human review is emphasized
    CONFIDENCE_REVIEW_THRESHOLD = 70.0

    WTF_CSRF_TIME_LIMIT = 3600
