import json
import math
import os
from datetime import datetime
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TELEMETRY_PATH = os.path.join(BASE_DIR, "user_telemetry_profile.json")
MAX_HISTORY = 50
ROLLING_WINDOW = 10

INCIDENTS = [
    {
        "id": "INC-101",
        "title": "Cardiac Arrest — 48M",
        "location": "214 Front St",
        "acuity": "Critical",
        "is_critical": True,
        "recommended_actions": ["Dispatch ALS"],
        "clinical_hint": "Verify ALS unit availability and pre-arrival CPR instructions immediately.",
        "notes": "Bystander CPR in progress; AED status unconfirmed; secondary apartment access note.",
    },
    {
        "id": "INC-102",
        "title": "Multi-Vehicle Crash w/ Entrapment (3+ Patients)",
        "location": "US-31 & Garfield Ave",
        "acuity": "Critical",
        "is_critical": True,
        "recommended_actions": ["Dispatch ALS", "Fire/Rescue", "MCI Protocol"],
        "clinical_hint": "Multiple trapped patients exceed single-unit transport capacity—dispatch ALS, Fire/Rescue, and MCI Protocol together.",
        "notes": "Two vehicles blocking lanes; 3+ patients trapped; minor fuel spill reported; check traffic detour notes.",
    },
    {
        "id": "INC-103",
        "title": "Minor Lift Assist — No Injury",
        "location": "809 S Garfield Ave",
        "acuity": "Low",
        "is_critical": False,
        "recommended_actions": ["Dispatch BLS"],
        "clinical_hint": "Confirm patient has no acute symptoms or fall injuries before BLS dispatch.",
        "notes": "Routine non-emergent lift assist; family present on scene.",
    },
    {
        "id": "INC-104",
        "title": "Splash Park Mass Casualty Alert",
        "location": "Rochester Hills Splash Park",
        "acuity": "MCI",
        "is_critical": True,
        "recommended_actions": ["Dispatch ALS", "Dispatch BLS", "Fire/Rescue", "MCI Protocol"],
        "clinical_hint": "Full multi-tier response required—activate ALS, BLS, Fire/Rescue, and MCI Protocol immediately.",
        "notes": "Multiple patients reported; high radio traffic expected; verify staging zone.",
    },
]

ACTIONS = ["Dispatch ALS", "Dispatch BLS", "Fire/Rescue", "MCI Protocol"]


def default_profile():
    return {
        "interactions": [],
        "action_counts": {action: 0 for action in ACTIONS},
    }


