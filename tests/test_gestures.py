import pytest

from src import synthetic as syn
from src.benchmark import OldThumbRecognizer, recognize
from src.gesture_recognizer import GestureRecognizer


@pytest.mark.parametrize("name", list(syn.GESTURES))
@pytest.mark.parametrize("view", list(syn.VIEWS))
@pytest.mark.parametrize("rotation", [-20, 0, 20])
@pytest.mark.parametrize("scale", [45, 150])
def test_every_gesture_from_every_side_angle_and_distance(name, view, rotation, scale):
    landmarks = syn.gesture(name, scale=scale, rotation=rotation, mirror=syn.VIEWS[view])
    assert recognize(GestureRecognizer, landmarks, view[0]) == name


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
