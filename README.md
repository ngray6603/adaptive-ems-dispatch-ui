# AI-Adaptive Emergency Dispatch Console (`adaptive-ems-dispatch-ui`)

Local Flask prototype demonstrating runtime adaptive human-computer interaction (HCI) for emergency medical services (EMS) dispatch and incident triage.

## Features
- **Local Telemetry & Cognitive Load Index (`app.py`):** Tracks recent decision speed, protocol match/mismatch rate, and critical/MCI call frequency across a rolling window to compute a Cognitive Load Index (CLI) between `0.0` and `1.0`.
- **Runtime UI Adaptation (`generate_ui_adaptation`):** Switches between `standard`, `high_stress_compact`, and `guided_expanded` modes, ranks frequently used dispatch actions, and applies `daylight` or `tactical_dark` themes based on time of day.
- **Transparency & Reset (`templates/index.html`, `static/style.css`):** Displays a live adaptation rationale banner, recent telemetry log, and a reset endpoint (`/api/reset`) for testing scenarios.

## Setup & Run
```bash
pip install flask
python app.py