from __future__ import annotations

import json
import math
import os
import shutil
import sqlite3
import re
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
from flask import Flask, jsonify, request, session, send_from_directory
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / "dataset"
STATIC_DIR = BASE_DIR / "static"
MUDRA_IMAGE_DIR = STATIC_DIR / "mudras"
DB_PATH = BASE_DIR / "kalamudra.db"

app = Flask(__name__)
app.secret_key = os.environ.get("KALAMUDRA_SECRET_KEY", "kalamudra-dev-secret")
app.config["JSON_SORT_KEYS"] = False


@dataclass(frozen=True)
class MudraDefinition:
    class_id: int
    name: str
    meaning: str
    usage: str
    history: str
    idealAngles: dict[str, int]


MUDRA_DEFINITIONS: list[MudraDefinition] = [
    MudraDefinition(0, "Hamsapaksha", "Swan feather", "Graceful movement, flowing action", "Used for gentle motion and decorative gesture phrases.", {"thumb": 30, "index": 160, "middle": 160, "ring": 160, "pinky": 160}),
    MudraDefinition(1, "Aral", "Curved", "Something bent or curved", "A softer finger line used to suggest curved forms.", {"thumb": 45, "index": 150, "middle": 150, "ring": 110, "pinky": 150}),
    MudraDefinition(2, "Ardhachandra", "Half moon", "Moon, crescent, grace", "Represents a crescent form with lifted, elegant lines.", {"thumb": 30, "index": 180, "middle": 180, "ring": 180, "pinky": 80}),
    MudraDefinition(3, "Ardhpataka", "Half flag", "Leaves, blade, half-finished flag", "A partial flag gesture often used for descriptive storytelling.", {"thumb": 35, "index": 180, "middle": 180, "ring": 110, "pinky": 180}),
    MudraDefinition(4, "Bhramara", "Bee", "Bee, humming, spinning", "Conveys a bee or buzzing movement with a compact hand shape.", {"thumb": 60, "index": 90, "middle": 180, "ring": 180, "pinky": 180}),
    MudraDefinition(5, "Chandrakala", "Moon crescent", "Crescent moon, ornament, light", "A refined crescent shape used for delicate visual accents.", {"thumb": 30, "index": 170, "middle": 170, "ring": 170, "pinky": 70}),
    MudraDefinition(6, "Chatur", "Wise / clever", "Thinking, counsel, intelligence", "A compact gesture suggesting focus and deliberation.", {"thumb": 40, "index": 110, "middle": 110, "ring": 110, "pinky": 110}),
    MudraDefinition(7, "Hansaasya", "Swan face", "Nectar, fine detail, elegance", "A precise pinch-like shape often associated with subtle detail.", {"thumb": 75, "index": 75, "middle": 180, "ring": 180, "pinky": 180}),
    MudraDefinition(8, "Kangul", "Bud / sprout", "Smallness, seed, fine object", "A delicate gesture used for small or fine references.", {"thumb": 50, "index": 170, "middle": 170, "ring": 170, "pinky": 170}),
    MudraDefinition(9, "Kapitth", "Elephant apple", "Holding, grasping, stylized grip", "A strong but elegant grip-like hand form.", {"thumb": 70, "index": 95, "middle": 180, "ring": 180, "pinky": 180}),
    MudraDefinition(10, "Kartarimukh", "Scissors face", "Separation, contrast, lightning", "An expressive crossed-finger gesture used to show division.", {"thumb": 40, "index": 80, "middle": 260, "ring": 180, "pinky": 180}),
    MudraDefinition(11, "Katak", "Bracelet / clasp", "Decorative hold, garland, holding flowers", "A neat, balanced hold often used in ornamental phrases.", {"thumb": 60, "index": 120, "middle": 120, "ring": 120, "pinky": 120}),
    MudraDefinition(12, "Mayur", "Peacock", "Peacock, beauty, bird", "A two-finger pinch associated with peacock imagery.", {"thumb": 85, "index": 85, "middle": 180, "ring": 180, "pinky": 180}),
    MudraDefinition(13, "Mrighasheesh", "Deer head", "Deer, softness, alertness", "A graceful gesture suggesting a deer-like outline.", {"thumb": 45, "index": 150, "middle": 90, "ring": 150, "pinky": 150}),
    MudraDefinition(14, "Mukul", "Bud", "Flower bud, opening, tenderness", "A bud-like hand shape used for opening imagery.", {"thumb": 70, "index": 90, "middle": 90, "ring": 90, "pinky": 90}),
    MudraDefinition(15, "Mushti", "Fist", "Strength, holding, firmness", "A closed fist used for force or resolved action.", {"thumb": 110, "index": 110, "middle": 110, "ring": 110, "pinky": 110}),
    MudraDefinition(16, "Padamkosh", "Lotus bud", "Flower bud, rounded form", "A rounded hand shape suggesting a flower bud or pod.", {"thumb": 60, "index": 115, "middle": 115, "ring": 115, "pinky": 115}),
    MudraDefinition(17, "Pataka", "Flag", "Sky, mountain, river, forest", "Basic gesture representing vastness and direction.", {"thumb": 20, "index": 180, "middle": 180, "ring": 180, "pinky": 180}),
    MudraDefinition(18, "Sarpsheesh", "Snake hood", "Snake, protection, alertness", "A lifted, alert gesture evoking a snake hood.", {"thumb": 50, "index": 160, "middle": 160, "ring": 90, "pinky": 160}),
    MudraDefinition(19, "Shikhar", "Peak / summit", "Mountain top, arrow, holding", "A strong upward shape used for peaks or emphasis.", {"thumb": 60, "index": 110, "middle": 180, "ring": 180, "pinky": 180}),
    MudraDefinition(20, "Shuktund", "Parrot beak", "Bird beak, pointed object", "A pointed gesture often used to suggest a beak or sharp tip.", {"thumb": 75, "index": 75, "middle": 180, "ring": 180, "pinky": 180}),
    MudraDefinition(21, "Sinhamukh", "Lion face", "Boldness, lion, courage", "A sharper gesture with a strong central line.", {"thumb": 55, "index": 90, "middle": 260, "ring": 180, "pinky": 180}),
    MudraDefinition(22, "Soochi", "Needle", "Pointing, needle, precision", "A clear pointing shape used to direct attention.", {"thumb": 70, "index": 180, "middle": 120, "ring": 120, "pinky": 120}),
    MudraDefinition(23, "Tamrachud", "Copper crested cock", "Bird, sunrise, alertness", "A crest-like shape with a lifted, animated hand line.", {"thumb": 50, "index": 160, "middle": 160, "ring": 160, "pinky": 80}),
    MudraDefinition(24, "Tripataka", "Three flags", "Crown, tree, flame, ornament", "A classic gesture with one finger folded for a tri-pronged look.", {"thumb": 35, "index": 180, "middle": 180, "ring": 110, "pinky": 180}),
    MudraDefinition(25, "Trishool", "Trident", "Trident, power, divine symbol", "A pointed, powerful gesture used to symbolize a trident.", {"thumb": 60, "index": 85, "middle": 85, "ring": 85, "pinky": 85}),
]

