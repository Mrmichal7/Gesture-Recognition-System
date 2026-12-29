# Hand Gesture Control: Can a Webcam Replace the Mouse?

[![tests](https://github.com/Mrmichal7/Gesture-Recognition-System/actions/workflows/tests.yml/badge.svg)](https://github.com/Mrmichal7/Gesture-Recognition-System/actions/workflows/tests.yml)

Can an ordinary webcam, with no extra hardware, control a computer reliably enough to use every day?
We built a real-time system that tracks the hand with MediaPipe, recognises the gesture and turns it
into a system action: cursor, click and drag, scrolling, volume, media and presentation slides.

This repository is based on my engineering thesis at the Cracow University of Technology,
*System rozpoznawania gestów dłoni w czasie rzeczywistym z wykorzystaniem kamery, MediaPipe, OpenCV
i PyAutoGUI* (Real-time hand gesture recognition with a camera, MediaPipe, OpenCV and PyAutoGUI).
After the thesis I refined and extended it: the code is now a package, every result is reproducible
from one command, and the gesture, timing, mouse and presentation logic is covered by automated tests.

![The 8 static gestures, drawn from the 21 hand landmarks](docs/gestures.png)

## Key results

**320 synthetic hand poses: 8 gestures × left and right hand × palm and back × 5 angles (−20° to 20°) × near and far**

| Thumb rule | Thumb state correct | Gesture correct |
|---|---|---|
| Old: x-coordinate + hand label | 228 / 320 (71%) | 260 / 320 (81%) |
| New: projection on the palm axis | **320 / 320** | **312 / 320 (97.5%)** |

- **The old thumb rule failed when the back of the hand faced the camera** (108 / 160 correct) and when
  the fist was turned sideways for thumb up or down. The new rule measures the thumb along the palm
  (index base minus pinky base), so the side of the hand and the hand label no longer matter.
- **The 8 remaining misses are all thumb down** with the fist tilted 20° from sideways: the curled fingers
  then look extended to the finger rule.
- **A pinch no longer drags the cursor off target.** During a fast pinch the fingertip moves 43.5% of
  the screen height. Our cursor moves 5.7%:

| Cursor follows | Shift during a fast pinch |
|---|---|
| Fingertip directly | 43.5% of screen height |
| Finger base + smoothed offset to the tip | 31.4% |
| Same, with the offset frozen as the thumb approaches (default) | **5.7%** |

- **Presentation mode passes all 10 test scenarios**: swipes near and far from the camera switch exactly
  one slide, while returning the hand, short or slow moves and brief pointing switch none.

![Cursor shift during a pinch vs. tracking delay](docs/cursor_tradeoff.png)

Smoothing the fingertip more keeps the cursor still during a pinch but makes it slower to follow the
finger. The default (0.12) keeps the shift under 6% with a 0.7 s delay.

The full technical description, in Polish, is in [`docs/DOKUMENTACJA.md`](docs/DOKUMENTACJA.md).

## Method

- **Detection:** MediaPipe `HandLandmarker` (Tasks API, VIDEO mode) gives 21 landmarks per frame.
- **Classification:** finger states from landmark geometry. Every threshold is a fraction of the hand
  scale (wrist to middle-finger base), so the same rules work close to and far from the camera.
  A 5-frame buffer with a 60% majority removes single-frame errors.
- **Decision:** continuous gestures start after 0.2 s and repeat every 0.15 s; one-shot gestures need a
  0.5 s hold; the open hand is neutral; fast hand motion restarts a hold.
- **Presentation mode:** pointing held for 0.5 s, or a swipe of at least 2 hand-widths in 0.5 s ending
  1.5 hand-widths from the rest position. After a swipe the opposite direction is locked until the
  hand returns.
- **Evaluation:** synthetic poses and motion scenarios built from the landmark format
  (`src/synthetic.py`), plus manual tests with a webcam.

## Gestures

| Gesture | Action |
|---|---|
| 1 finger | mouse cursor (pinch = click, hold = drag) |
| Victory / 3 fingers | scroll up / down |
| Thumb up / down | volume + / − |
| Fist (hold 0.5 s) | play / pause |
| OK (hold 0.5 s) | screenshot |
| Swipe right / left | next / previous slide |
| Open hand | none, rest pose |

## Download

Windows: download `GestureControl.exe` from [Releases](https://github.com/Mrmichal7/Gesture-Recognition-System/releases)
and run it, no Python needed. Add `--prezentacja` to a shortcut for presentation mode.
The exe is built and self-tested by GitHub Actions on every version tag (`git tag v1.0 && git push origin v1.0`);
`build_exe.bat` builds it locally.

## How to run

```bash
git clone https://github.com/Mrmichal7/Gesture-Recognition-System.git
cd Gesture-Recognition-System
python -m venv .venv
.venv\Scripts\activate          # Windows; macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt

python -m src.demo_gestow           # recognition preview, no system actions
python -m src.main                  # gestures control the computer
python -m src.main --prezentacja    # presentation mode: slides only
python -m src.benchmark             # every number above -> results/ and docs/
python -m pytest
```

Python 3.14 and a webcam. The hand model downloads to `models/` on first run.
The entry scripts can also be started with the Run button in VS Code.
Keys in the preview window: `A` actions on/off, `P` presentation mode, `Q` quit.
Another camera, e.g. a phone used as a webcam: `--kamera 1`, or a stream address such as `--kamera http://192.168.0.5:8080/video`.
`python -m src.kamery` (exe: `GestureControl.exe --kamery`) lists the cameras with a preview of each.
`src.main` performs real actions; moving the physical mouse to a screen corner turns them off.

## Project structure

```
src/hand_detector.py        camera frame -> MediaPipe -> 21 landmarks
src/gesture_recognizer.py   finger states and static gestures
src/dynamic_gestures.py     mouse mode, pinch, swipe
src/tryb_prezentacji.py     presentation mode: pointing and swipe in hand-widths
src/action_controller.py    when a gesture becomes an action
src/system_actions.py       actions through PyAutoGUI
src/main.py                 the application
src/demo_gestow.py          recognition demo with diagnostics
src/test_skutecznosci.py    webcam accuracy test -> results/webcam/
src/synthetic.py            synthetic hand poses
src/benchmark.py            all experiments
src/plots.py                charts
results/                    numbers behind every result above
tests/                      gesture, timing, mouse and presentation tests
docs/                       charts and technical documentation (Polish)
gesture_control.py          entry point of the Windows exe (--selftest checks the bundle)
GestureControl.spec         PyInstaller build; build_exe.bat builds it on Windows
.github/workflows/          tests on every push, exe build on version tags
```

## Limitations

- Results above come from **synthetic poses**, which are clean examples of each gesture. They show
  robustness to hand side, angle and distance, not accuracy on real camera images. A webcam accuracy
  test is included (`src.test_skutecznosci`).
- One hand is tracked. Gestures are classified with geometric rules, not a trained model.
- Thumb down works only with the fist held roughly sideways (about ±10° in our poses).
- MediaPipe can swap the left/right label when the back of the hand faces the camera; classification
  does not use this label.
- Detection depends on lighting and camera quality.

## Authors

Michał Jurczak, Filip Adamczyk, Szymon Barański

Developed as a team project for my engineering thesis, Cracow University of Technology, 2026/2027,
then refined and extended by Michał Jurczak.

Hand model: [MediaPipe Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker).
