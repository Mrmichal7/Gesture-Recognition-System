import os
import time
import urllib.request

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/latest/hand_landmarker.task")
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_landmarker.task")


def pobierz_model():
    """Pobiera model detekcji dłoni, jeśli nie ma go obok skryptu."""
    if os.path.exists(MODEL_PATH):
        return True
    print("Pobieranie modelu hand_landmarker.task ...")
    try:
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        print("Model pobrany.")
        return True
    except Exception as e:
        print(f"Nie udało się pobrać modelu: {e}")
        print(f"Pobierz go ręcznie z:\n  {MODEL_URL}\ni zapisz jako:\n  {MODEL_PATH}")
        return False


def utworz_detektor():
    """Tworzy detektor dłoni w trybie VIDEO (kolejne klatki ze znacznikiem czasu)."""
    opcje = vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=MODEL_PATH),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.8,
        min_hand_presence_confidence=0.8,
        min_tracking_confidence=0.8,
    )
    return vision.HandLandmarker.create_from_options(opcje)


def przygotuj_kamere(indeks=0):
    cap = cv2.VideoCapture(indeks)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)
    return cap


def narysuj_dlon(klatka, punkty):
    """Rysuje 21 punktów dłoni i połączenia między nimi."""
    vision.drawing_utils.draw_landmarks(
        klatka,
        punkty,
        vision.HandLandmarksConnections.HAND_CONNECTIONS,
        vision.drawing_styles.get_default_hand_landmarks_style(),
        vision.drawing_styles.get_default_hand_connections_style(),
    )


def narysuj_panel(klatka, fps, landmarki_wlaczone, dlon_wykryta):
    cv2.rectangle(klatka, (10, 10), (430, 125), (0, 0, 0), -1)
    cv2.rectangle(klatka, (10, 10), (430, 125), (255, 255, 255), 2)
    cv2.putText(klatka, "Etap 2/3: akwizycja obrazu", (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

    kolor_fps = (0, 255, 0) if fps >= 20 else (0, 0, 255)
    cv2.putText(klatka, f"FPS: {fps}", (20, 72),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, kolor_fps, 2)

    if landmarki_wlaczone:
        stan = "MediaPipe: " + ("dlon wykryta" if dlon_wykryta else "brak dloni")
        kolor = (0, 255, 0) if dlon_wykryta else (200, 200, 200)
    else:
        stan = "MediaPipe: wylaczony (L)"
        kolor = (200, 200, 200)
    cv2.putText(klatka, stan, (20, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.55, kolor, 1)

    h = klatka.shape[0]
    cv2.putText(klatka, "L - punkty dloni | Q - wyjscie", (10, h - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)


def main():
    if not pobierz_model():
        return

    cap = przygotuj_kamere()
    if not cap.isOpened():
        print("Nie udało się otworzyć kamery. Uruchom najpierw test_srodowiska.py")
        return

    detektor = utworz_detektor()

    landmarki_wlaczone = False
    fps, licznik, t_fps = 0, 0, time.time()
    start = time.monotonic()
    ostatni_ts = -1

    print("Podgląd uruchomiony. L - punkty dłoni, Q - wyjście.")

    while True:
        ok, klatka = cap.read()
        if not ok:
            print("Błąd odczytu z kamery")
            break

        # Odbicie lustrzane - ruch dłoni zgodny z tym, co widzi użytkownik
        klatka = cv2.flip(klatka, 1)

        dlon_wykryta = False
        if landmarki_wlaczone:
            # MediaPipe wymaga RGB, OpenCV dostarcza BGR
            rgb = cv2.cvtColor(klatka, cv2.COLOR_BGR2RGB)
            obraz = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

            # Tryb VIDEO wymaga rosnących znaczników czasu w milisekundach
            ts = int((time.monotonic() - start) * 1000)
            if ts <= ostatni_ts:
                ts = ostatni_ts + 1
            ostatni_ts = ts

            wynik = detektor.detect_for_video(obraz, ts)
            if wynik.hand_landmarks:
                dlon_wykryta = True
                for punkty in wynik.hand_landmarks:
                    narysuj_dlon(klatka, punkty)

        licznik += 1
        if time.time() - t_fps >= 1:
            fps, licznik, t_fps = licznik, 0, time.time()

        narysuj_panel(klatka, fps, landmarki_wlaczone, dlon_wykryta)
        cv2.imshow("Podglad kamery - test srodowiska", klatka)

        klawisz = cv2.waitKey(1) & 0xFF
        if klawisz in (ord('q'), ord('Q')):
            break
        if klawisz in (ord('l'), ord('L')):
            landmarki_wlaczone = not landmarki_wlaczone

    detektor.close()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
