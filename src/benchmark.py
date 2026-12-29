"""Reproduce every number in the README on synthetic hand poses (no camera needed).

python -m src.benchmark          save CSV files to results/ and charts to docs/
python -m src.benchmark --print  only print the tables
"""
import argparse
import csv
import os
import sys
from pathlib import Path

# Uruchomienie pliku bezpośrednio (np. przyciskiem Run w VS Code): dodaj katalog repozytorium do ścieżki
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import synthetic as syn
from src.dynamic_gestures import MouseMode
from src.gesture_recognizer import GestureRecognizer
from src.tryb_prezentacji import TrybPrezentacji

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
DOCS_DIR = ROOT / "docs"

FPS = 30
ROTATIONS = (-20, -10, 0, 10, 20)   # degrees
SCALES = {"near": 150, "far": 45}   # hand scale in pixels
TRACKING = (0.03, 0.06, 0.09, 0.12, 0.16, 0.20, 0.30, 0.50)


# ---------------------------------------------------------------- thumb and gestures

def old_thumb_rule(landmarks, hand_type, hand_scale):
    """Thumb rule before the fix: compares x-coordinates and trusts the hand label."""
    tip, base = landmarks[4], landmarks[1]
    if hand_type == "Right":
        return tip["x"] > base["x"] + 0.4 * hand_scale
    return tip["x"] < base["x"] - 0.4 * hand_scale


class OldThumbRecognizer(GestureRecognizer):
    """The current classifier with the old thumb rule put back."""

    def _get_fingers_status(self, landmarks, hand_type="Right", hand_scale=100.0):
        status = super()._get_fingers_status(landmarks, hand_type, hand_scale)
        status[0] = old_thumb_rule(landmarks, hand_type, hand_scale)
        return status

    def _count_fingers_up(self, landmarks, hand_type="Right", hand_scale=100.0):
        return sum(self._get_fingers_status(landmarks, hand_type, hand_scale))


def poses():
    """Every gesture x hand label and side x rotation x distance."""
    for name in syn.GESTURES:
        for (label, side), mirror in syn.VIEWS.items():
            for rotation in ROTATIONS:
                for distance, scale in SCALES.items():
                    landmarks = syn.gesture(name, scale=scale, rotation=rotation, mirror=mirror)
                    yield name, label, side, rotation, distance, landmarks


def recognize(recognizer_class, landmarks, label):
    recognizer = recognizer_class()
    for _ in range(recognizer.buffer_size):     # fill the stabilisation buffer
        gesture = recognizer.recognize_gesture(landmarks, label)
    return gesture


def gesture_results():
    rows = []
    for name, label, side, rotation, distance, landmarks in poses():
        scale = GestureRecognizer()._calculate_hand_scale(landmarks)
        thumb_out = syn.GESTURES[name][0] == "extended"
        for rule, recognizer_class in (("old", OldThumbRecognizer), ("new", GestureRecognizer)):
            thumb = recognizer_class()._get_fingers_status(landmarks, label, scale)[0]
            rows.append({
                "gesture": name, "hand": label, "side": side, "rotation": rotation,
                "distance": distance, "thumb_rule": rule,
                "thumb_correct": int(thumb == thumb_out),
                "predicted": recognize(recognizer_class, landmarks, label),
                "gesture_correct": None,
            })
            rows[-1]["gesture_correct"] = int(rows[-1]["predicted"] == name)
    return rows


def summarise(rows, key):
    """Correct / total per value of `key` and thumb rule."""
    table = {}
    for row in rows:
        cell = table.setdefault((row[key], row["thumb_rule"]), [0, 0, 0])
        cell[0] += row["thumb_correct"]
        cell[1] += row["gesture_correct"]
        cell[2] += 1
    return [{key: k, "thumb_rule": rule, "thumb_correct": t, "gesture_correct": g, "poses": n}
            for (k, rule), (t, g, n) in table.items()]


# ---------------------------------------------------------------- cursor during a pinch

