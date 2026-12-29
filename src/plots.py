"""Charts for the README."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from src import synthetic as syn  # noqa: E402

INK = "#121A2B"
MUTED = "#6B7388"
TEAL = "#0E9C8C"
PINK = "#E0346B"

CONNECTIONS = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
               (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15), (15, 16),
               (13, 17), (0, 17), (17, 18), (18, 19), (19, 20)]

LABELS = {
    "Otwarta dlon": ("Open hand", "neutral"),
    "Jeden palec": ("1 finger", "mouse cursor"),
    "Victory": ("Victory", "scroll up"),
    "Trzy palce": ("3 fingers", "scroll down"),
    "Kciuk w gore": ("Thumb up", "volume +"),
    "Kciuk w dol": ("Thumb down", "volume −"),
    "Piesc": ("Fist", "play / pause (hold)"),
    "OK Sign": ("OK", "screenshot (hold)"),
}


def gesture_gallery(path):
    """The 8 static gestures drawn from their 21 landmarks."""
    fig, axes = plt.subplots(2, 4, figsize=(12, 6.4))
    for ax, (name, (title, action)) in zip(axes.flat, LABELS.items()):
        points = syn.gesture_shape(name)
        for a, b in CONNECTIONS:
            ax.plot([points[a][0], points[b][0]], [points[a][1], points[b][1]],
                    color=TEAL, linewidth=2.5, solid_capstyle="round")
        xs, ys = zip(*points)
        ax.scatter(xs, ys, s=22, color=INK, zorder=3)
        key = 4 if name.startswith("Kciuk") else 8      # thumb tip or index fingertip
        ax.scatter([points[key][0]], [points[key][1]], s=70, color=PINK, zorder=4)
        ax.set_title(f"{title}\n", fontsize=13, color=INK, fontweight="bold", pad=0)
        ax.text(0.5, 1.0, action, transform=ax.transAxes, ha="center", va="bottom",
                fontsize=11, color=MUTED)
        cx = (min(xs) + max(xs)) / 2
        cy = (min(ys) + max(ys)) / 2
        ax.set_xlim(cx - 1.25, cx + 1.25)
        ax.set_ylim(cy + 1.45, cy - 1.45)
        ax.set_aspect("equal")
        ax.axis("off")
    fig.suptitle("Static gestures, drawn from the 21 hand landmarks", fontsize=14, color=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def cursor_tradeoff(rows, path, default=0.12):
    """Cursor shift during a pinch vs. lag when the fingertip moves on its own."""
    tracking = [r["finger_tracking"] for r in rows]
    shift = [100 * r["cursor_shift"] for r in rows]
    lag = [r["lag_s"] for r in rows]
    tip = 100 * rows[0]["fingertip_shift"]

    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4.2))
    left.plot(tracking, shift, marker="o", color=PINK, linewidth=2)
    left.axhline(tip, color=MUTED, linestyle="--", linewidth=1)
    left.text(tracking[-1], tip, f"fingertip moves {tip:.0f}%", ha="right", va="bottom",
              color=MUTED, fontsize=10)
    left.set_ylim(0, tip * 1.15)
    left.set_title("Cursor shift during a fast pinch", color=INK)
    left.set_ylabel("% of screen height")

    right.plot(tracking, lag, marker="o", color=TEAL, linewidth=2)
    right.set_ylim(0, max(lag) * 1.15)
    right.set_title("Delay when only the fingertip moves", color=INK)
    right.set_ylabel("seconds to reach 90%")

    for ax in (left, right):
        ax.axvline(default, color=INK, linewidth=1, alpha=0.4)
        ax.text(default, ax.get_ylim()[1] * 0.97, f" default {default}", va="top",
                fontsize=10, color=INK)
        ax.set_xlabel("finger tracking factor (MouseMode.SLEDZENIE_PALCA)")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)
