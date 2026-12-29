from src import benchmark as bm
from src.dynamic_gestures import MouseMode, SwipeDetector
from src.gesture_recognizer import GestureRecognizer
from src import synthetic as syn


def test_pinch_clicks_without_moving_the_cursor_like_the_fingertip():
    shift, clicked = bm.pinch_shift(MouseMode.SLEDZENIE_PALCA)
    tip = abs(bm._tip_y(bm.PINCHED) - bm._tip_y(bm.POINTING))
    assert clicked
    assert shift < 0.2 * tip


def test_cursor_still_follows_the_fingertip_without_a_pinch():
    assert bm.tracking_lag(MouseMode.SLEDZENIE_PALCA) < 1.0


def test_raising_other_fingers_ends_mouse_mode():
    mouse, recognizer = MouseMode(), GestureRecognizer()
    bm._mouse_step(mouse, recognizer, bm.POINTING, 0.0)
    for frame in range(5):
        bm._mouse_step(mouse, recognizer, bm.POINTING, frame / 30)
    assert mouse.aktywny
    bm._mouse_step(mouse, recognizer, syn.gesture_shape("Otwarta dlon"), 0.2)
    assert not mouse.aktywny


def test_release_after_pinch():
    mouse, recognizer = MouseMode(), GestureRecognizer()
    events = []
    frame = 0
    for points in [bm.POINTING] * 10 + [bm.PINCHED] * 5 + [bm.POINTING] * 5:
        events.append(bm._mouse_step(mouse, recognizer, points, frame / 30)[1])
        frame += 1
    assert [e for e in events if e] == ["Klikniecie", "Puszczenie"]


def _swipe(detector, x_from, x_to, t0, frames=9):
    open_hand = syn.gesture_shape("Otwarta dlon")
    fingers = [True] * 5
    event = None
    for i in range(frames + 1):
        x = x_from + (x_to - x_from) * i / frames
        landmarks = syn.place(open_hand, center=(x * syn.FRAME_W, 500), scale=100)
        event = detector.update(landmarks, fingers, t0 + i / 30) or event
    return event


def test_full_mode_swipe_must_end_in_its_zone():
    detector = SwipeDetector()
    assert _swipe(detector, 0.35, 0.75, 0.0) == "Przesuniecie w prawo"
    assert _swipe(detector, 0.75, 0.50, 1.0) is None       # hand returns to the middle