PINCH_THUMB = [(0.25, -0.15), (0.42, -0.38), (0.50, -0.60), (0.46, -0.80)]
PINCH_INDEX = [(0.40, -1.30), (0.50, -1.15), (0.47, -0.90)]
BENT_INDEX = [(0.36, -1.30), (0.40, -1.50), (0.42, -1.55)]   # finger bent, thumb far away

POINTING = syn.gesture_shape("Jeden palec")
PINCHED = syn.shape("curled", (), index=PINCH_INDEX)
PINCHED[1:5] = PINCH_THUMB
BENT = syn.shape("curled", (), index=BENT_INDEX)

CURSOR_PLACE = {"center": (640, 560), "scale": 150}


def _mouse_step(mouse, recognizer, points, t):
    landmarks = syn.place(points, **CURSOR_PLACE)
    scale = recognizer._calculate_hand_scale(landmarks)
    gesture = recognizer.recognize_gesture(landmarks, "Right")
    fingers = recognizer._get_fingers_status(landmarks, "Right", scale)
    event = mouse.update(landmarks, gesture, fingers, scale, t)
    return landmarks, event


def _tip_y(points):
    """Fingertip height in screen units (after the active-zone mapping)."""
    y0, y1 = MouseMode.STREFA[1], MouseMode.STREFA[3]
    norm_y = syn.place(points, **CURSOR_PLACE)[8]["norm_y"]
    return (norm_y - y0) / (y1 - y0)


def pinch_shift(tracking, anchor=True, pinch_frames=5, hold_frames=10):
    """Largest vertical cursor shift (share of screen height) during a fast pinch."""
    mouse, recognizer = MouseMode(), GestureRecognizer()
    mouse.SLEDZENIE_PALCA = tracking
    if not anchor:
        mouse.PROG_KOTWICY = -1.0          # the offset is never frozen
    frame = 0
    for _ in range(30):                                  # aim at the target
        _mouse_step(mouse, recognizer, POINTING, frame / FPS)
        frame += 1
    before = mouse.kursor[1]
    clicked, shift = False, 0.0
    for i in range(1, pinch_frames + hold_frames + 1):
        points = syn.blend(POINTING, PINCHED, min(i / pinch_frames, 1.0))
        _, event = _mouse_step(mouse, recognizer, points, frame / FPS)
        frame += 1
        clicked = clicked or event == "Klikniecie"
        shift = max(shift, abs(mouse.kursor[1] - before))
    return shift, clicked


def tracking_lag(tracking, tolerance=0.1):
    """Seconds until the cursor covers 90% of a fingertip move made without a pinch."""
    mouse, recognizer = MouseMode(), GestureRecognizer()
    mouse.SLEDZENIE_PALCA = tracking
    for frame in range(30):
        _mouse_step(mouse, recognizer, POINTING, frame / FPS)
    start = mouse.kursor[1]
    target = start + (_tip_y(BENT) - _tip_y(POINTING))
    for frame in range(1, 10 * FPS):
        _mouse_step(mouse, recognizer, BENT, (30 + frame) / FPS)
        if abs(mouse.kursor[1] - target) <= tolerance * abs(target - start):
            return frame / FPS
    return float("nan")


def cursor_results():
    tip = abs(_tip_y(PINCHED) - _tip_y(POINTING))
    rows = []
    for anchor in (True, False):
        for tracking in (TRACKING if anchor else (MouseMode.SLEDZENIE_PALCA,)):
            shift, clicked = pinch_shift(tracking, anchor)
            rows.append({"anchor": int(anchor), "finger_tracking": tracking,
                         "fingertip_shift": round(tip, 3), "cursor_shift": round(shift, 3),
                         "click_detected": int(clicked), "lag_s": round(tracking_lag(tracking), 2)})
    return rows


# ---------------------------------------------------------------- presentation mode

