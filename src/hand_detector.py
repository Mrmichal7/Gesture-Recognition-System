"""
Moduł detekcji dłoni przy użyciu MediaPipe

Wersja dla: Python 3.14, MediaPipe 1.2.0 (interfejs HandLandmarker, MediaPipe Tasks)

Interfejs klasy jest taki sam jak w poprzedniej wersji modułu:
find_hands(frame, draw) zwraca (frame, hands_data), gdzie hands_data to lista
słowników {'landmarks': [...21 punktów...], 'hand_type': 'Right' | 'Left'}.
Dzięki temu pozostałe moduły (gesture_recognizer.py, system_actions.py, main.py)
nie wymagają zmian.
"""

import os
import sys
import time
import urllib.request

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/latest/hand_landmarker.task")


def _folder_modelu():
    """Folder z modelem: models/ w repozytorium albo, w wersji exe, model wbudowany w plik."""
    if getattr(sys, "frozen", False):
        wbudowany = os.path.join(getattr(sys, "_MEIPASS", ""), "models")
        if os.path.exists(os.path.join(wbudowany, "hand_landmarker.task")):
            return wbudowany
        # Brak modelu w pliku exe - pobieranie do folderu obok programu
        return os.path.join(os.path.dirname(sys.executable), "models")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")


MODEL_DIR = _folder_modelu()
MODEL_PATH = os.path.join(MODEL_DIR, "hand_landmarker.task")


def zrodlo_kamery(domyslna=0):
    """Źródło obrazu z parametru --kamera: numer kamery (0, 1, 2...) albo adres strumienia.

    python -m src.main --kamera 1                              kamera nr 1 (np. telefon)
    python -m src.main --kamera http://192.168.0.5:8080/video  strumień z aplikacji w telefonie
    """
    if "--kamera" in sys.argv:
        i = sys.argv.index("--kamera")
        if i + 1 < len(sys.argv):
            wartosc = sys.argv[i + 1]
            return int(wartosc) if wartosc.isdigit() else wartosc
    return domyslna


def pobierz_model():
    """Pobiera model detekcji dłoni do folderu models/, jeśli jeszcze go tam nie ma."""
    if os.path.exists(MODEL_PATH):
        return True
    os.makedirs(MODEL_DIR, exist_ok=True)
    print("Pobieranie modelu hand_landmarker.task ...")
    try:
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        print("Model pobrany.")
        return True
    except Exception as e:
        print(f"Nie udało się pobrać modelu: {e}")
        print(f"Pobierz go ręcznie z:\n  {MODEL_URL}\ni zapisz jako:\n  {MODEL_PATH}")
        return False


class HandDetector:
    """Klasa obsługująca detekcję dłoni za pomocą MediaPipe HandLandmarker"""

    def __init__(self, mode=False, max_hands=1, detection_confidence=0.8,
                 tracking_confidence=0.8, swap_handedness=False):
        """
        Inicjalizacja detektora dłoni

        Args:
            mode: Tryb statyczny - pojedyncze obrazy (True) lub wideo (False)
            max_hands: Maksymalna liczba wykrywanych dłoni
            detection_confidence: Minimalna pewność detekcji (0.0-1.0)
            tracking_confidence: Minimalna pewność śledzenia (0.0-1.0)
            swap_handedness: Zamiana oznaczeń Left/Right - ustawić na True,
                jeśli po teście z kamerą prawa ręka jest opisywana jako lewa
        """
        self.mode = mode
        self.max_hands = max_hands
        self.detection_confidence = detection_confidence
        self.tracking_confidence = tracking_confidence
        self.swap_handedness = swap_handedness

        if not pobierz_model():
            raise RuntimeError("Brak pliku modelu hand_landmarker.task")

        # Inicjalizacja MediaPipe HandLandmarker
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=MODEL_PATH),
            running_mode=vision.RunningMode.IMAGE if self.mode else vision.RunningMode.VIDEO,
            num_hands=self.max_hands,
            min_hand_detection_confidence=self.detection_confidence,
            min_hand_presence_confidence=self.detection_confidence,
            min_tracking_confidence=self.tracking_confidence,
        )
        self.landmarker = vision.HandLandmarker.create_from_options(options)

        # Tryb VIDEO wymaga rosnących znaczników czasu (ms)
        self._start_time = time.monotonic()
        self._last_timestamp = -1

        # Czas ostatniej detekcji w ms (do pomiaru wydajności)
        self.last_detection_ms = 0.0

    def _next_timestamp(self):
        """Zwraca kolejny, ściśle rosnący znacznik czasu w milisekundach."""
        ts = int((time.monotonic() - self._start_time) * 1000)
        if ts <= self._last_timestamp:
            ts = self._last_timestamp + 1
        self._last_timestamp = ts
        return ts

    def find_hands(self, frame, draw=True):
        """
        Wykrywa dłonie w obrazie i zwraca przetworzoną klatkę oraz dane

        Args:
            frame: Obraz z kamery (BGR)
            draw: Czy rysować punkty i połączenia na obrazie

        Returns:
            frame: Obraz z naniesionymi punktami (jeśli draw=True)
            hands_data: Lista słowników z danymi o wykrytych dłoniach
        """
        # Konwersja BGR -> RGB (MediaPipe wymaga RGB)
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)

        # Przetwarzanie przez MediaPipe
        start = time.perf_counter()
        if self.mode:
            self.results = self.landmarker.detect(mp_image)
        else:
            self.results = self.landmarker.detect_for_video(mp_image, self._next_timestamp())
        self.last_detection_ms = (time.perf_counter() - start) * 1000

        hands_data = self._convert_results(self.results, frame.shape)

        if draw:
            for hand_landmarks in self.results.hand_landmarks:
                vision.drawing_utils.draw_landmarks(
                    frame,
                    hand_landmarks,
                    vision.HandLandmarksConnections.HAND_CONNECTIONS,
                    vision.drawing_styles.get_default_hand_landmarks_style(),
                    vision.drawing_styles.get_default_hand_connections_style(),
                )

        return frame, hands_data

    def _convert_results(self, results, frame_shape):
        """
        Konwertuje wynik HandLandmarker do formatu używanego w projekcie
        (taki sam jak w poprzedniej wersji modułu).
        """
        hands_data = []
        h, w = frame_shape[:2]

        for hand_idx, hand_landmarks in enumerate(results.hand_landmarks):
            # Ekstrakcja współrzędnych punktów
            landmarks_list = []
            for lm_id, landmark in enumerate(hand_landmarks):
                # Konwersja znormalizowanych współrzędnych na piksele
                cx, cy = int(landmark.x * w), int(landmark.y * h)
                landmarks_list.append({
                    'id': lm_id,
                    'x': cx,
                    'y': cy,
                    'z': landmark.z,
                    'norm_x': landmark.x,  # Znormalizowane współrzędne (0-1)
                    'norm_y': landmark.y
                })

            # Określenie czy to lewa czy prawa dłoń
            hand_type = results.handedness[hand_idx][0].category_name
            if self.swap_handedness:
                hand_type = "Left" if hand_type == "Right" else "Right"

            hands_data.append({
                'landmarks': landmarks_list,
                'hand_type': hand_type
            })

        return hands_data

    def close(self):
        """Zamknięcie zasobów MediaPipe"""
        if hasattr(self, 'landmarker'):
            self.landmarker.close()
            del self.landmarker

    def __del__(self):
        self.close()


if __name__ == "__main__":
    # python -m src.hand_detector  ->  pobiera model do folderu models/
    sys.exit(0 if pobierz_model() else 1)
