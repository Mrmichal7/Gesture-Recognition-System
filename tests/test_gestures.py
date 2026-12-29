import pytest

from src import synthetic as syn
from src.benchmark import OldThumbRecognizer, recognize
from src.gesture_recognizer import GestureRecognizer


# Thumb down is recognised only while the fist is held roughly sideways (see README, Limitations)
CASES = [(name, rotation) for name in syn.GESTURES for rotation in (-20, -10, 0, 10, 20)
         if not (name == "Kciuk w dol" and abs(rotation) > 10)]


@pytest.mark.parametrize("name, rotation", CASES)
@pytest.mark.parametrize("view", list(syn.VIEWS))
@pytest.mark.parametrize("scale", [45, 150])
def test_every_gesture_from_every_side_angle_and_distance(name, rotation, view, scale):
    landmarks = syn.gesture(name, scale=scale, rotation=rotation, mirror=syn.VIEWS[view])
    assert recognize(GestureRecognizer, landmarks, view[0]) == name


def test_thumb_down_tilted_20_degrees_is_missed_from_some_sides():
    """Known limitation: tilted further, curled fingers look extended to the finger rule."""
    missed = 0
    for view, mirror in syn.VIEWS.items():
        for rotation in (-20, 20):
            landmarks = syn.gesture("Kciuk w dol", rotation=rotation, mirror=mirror)
            missed += recognize(GestureRecognizer, landmarks, view[0]) != "Kciuk w dol"
    assert 0 < missed < 8


@pytest.mark.parametrize("name", ["Kciuk w gore", "Otwarta dlon", "Piesc", "Jeden palec"])
def test_thumb_state_does_not_depend_on_the_visible_side(name):
    recognizer = GestureRecognizer()
    palm = syn.gesture(name, mirror=False)
    back = syn.gesture(name, mirror=True)
    scale = recognizer._calculate_hand_scale(palm)
    assert recognizer._is_thumb_extended(palm, scale) == recognizer._is_thumb_extended(back, scale)


def test_old_thumb_rule_fails_on_the_back_of_the_hand():
    """The reason for the fix: the old rule trusted the hand label."""
    back = syn.gesture("Kciuk w gore", mirror=True)
    assert recognize(OldThumbRecognizer, back, "Right") != "Kciuk w gore"
    assert recognize(GestureRecognizer, back, "Right") == "Kciuk w gore"


def test_hand_scale_is_wrist_to_middle_finger_base():
    landmarks = syn.gesture("Otwarta dlon", scale=120)
    assert GestureRecognizer()._calculate_hand_scale(landmarks) == pytest.approx(120)


def test_one_odd_frame_does_not_change_the_gesture():
    recognizer = GestureRecognizer()
    fist, victory = syn.gesture("Piesc"), syn.gesture("Victory")
    for _ in range(5):
        recognizer.recognize_gesture(fist, "Right")
    assert recognizer.recognize_gesture(victory, "Right") == "Piesc"


def test_gesture_changes_after_a_majority_of_frames():
    recognizer = GestureRecognizer()
    fist, victory = syn.gesture("Piesc"), syn.gesture("Victory")
    for _ in range(5):
        recognizer.recognize_gesture(fist, "Right")
    results = [recognizer.recognize_gesture(victory, "Right") for _ in range(3)]
    assert results[-1] == "Victory"