def _run_presentation(segments, scale=120, start_x=500):
    """segments: (seconds, hand-widths to move, pose) -> list of slide actions."""
    mode, recognizer = TrybPrezentacji(), GestureRecognizer()
    open_hand = syn.gesture_shape("Otwarta dlon")
    poses = {"open": (open_hand, 0),
             "point right": (POINTING, 90), "point left": (POINTING, -90)}
    x, t, actions = start_x, 0.0, []
    for seconds, move, pose in segments:
        points, rotation = poses[pose]
        frames = max(1, round(seconds * FPS))
        step = move * scale / frames
        for _ in range(frames):
            x += step
            t += 1 / FPS
            landmarks = syn.place(points, center=(x, 450), scale=scale, rotation=rotation)
            hand_scale = recognizer._calculate_hand_scale(landmarks)
            fingers = recognizer._get_fingers_status(landmarks, "Right", hand_scale)
            actions += mode.update(landmarks, hand_scale, fingers, t)
    return actions


REST = (1.0, 0, "open")
SCENARIOS = [
    ("swipe right", [REST, (0.3, 3, "open"), REST], 120, ["next_slide"]),
    ("swipe right, far from the camera", [REST, (0.3, 3, "open"), REST], 40, ["next_slide"]),
    ("swipe left", [REST, (0.3, -3, "open"), REST], 120, ["previous_slide"]),
    ("swipe right, then hand returns", [REST, (0.3, 3, "open"), (0.4, -3, "open"), REST], 120, ["next_slide"]),
    ("two swipes right with returns", [REST, (0.3, 3, "open"), (0.5, -3, "open"), REST,
                                       (0.3, 3, "open"), REST], 120, ["next_slide", "next_slide"]),
    ("short move (1 hand-width)", [REST, (0.2, 1, "open"), REST], 120, []),
    ("slow move (3 hand-widths in 3 s)", [REST, (3.0, 3, "open"), REST], 120, []),
    ("pointing right for 0.3 s", [REST, (0.3, 0, "point right"), REST], 120, []),
    ("pointing right for 2 s", [REST, (2.0, 0, "point right"), REST], 120, ["next_slide"]),
    ("pointing left for 1 s", [REST, (1.0, 0, "point left"), REST], 120, ["previous_slide"]),
]


def presentation_results():
    rows = []
    for name, segments, scale, expected in SCENARIOS:
        got = _run_presentation(segments, scale)
        rows.append({"scenario": name, "expected": " ".join(expected) or "none",
                     "got": " ".join(got) or "none", "correct": int(got == expected)})
    return rows


# ---------------------------------------------------------------- output

def save_csv(rows, name):
    RESULTS_DIR.mkdir(exist_ok=True)
    with open(RESULTS_DIR / name, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def print_table(rows, title):
    print(f"\n{title}")
    keys = list(rows[0])
    print("  " + " | ".join(keys))
    for row in rows:
        print("  " + " | ".join(str(row[k]) for k in keys))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--print", action="store_true", help="print tables, save nothing")
    args = parser.parse_args()

    poses_rows = gesture_results()
    by_side = summarise(poses_rows, "side")
    by_gesture = summarise(poses_rows, "gesture")
    cursor = cursor_results()
    presentation = presentation_results()

    for rows, title in ((by_side, "Thumb and gestures by visible side of the hand"),
                        (by_gesture, "Thumb and gestures by gesture"),
                        (cursor, "Cursor during a pinch"),
                        (presentation, "Presentation mode scenarios")):
        print_table(rows, title)
    if args.print:
        return

    save_csv(poses_rows, "poses.csv")
    save_csv(by_side, "thumb_by_side.csv")
    save_csv(by_gesture, "gestures.csv")
    save_csv(cursor, "cursor.csv")
    save_csv(presentation, "presentation.csv")

    from src import plots
    plots.gesture_gallery(DOCS_DIR / "gestures.png")
    plots.cursor_tradeoff([r for r in cursor if r["anchor"]], DOCS_DIR / "cursor_tradeoff.png")
    print(f"\nSaved CSV files to {RESULTS_DIR} and charts to {DOCS_DIR}")


if __name__ == "__main__":
    main()
