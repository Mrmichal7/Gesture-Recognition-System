import sys
import time

WYMAGANE = {
    "cv2": "5.0.0",
    "mediapipe": "1.2.0",
    "pyautogui": "0.9.54",
}

wyniki = []


def zapisz(nazwa, ok, opis):
    wyniki.append((nazwa, ok, opis))
    znak = "OK  " if ok else "BŁĄD"
    print(f"  [{znak}] {nazwa:<26} {opis}")


def test_python():
    v = sys.version_info
    ok = (v.major, v.minor) >= (3, 14)
    opis = f"{v.major}.{v.minor}.{v.micro}"
    if not ok:
        opis += "  -> ta wersja pakietu jest przygotowana dla Pythona 3.14"
    zapisz("Python", ok, opis)


def test_biblioteki():
    for modul, wersja in WYMAGANE.items():
        try:
            m = __import__(modul)
            zainstalowana = getattr(m, "__version__", "?")
            ok = zainstalowana == wersja
            opis = zainstalowana if ok else f"{zainstalowana} (oczekiwano {wersja})"
            zapisz(modul, ok, opis)
        except Exception as e:  # brak biblioteki lub błąd importu (np. brak ekranu)
            zapisz(modul, False, f"nie można zaimportować: {e}")


def test_kamera():
    try:
        import cv2
    except Exception:
        zapisz("Kamera", False, "brak OpenCV")
        return None

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        zapisz("Kamera", False, "nie udało się otworzyć kamery (indeks 0)")
        return None

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)

    ok, klatka = cap.read()
    if not ok:
        cap.release()
        zapisz("Kamera", False, "kamera otwarta, ale nie zwraca obrazu")
        return None

    # Pomiar rzeczywistej liczby klatek na sekundę (60 klatek)
    start = time.time()
    n = 0
    while n < 60:
        ok, klatka = cap.read()
        if not ok:
            break
        n += 1
    fps = n / (time.time() - start) if n else 0
    cap.release()

    h, w = klatka.shape[:2]
    zapisz("Kamera", True, f"{w}x{h}, zmierzone {fps:.1f} FPS")
    return klatka


def test_mediapipe(klatka):
    try:
        import cv2
        import numpy as np
        import mediapipe as mp

        # Ten sam model i te same ustawienia co w podglad_kamery.py
        from podglad_kamery import pobierz_model, utworz_detektor

        if not pobierz_model():
            zapisz("MediaPipe HandLandmarker", False, "brak pliku modelu hand_landmarker.task")
            return

        detektor = utworz_detektor()
        if klatka is None:
            klatka = np.zeros((720, 1280, 3), dtype=np.uint8)

        rgb = cv2.cvtColor(klatka, cv2.COLOR_BGR2RGB)
        obraz = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        start = time.time()
        wynik = detektor.detect_for_video(obraz, 0)
        czas_ms = (time.time() - start) * 1000
        detektor.close()

        dlon = "wykryto dłoń" if wynik.hand_landmarks else "brak dłoni w kadrze"
        zapisz("MediaPipe HandLandmarker", True, f"model działa, {czas_ms:.0f} ms/klatka ({dlon})")
    except Exception as e:
        zapisz("MediaPipe HandLandmarker", False, str(e))


def test_pyautogui():
    try:
        import pyautogui
        w, h = pyautogui.size()
        zapisz("PyAutoGUI - ekran", True, f"rozdzielczość {w}x{h}")
    except Exception as e:
        zapisz("PyAutoGUI - ekran", False, str(e))


def main():
    print("\n" + "=" * 64)
    print("  TEST ŚRODOWISKA - System rozpoznawania gestów dłoni")
    print("=" * 64)

    print("\n1. Interpreter")
    test_python()
    print("\n2. Biblioteki")
    test_biblioteki()
    print("\n3. Kamera")
    klatka = test_kamera()
    print("\n4. Model detekcji dłoni")
    test_mediapipe(klatka)
    print("\n5. Integracja z systemem")
    test_pyautogui()

    zaliczone = sum(1 for _, ok, _ in wyniki if ok)
    print("\n" + "-" * 64)
    print(f"  Wynik: {zaliczone}/{len(wyniki)} testów zaliczonych")
    if zaliczone == len(wyniki):
        print("  Środowisko gotowe do pracy.")
    else:
        print("  Popraw pozycje oznaczone jako BŁĄD (patrz README.md).")
    print("-" * 64 + "\n")

    return 0 if zaliczone == len(wyniki) else 1


if __name__ == "__main__":
    sys.exit(main())
