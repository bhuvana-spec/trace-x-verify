# TRACE-X Verify

**AI-Powered Drug Test Result Verification and Tracking System (Academic Prototype)**  
Developed as a student academic demonstration project at **Jerusalem College of Engineering**.

> **IMPORTANT DISCLAIMER:**  
> **Academic demonstration prototype. Not a certified medical diagnostic system. Do not use for real drug-use decisions.**  
> No trained or validated machine-learning diagnostic model is connected. All AI classifications, confidence scores, and explainability heatmaps are deterministic **SIMULATED** outputs generated from the uploaded image's SHA-256 hash.

---

## Key Features

- **Role-Based Authentication & CSRF Protection**: Session-based login with Werkzeug password hashing and Flask-WTF CSRF protection across all forms (`admin`, `reviewer`, `operator`).
- **Image Upload & Mobile Camera Capture (`/scan`)**: Supports PNG/JPG/JPEG up to 5 MB with client-side preview, mobile rear-camera capture (`capture="environment"`), unique `DEMO-YYYY-NNNN` ID validation, Pillow integrity checks, and randomized secure filenames.
- **Smart Image Quality Checker (`services/quality.py`)**: Real Pillow + NumPy checks for:
  - Minimum resolution (`400 × 400 px`)
  - Blur / sharpness (variance of 3×3 Laplacian convolution)
  - Brightness (mean grayscale within `[60, 200]`)
  - Contrast & edge density (grayscale standard deviation + Sobel gradient edge density)
  - Blocks simulated analysis if quality is `Needs Retake`.
- **Simulated AI Analysis & Explainability (`services/analysis.py`)**: Deterministic SHA-256-seeded demo classification (`Negative`, `Positive`, `Inconclusive`), confidence meter, uncertainty indicator, and simulated teal-to-amber Gaussian heatmap overlay with an interactive opacity slider.
- **Human Verification Workflow (`/review`)**: Filterable queue with strict guardrails—uncertain/low-confidence (`< 70%`) or `Inconclusive` cases cannot be marked `Reviewed` without a comment of at least 10 characters; read-only for operators.
- **Tamper-Evident Audit Log (`/records`, `/audit/verify`)**: Append-only SHA-256 hash-chained `audit_entries` table with SQLAlchemy ORM `before_update`/`before_delete` guards and an admin-only cryptographic verification tool.
- **Analytics Dashboard (`/analytics`)**: Chart.js charts powered by JSON endpoints (`/api/analytics/*`).
- **Future Scope (`/future`)**: Clearly labelled planned concepts (not implemented).

---

## Screenshots

*(Add screenshots of the Login, Dashboard, Quality Checker, Simulated Explainable AI, Human Review, and Audit Verification pages here after running locally.)*

---

## Demo Logins

| Role | Username | Password | Capabilities |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `Admin@123` | All features + `/audit/verify` cryptographic chain check |
| **Reviewer** | `reviewer` | `Review@123` | Scan, view records, submit human verification decisions |
| **Operator** | `operator` | `Operator@123` | Scan, view records & analytics (review & audit verify restricted) |

---

## Local Setup & Run Instructions

### Windows (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python app.py
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

Open `http://127.0.0.1:5000` in your browser. On first run, the app creates `instance/tracex.db`, seeds the 3 demo users, and generates 12 synthetic test-cassette PNG images in `uploads/`.

You can also run via Flask CLI (`flask --app app run`) or run tests with `pytest`.

---

## 5-Minute Live Demo Script

1. **Login as Operator** (`operator` / `Operator@123`) and inspect the **Dashboard** KPIs and recent activity.
2. **Scan a Good Image**: Go to **New Scan**, upload a sharp synthetic cassette PNG (e.g. any `seed_*.png` that passed or a crisp test-kit photo), enter a free `DEMO-2026-XXXX` ID, and click **Start Quality Check** -> passes (`Good`).
3. **Run Simulated Analysis**: Click **Continue to AI Demo Analysis**, observe the amber **SIMULATED DEMO RESULT** banner, confidence meter, and drag the **Overlay Opacity** slider over the placeholder heatmap.
4. **Scan a Retake Example**: Upload a blurry or very dark photo on **New Scan** -> **Needs Retake** blocks simulated analysis and prompts for a retake.
5. **Login as Reviewer** (`reviewer` / `Review@123`), open **Human Review**, select a case flagged `Requires Further Review`, and save a `Reviewed` decision with a 10+ character comment.
6. **Login as Admin** (`admin` / `Admin@123`), open **Audit Chain Verify** (`/audit/verify`), verify `"Chain intact"`, and explore **Analytics** (`/analytics`).

