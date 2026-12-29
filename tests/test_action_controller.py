from src.action_controller import ActionController

FPS = 30


def run(gestures_by_frame, **kwargs):
    """Feed one gesture per frame, return (time, action) pairs."""
    controller, out = ActionController(), []
    for frame, gesture in enumerate(gestures_by_frame):
        t = frame / FPS
        out += [(t, a) for a in controller.update(t, gesture, **kwargs)]
    return out


def test_continuous_gesture_starts_after_0_2_s_and_repeats_every_0_15_s():
    actions = run(["Victory"] * FPS)                  # 1 s of Victory
    times = [t for t, a in actions if a == "scroll_up"]
    assert times[0] >= 0.2 and times[0] < 0.25
    gaps = [b - a for a, b in zip(times, times[1:])]
    assert all(0.15 <= g < 0.2 for g in gaps)


def test_short_continuous_gesture_does_nothing():
    assert run(["Brak gestu"] * 5 + ["Trzy palce"] * 5 + ["Brak gestu"] * 5) == []


def test_one_shot_gesture_needs_a_0_5_s_hold_and_fires_once():
    actions = run(["Piesc"] * (2 * FPS))
    assert [a for _, a in actions] == ["pause_media"]
    assert actions[0][0] >= 0.5


def test_short_one_shot_gesture_does_nothing():
    assert run(["OK Sign"] * 9 + ["Otwarta dlon"] * 30) == []


def test_fast_hand_motion_restarts_the_hold():
    controller = ActionController()
    for frame in range(12):                           # 0.4 s of a fist
        controller.update(frame / FPS, "Piesc")
    controller.update(12 / FPS, "Piesc", szybki_ruch=True)
    assert controller.update(0.55, "Piesc") == []     # would have fired without the motion


def test_open_hand_is_neutral():
    assert run(["Otwarta dlon"] * (3 * FPS)) == []


def test_static_gestures_are_ignored_in_mouse_mode():
    assert run(["Victory"] * FPS, tryb_myszy=True) == []


def test_mouse_button_is_released_when_the_hand_is_lost():
    controller = ActionController()
    assert controller.update(0.0, "Jeden palec", tryb_myszy=True, zdarzenie_myszy="Klikniecie") == ["mouse_down"]
    assert controller.update(0.1, "Brak gestu", tryb_myszy=False) == ["mouse_up"]


def test_swipes_map_to_slides():
    controller = ActionController()
    assert controller.update(0.0, "Otwarta dlon", przesuniecie="Przesuniecie w prawo") == ["next_slide"]
    assert controller.update(1.0, "Otwarta dlon", przesuniecie="Przesuniecie w lewo") == ["previous_slide"]