def load_profile():
    if not os.path.exists(TELEMETRY_PATH):
        profile = default_profile()
        save_profile(profile)
        return profile
    try:
        with open(TELEMETRY_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        base = default_profile()
        base["interactions"] = data.get("interactions", [])[-MAX_HISTORY:]
        for action in ACTIONS:
            base["action_counts"][action] = int(data.get("action_counts", {}).get(action, 0))
        return base
    except (json.JSONDecodeError, OSError):
        return default_profile()


def save_profile(profile):
    with open(TELEMETRY_PATH, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2)


def compute_cognitive_load_index(recent_interactions):
    if not recent_interactions:
        return 0.15

    count = len(recent_interactions)
    fast_decisions = sum(1 for item in recent_interactions if item.get("decision_seconds", 10.0) < 3.0)
    mismatches = sum(1 for item in recent_interactions if not item.get("matched_recommendation", True))
    critical_events = sum(1 for item in recent_interactions if item.get("is_critical", False))

    fast_ratio = fast_decisions / count
    mismatch_ratio = mismatches / count
    critical_ratio = critical_events / count

    raw_score = -1.6 + (2.2 * fast_ratio) + (2.0 * mismatch_ratio) + (2.4 * critical_ratio)
    cli = 1.0 / (1.0 + math.exp(-raw_score))
    return round(max(0.0, min(1.0, cli)), 3)


def resolve_theme(hour=None):
    current_hour = datetime.now().hour if hour is None else hour
    if current_hour >= 19 or current_hour < 6:
        return "tactical_dark"
    return "daylight"


def generate_ui_adaptation(profile, hour=None):
    history = profile.get("interactions", [])
    recent = history[-ROLLING_WINDOW:]
    cli = compute_cognitive_load_index(recent)
    theme = resolve_theme(hour)

    recent_count = len(recent)
    recent_mismatches = sum(1 for item in recent if not item.get("matched_recommendation", True))
    mismatch_rate = (recent_mismatches / recent_count) if recent_count else 0.0

    action_counts = profile.get("action_counts", {action: 0 for action in ACTIONS})
    ranked_actions = sorted(ACTIONS, key=lambda a: (-action_counts.get(a, 0), ACTIONS.index(a)))

    if recent_count >= 3 and mismatch_rate >= 0.30:
        mode = "guided_expanded"
        font_scale = 1.05
        hide_secondary_notes = False
        show_clinical_hints = True
        rationale = (
            f"Guided mode active: {recent_mismatches}/{recent_count} recent actions differed from "
            f"recommended protocols, so clinical decision hints are highlighted."
        )
    elif cli >= 0.65:
        mode = "high_stress_compact"
        font_scale = 1.15
        hide_secondary_notes = True
        show_clinical_hints = False
        rationale = (
            f"High-stress compact mode active (CLI {cli:.2f}): secondary notes are hidden and "
            f"controls/text are enlarged to reduce screen clutter."
        )
    else:
        mode = "standard"
        font_scale = 1.0
        hide_secondary_notes = False
        show_clinical_hints = False
        rationale = (
            f"Standard dispatch mode active (CLI {cli:.2f}): full incident details and "
            f"balanced controls are displayed."
        )

    if theme == "tactical_dark":
        rationale += " Night/low-glare theme applied."

    return {
        "mode": mode,
        "theme": theme,
        "font_scale": font_scale,
        "hide_secondary_notes": hide_secondary_notes,
        "show_clinical_hints": show_clinical_hints,
        "cognitive_load_index": cli,
        "mismatch_rate": round(mismatch_rate, 2),
        "ranked_actions": ranked_actions,
        "rationale": rationale,
        "total_interactions": len(history),
    }


@app.route("/")
def index():
    profile = load_profile()
    adaptation = generate_ui_adaptation(profile)
    return render_template(
        "index.html",
        incidents=INCIDENTS,
        actions=ACTIONS,
        adaptation=adaptation,
        recent_interactions=list(reversed(profile["interactions"][-8:])),
    )


@app.route("/api/interact", methods=["POST"])
def interact():
    payload = request.get_json(silent=True) or {}
    incident_id = payload.get("incident_id", "")
    raw_actions = payload.get("actions")
    if raw_actions is None:
        raw_actions = payload.get("action", [])
    if isinstance(raw_actions, str):
        chosen_actions = [raw_actions] if raw_actions else []
    elif isinstance(raw_actions, list):
        chosen_actions = raw_actions
    else:
        chosen_actions = []

    chosen_actions = [a for a in ACTIONS if a in chosen_actions]
    decision_seconds = float(payload.get("decision_seconds", 5.0))

    incident = next((item for item in INCIDENTS if item["id"] == incident_id), None)
    if not incident or not chosen_actions:
        return jsonify({"error": "Invalid incident or unit selection"}), 400

    profile = load_profile()
    recommended = incident.get("recommended_actions", [])
    matched = set(chosen_actions) == set(recommended)

    event = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "incident_id": incident["id"],
        "incident_title": incident["title"],
        "actions": chosen_actions,
        "recommended_actions": recommended,
        "matched_recommendation": matched,
        "is_critical": incident["is_critical"],
        "decision_seconds": round(max(0.1, decision_seconds), 2),
    }

    profile["interactions"].append(event)
    profile["interactions"] = profile["interactions"][-MAX_HISTORY:]
    for action in chosen_actions:
        profile["action_counts"][action] = profile["action_counts"].get(action, 0) + 1
    save_profile(profile)

    adaptation = generate_ui_adaptation(profile)
    return jsonify(
        {
            "event": event,
            "adaptation": adaptation,
            "recent_interactions": list(reversed(profile["interactions"][-8:])),
        }
    )


@app.route("/api/reset", methods=["POST"])
def reset():
    profile = default_profile()
    save_profile(profile)
    adaptation = generate_ui_adaptation(profile)
    return jsonify({"adaptation": adaptation, "recent_interactions": []})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)