### How to Demonstrate Tamper Detection Manually

1. Ensure the app has been run once so `instance/tracex.db` exists.
2. Modify one field in `audit_entries` using Python + `sqlite3`:
   ```bash
   python -c "import sqlite3; c=sqlite3.connect('instance/tracex.db'); c.execute(\"UPDATE audit_entries SET action='tampered' WHERE id=3\"); c.commit()"
   ```
3. Refresh `/audit/verify` as `admin` -> the page immediately flags **TAMPERING DETECTED at Entry #3**.
4. *(To reset the demo database afterwards, delete `instance/tracex.db` and `uploads/seed_*` / `uploads/overlay_*` and restart `python app.py`.)*

---

## Tuning Image Quality Thresholds

All thresholds live in [`config.py`](config.py) (and can also be overridden via `.env`):

- `QUALITY_MIN_WIDTH` / `QUALITY_MIN_HEIGHT` (default `400`)
- `QUALITY_BLUR_MIN_VARIANCE` (default `65.0`)
- `QUALITY_BRIGHTNESS_MIN` / `QUALITY_BRIGHTNESS_MAX` (default `60.0` / `200.0`)
- `QUALITY_CONTRAST_MIN_STD` (default `20.0`)
- `QUALITY_EDGE_DENSITY_MIN` (default `0.012`)

---

## Plugging in a Real Model Later

See `real_model_predict(image_path)` in [`services/analysis.py`](services/analysis.py). Replace the call to `run_simulated_analysis` in `routes/scan.py` only after training on consented datasets, calibrating probabilities, implementing genuine Grad-CAM attributions, and completing clinical/regulatory validation.

---

## Folder Structure

```text
trace-x-verify/
  app.py                # Flask app factory, blueprint registration, startup seeding
  config.py             # Environment config and tunable quality thresholds
  models.py             # SQLAlchemy models (User, Record, AuditEntry)
  services/
    quality.py          # Pillow + NumPy image quality evaluator
    analysis.py         # Deterministic SIMULATED analysis, heatmap overlay, model stub
    audit.py            # SHA-256 hash-chained append-only audit service
    seed.py             # Demo users and 12 synthetic cassette fixtures
  routes/               # Blueprints: auth, dashboard, scan, review, records, analytics, future
  templates/            # Jinja2 templates + custom 403/404/413/500 pages
  static/               # Custom CSS, vanilla JS, SVG logo
  uploads/              # Uploaded & synthetic images (git-ignored)
  tests/                # Pytest suite (quality, audit chain, review rules)
  requirements.txt      # Pinned dependencies
  Procfile              # Gunicorn entry point
  render.yaml           # Render deployment blueprint
```

---

## Deployment on Render

1. Push the repository to GitHub/GitLab.
2. In Render, create a new **Blueprint** or **Web Service** pointing to the repo (`render.yaml` is preconfigured with `pip install -r requirements.txt` and `gunicorn app:app`).
3. Provision a Render PostgreSQL database and set `DATABASE_URL` in environment variables if you want persistent storage beyond ephemeral SQLite disk.
4. Set a strong `SECRET_KEY` (auto-generated in `render.yaml`).

---

## Known Limitations

- **Simulated AI only**: Predictions and heatmaps are deterministic hash-seeded placeholders, not real computer-vision inference.
- **Local filesystem uploads**: Stored in `uploads/`; production cloud deployments on ephemeral containers should mount persistent disk or object storage (e.g., S3).
- **SQLite concurrency**: Suitable for single-node academic demos; switch `DATABASE_URL` to PostgreSQL for multi-worker Gunicorn deployments.
