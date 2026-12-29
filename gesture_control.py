"""Entry point of the Windows executable built with PyInstaller (GestureControl.spec).

GestureControl.exe                  full mode: gestures control the computer
GestureControl.exe --prezentacja    presentation mode: slides only
GestureControl.exe --kamera 1       another camera, e.g. a phone (or a stream URL)
GestureControl.exe --selftest       check the bundle (MediaPipe library and model), no camera
GestureControl.exe --kamery         list cameras with a preview of each
"""
import sys
import traceback


def selftest():
    """Load MediaPipe and the hand model and run detection on an empty frame."""
    import numpy as np

    from src.hand_detector import MODEL_PATH, HandDetector
    print(f"Model: {MODEL_PATH}")
    detector = HandDetector(mode=True)
    _, hands = detector.find_hands(np.zeros((480, 640, 3), dtype=np.uint8), draw=False)
    detector.close()
    print(f"Self-test OK: detector loaded, {len(hands)} hands on an empty frame")


def run():
    if "--selftest" in sys.argv:
        selftest()
        return
    if "--kamery" in sys.argv:
        from src.kamery import main as lista_kamer
        lista_kamer()
        input("\nNacisnij Enter, aby zamknac okno...")
        return
    from src.main import main
    main()


if __name__ == "__main__":
    try:
        run()
    except Exception:
        traceback.print_exc()
        if getattr(sys, "frozen", False) and "--selftest" not in sys.argv:
            input("\nWystapil blad. Nacisnij Enter, aby zamknac okno...")
        sys.exit(1)