MUDRA_BY_ID = {mudra.class_id: mudra for mudra in MUDRA_DEFINITIONS}
MUDRA_BY_NAME = {mudra.name.lower(): mudra for mudra in MUDRA_DEFINITIONS}


def slugify(text: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in text)
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-")


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(value: str) -> bool:
    return bool(EMAIL_RE.match(value))


def is_valid_password(value: str) -> bool:
    return len(value) == 6 and value.isdigit()


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            display_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            mudra_id INTEGER NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            successes INTEGER NOT NULL DEFAULT 0,
            last_score REAL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, mudra_id),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS practice_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            mudra_id INTEGER NOT NULL,
            score REAL NOT NULL,
            status TEXT NOT NULL,
            feedback TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """
    )
    conn.commit()
    conn.close()


def normalize_diff(a: float, b: float) -> float:
    diff = abs(a - b) % 360
    return min(diff, 360 - diff)


def calculate_angles(landmarks: list[dict[str, float]]) -> dict[str, float]:
    def pt(index: int) -> tuple[float, float]:
        item = landmarks[index]
        return float(item["x"]), float(item["y"])

    def angle_at(i1: int, i2: int, i3: int) -> float:
        x1, y1 = pt(i1)
        x2, y2 = pt(i2)
        x3, y3 = pt(i3)
        v1x, v1y = x1 - x2, y1 - y2
        v2x, v2y = x3 - x2, y3 - y2
        dot = v1x * v2x + v1y * v2y
        det = v1x * v2y - v1y * v2x
        return (math.degrees(math.atan2(det, dot)) + 360) % 360

    return {
        "thumb": angle_at(4, 3, 2),
        "index": angle_at(8, 6, 5),
        "middle": angle_at(12, 10, 9),
        "ring": angle_at(16, 14, 13),
        "pinky": angle_at(20, 18, 17),
    }


def compare_angles(actual: dict[str, float], ideal: dict[str, int]) -> tuple[float, list[str]]:
    errors: list[str] = []
    total = 0.0
    for finger, target in ideal.items():
        diff = normalize_diff(actual[finger], float(target))
        total += diff
        if diff > 15:
            errors.append(f"{finger}: {round(diff)} deg off")
    return total / len(ideal), errors


def ensure_curated_images() -> list[dict[str, Any]]:
    MUDRA_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    curated: list[dict[str, Any]] = []
    split_priority = {"valid": 0, "test": 1, "train": 2}
    candidates: dict[int, list[tuple[int, float, float, Path, Path]]] = {mudra.class_id: [] for mudra in MUDRA_DEFINITIONS}

    def sharpness_score(image_path: Path) -> float:
        img = cv2.imread(str(image_path))
        if img is None:
            return 0.0
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        return float(cv2.Laplacian(gray, cv2.CV_64F).var())

    for split in ("valid", "test", "train"):
        label_dir = DATASET_DIR / split / "labels"
        image_dir = DATASET_DIR / split / "images"
        if not label_dir.exists():
            continue

        for label_file in label_dir.glob("*.txt"):
            lines = [line.strip() for line in label_file.read_text(encoding="utf-8").splitlines() if line.strip()]
            if not lines:
                continue
            for line in lines:
                parts = line.split()
                if len(parts) < 5:
                    continue
                class_id = int(parts[0])
                if class_id not in candidates:
                    continue
                width = float(parts[3])
                height = float(parts[4])
                area = width * height
                image_file = image_dir / f"{label_file.stem}.jpg"
                if image_file.exists():
                    candidates[class_id].append((split_priority[split], sharpness_score(image_file), area, image_file, label_file))

    for mudra in MUDRA_DEFINITIONS:
        options = sorted(candidates[mudra.class_id], key=lambda item: (item[0], -item[1], -item[2]))
        if not options:
            raise RuntimeError(f"No dataset image found for class {mudra.class_id} ({mudra.name})")

        _, _, _, source_image, source_label = options[0]
        target_name = f"{mudra.class_id:02d}-{slugify(mudra.name)}.jpg"
        target_path = MUDRA_IMAGE_DIR / target_name
        shutil.copy2(source_image, target_path)
        curated.append(
            {
                "id": mudra.class_id,
                "name": mudra.name,
                "meaning": mudra.meaning,
                "usage": mudra.usage,
                "history": mudra.history,
                "image": f"/static/mudras/{target_name}",
                "source_image": str(source_image.relative_to(BASE_DIR)).replace("\\", "/"),
                "source_label": str(source_label.relative_to(BASE_DIR)).replace("\\", "/"),
                "idealAngles": mudra.idealAngles,
            }
        )

    (BASE_DIR / "mudras.catalog.json").write_text(json.dumps(curated, indent=2), encoding="utf-8")
    return curated


CURATED_MUDRAS = ensure_curated_images()
init_db()


def current_user_row() -> sqlite3.Row | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    conn = get_db()
    row = conn.execute("SELECT id, username, display_name FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return row


def get_progress_rows(user_id: int) -> list[dict[str, Any]]:
    conn = get_db()
    rows = conn.execute(
        "SELECT mudra_id, attempts, successes, last_score, updated_at FROM progress WHERE user_id = ? ORDER BY mudra_id",
        (user_id,),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_feedback_rows(user_id: int, limit: int = 10) -> list[dict[str, Any]]:
    conn = get_db()
    rows = conn.execute(
        "SELECT mudra_id, score, status, feedback, created_at FROM practice_logs WHERE user_id = ? ORDER BY id DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def progress_summary(user_id: int) -> dict[str, Any]:
    rows = get_progress_rows(user_id)
    attempts = sum(int(row["attempts"]) for row in rows)
    successes = sum(int(row["successes"]) for row in rows)
    return {
        "attempts": attempts,
        "successes": successes,
        "success_rate": round((successes / attempts) * 100, 1) if attempts else 0.0,
    }


@app.route("/")
def index() -> Any:
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/style.css")
def style_css() -> Any:
    return send_from_directory(BASE_DIR, "style.css")


@app.route("/script.js")
def script_js() -> Any:
    return send_from_directory(BASE_DIR, "script.js")


@app.route("/api/mudras")
def api_mudras() -> Any:
    return jsonify(CURATED_MUDRAS)


@app.route("/api/me")
def api_me() -> Any:
    row = current_user_row()
    if not row:
        return jsonify({"authenticated": False}), 401

    user_id = int(row["id"])
    summary = progress_summary(user_id)
    return jsonify(
        {
            "authenticated": True,
            "username": row["username"],
            "displayName": row["display_name"],
            "summary": summary,
            "progress": get_progress_rows(user_id),
            "feedback": get_feedback_rows(user_id),
        }
    )


@app.route("/api/login", methods=["POST"])
def api_login() -> Any:
    payload = request.get_json(force=True, silent=True) or {}
    email = str(payload.get("email", payload.get("username", ""))).strip()
    password = str(payload.get("password", ""))

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400
    if not is_valid_email(email):
        return jsonify({"error": "Enter a valid email address."}), 400
    if not is_valid_password(password):
        return jsonify({"error": "Password must be exactly 6 digits."}), 400

    username_key = email.lower()
    conn = get_db()
    row = conn.execute("SELECT id, username, display_name, password_hash FROM users WHERE username = ?", (username_key,)).fetchone()

    if row:
        if not check_password_hash(row["password_hash"], password):
            conn.close()
            return jsonify({"error": "Incorrect password."}), 401
        user_id = int(row["id"])
        display_name = row["display_name"]
    else:
        display_name = email
        password_hash = generate_password_hash(password)
        cur = conn.execute(
            "INSERT INTO users (username, display_name, password_hash) VALUES (?, ?, ?)",
            (username_key, display_name, password_hash),
        )
        conn.commit()
        user_id = int(cur.lastrowid)

    conn.close()
    session["user_id"] = user_id
    summary = progress_summary(user_id)
    return jsonify(
        {
            "authenticated": True,
            "username": username_key,
            "displayName": display_name,
            "summary": summary,
        }
    )


@app.route("/api/logout", methods=["POST"])
def api_logout() -> Any:
    session.pop("user_id", None)
    return jsonify({"ok": True})


@app.route("/api/progress")
def api_progress() -> Any:
    row = current_user_row()
    if not row:
        return jsonify({"error": "Not signed in."}), 401

    user_id = int(row["id"])
    return jsonify(
        {
            "summary": progress_summary(user_id),
            "progress": get_progress_rows(user_id),
            "feedback": get_feedback_rows(user_id),
        }
    )


@app.route("/api/evaluate", methods=["POST"])
def api_evaluate() -> Any:
    row = current_user_row()
    if not row:
        return jsonify({"error": "Not signed in."}), 401

    payload = request.get_json(force=True, silent=True) or {}
    mudra_id = payload.get("mudra_id")
    landmarks = payload.get("landmarks")

    if mudra_id is None or landmarks is None:
        return jsonify({"error": "mudra_id and landmarks are required."}), 400

    mudra = MUDRA_BY_ID.get(int(mudra_id))
    if not mudra:
        return jsonify({"error": "Unknown mudra."}), 404

    if len(landmarks) < 21:
        return jsonify({"error": "Expected 21 hand landmarks."}), 400

    actual_angles = calculate_angles(landmarks)
    avg_error, errors = compare_angles(actual_angles, mudra.idealAngles)
    error_percentage = round((avg_error / 180.0) * 100.0, 1)
    status = "success" if avg_error < 15 else "warning" if avg_error < 30 else "error"
    if status == "success":
        feedback = f"Perfect! {mudra.name} is correct."
    elif status == "warning":
        feedback = f"Close on {mudra.name}. {', '.join(errors) if errors else 'Try refining the finger positions.'}"
    else:
        feedback = f"Incorrect. {mudra.name} needs more adjustment."

    user_id = int(row["id"])
    conn = get_db()
    progress_row = conn.execute(
        "SELECT id, attempts, successes FROM progress WHERE user_id = ? AND mudra_id = ?",
        (user_id, mudra.class_id),
    ).fetchone()

    if progress_row:
        attempts = int(progress_row["attempts"]) + 1
        successes = int(progress_row["successes"]) + (1 if status == "success" else 0)
        conn.execute(
            """
            UPDATE progress
            SET attempts = ?, successes = ?, last_score = ?, updated_at = ?
            WHERE id = ?
            """,
            (attempts, successes, avg_error, datetime.now(timezone.utc).isoformat(), int(progress_row["id"])),
        )
    else:
        conn.execute(
            """
            INSERT INTO progress (user_id, mudra_id, attempts, successes, last_score, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, mudra.class_id, 1, 1 if status == "success" else 0, avg_error, datetime.now(timezone.utc).isoformat()),
        )

    conn.execute(
        """
        INSERT INTO practice_logs (user_id, mudra_id, score, status, feedback, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, mudra.class_id, avg_error, status, feedback, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()

    return jsonify(
        {
            "mudra": asdict(mudra),
            "status": status,
            "score": round(avg_error, 1),
            "error_percentage": error_percentage,
            "errors": errors,
            "feedback": feedback,
            "summary": progress_summary(user_id),
            "progress": get_progress_rows(user_id),
            "feedbackItems": get_feedback_rows(user_id),
        }
    )


@app.route("/static/mudras/<path:filename>")
def static_mudra_image(filename: str) -> Any:
    return send_from_directory(MUDRA_IMAGE_DIR, filename)


if __name__ == "__main__":
    app.run(debug=True)
