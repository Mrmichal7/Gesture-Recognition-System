"""Synthetic hand poses in the MediaPipe landmark format.

Used by the tests and by src/benchmark.py, so the logic can be checked without a camera.
A pose is built in "hand units" (wrist -> middle-finger base = 1), then mirrored,
rotated, scaled and placed in a frame. The result has the same keys as the output of
HandDetector: id, x, y (pixels), z, norm_x, norm_y.

Canonical pose: right hand, palm towards the camera, fingers up, thumb on the +x side.
A mirrored pose looks like the back of the same hand, or the palm of the other hand.
"""
import math

FRAME_W, FRAME_H = 1280, 720

WRIST = (0.0, 0.0)
MCP = {"index": (0.30, -0.95), "middle": (0.0, -1.0), "ring": (-0.25, -0.95), "pinky": (-0.45, -0.85)}
DIRECTION = {"index": (0.12, -1.0), "middle": (0.0, -1.0), "ring": (-0.10, -1.0), "pinky": (-0.20, -1.0)}
LENGTH = {"index": 1.0, "middle": 1.05, "ring": 0.95, "pinky": 0.8}

THUMB = {
    "extended": [(0.25, -0.15), (0.45, -0.35), (0.60, -0.55), (0.72, -0.72)],
    "curled": [(0.25, -0.15), (0.35, -0.35), (0.20, -0.50), (0.05, -0.55)],
    "ok": [(0.25, -0.15), (0.45, -0.40), (0.55, -0.70), (0.50, -0.95)],
}
INDEX_OK = [(0.42, -1.30), (0.58, -1.25), (0.60, -1.05)]  # index bent to touch the thumb

GESTURES = {
    # name used by GestureRecognizer: (thumb, set of extended fingers, hand rotation in degrees)
    "Otwarta dlon": ("extended", {"index", "middle", "ring", "pinky"}, 0),
    "Piesc": ("curled", set(), 0),
    "Jeden palec": ("curled", {"index"}, 0),
    "Victory": ("curled", {"index", "middle"}, 0),
    "Trzy palce": ("curled", {"index", "middle", "ring"}, 0),
    # Thumb up / down: a fist turned sideways, the thumb pointing up or down
    "Kciuk w gore": ("extended", set(), -70),
    "Kciuk w dol": ("extended", set(), 100),
    "OK Sign": ("ok", {"middle", "ring", "pinky"}, 0),
}


def _finger(name, extended):
    """PIP, DIP and tip of one finger, in hand units."""
    mx, my = MCP[name]
    if extended:
        dx, dy = DIRECTION[name]
        n = math.hypot(dx, dy)
        dx, dy = dx / n * LENGTH[name], dy / n * LENGTH[name]
        return [(mx + dx * f, my + dy * f) for f in (0.45, 0.75, 1.0)]
    return [(mx, my - 0.30), (mx, my - 0.12), (mx, my + 0.05)]


def shape(thumb="curled", extended=(), index=None):
    """21 points in hand units. `index` overrides the PIP, DIP and tip of the index finger."""
    points = [WRIST] + list(THUMB[thumb])
    for name in ("index", "middle", "ring", "pinky"):
        points.append(MCP[name])
        joints = index if (name == "index" and index is not None) else _finger(name, name in extended)
        points.extend(joints)
    return points


def rotate(points, degrees):
    """Rotate a shape around the wrist (clockwise on screen)."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [(x * c - y * s, x * s + y * c) for x, y in points]


def gesture_shape(name):
    thumb, extended, rotation = GESTURES[name]
    points = shape(thumb, extended, index=INDEX_OK if name == "OK Sign" else None)
    return rotate(points, rotation)


def blend(a, b, f):
    """Point-by-point interpolation between two shapes (0 -> a, 1 -> b)."""
    return [(ax + (bx - ax) * f, ay + (by - ay) * f) for (ax, ay), (bx, by) in zip(a, b)]


def place(points, center=(640, 400), scale=150.0, rotation=0.0, mirror=False):
    """Hand units -> landmark dictionaries in a FRAME_W x FRAME_H frame.

    center: wrist position in pixels; scale: pixels per hand unit (= hand scale);
    rotation: degrees, clockwise on screen; mirror: flip left-right.
    """
    c, s = math.cos(math.radians(rotation)), math.sin(math.radians(rotation))
    landmarks = []
    for i, (x, y) in enumerate(points):
        if mirror:
            x = -x
        x, y = x * c - y * s, x * s + y * c
        px, py = center[0] + x * scale, center[1] + y * scale
        landmarks.append({"id": i, "x": px, "y": py, "z": 0.0,
                          "norm_x": px / FRAME_W, "norm_y": py / FRAME_H})
    return landmarks


def gesture(name, **placement):
    """Landmarks of one of the 8 static gestures."""
    return place(gesture_shape(name), **placement)


# Hand label and visible side -> mirror flag of the canonical pose
VIEWS = {
    ("Right", "palm"): False,
    ("Right", "back"): True,
    ("Left", "palm"): True,
    ("Left", "back"): False,
}
