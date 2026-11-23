"""
Demo detekcji dłoni - etap 3, kamień milowy KM2
System rozpoznawania gestów dłoni w czasie rzeczywistym

Wersja dla: Python 3.14, MediaPipe 1.2.0

Korzysta z modułu hand_detector.py w taki sam sposób jak main.py:
    frame, hands_data = detector.find_hands(frame)

Co pokazuje:
  - obraz z kamery 1280x720 z odbiciem lustrzanym,
  - 21 punktów kluczowych dłoni i połączenia między nimi,
  - typ ręki (lewa / prawa) przy nadgarstku,
  - FPS oraz czas detekcji jednej klatki w ms.

Klawisze:
  N - włącz / wyłącz numery punktów (0-20)
  S - zapisz zrzut klatki do folderu zrzuty/
  Q - wyjście

Test rozpoznawania ręki: pokaż kamerze PRAWĄ rękę - powinien pojawić się
napis "Prawa reka". Jeśli jest odwrotnie, ustaw ZAMIEN_REKI = True.

Uruchomienie:  python demo_detekcji.py
"""

import os
import time

import cv2

from hand_detector import HandDetector

ZAMIEN_REKI = False


def narysuj_numery(frame, landmarks):
    """Rysuje numer (id) przy każdym z 21 punktów dłoni."""
    for lm in landmarks:
        cv2.putText(frame, str(lm['id']), (lm['x'] + 6, lm['y'] - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 3)
        cv2.putText(frame, str(lm['id']), (lm['x'] + 6, lm['y'] - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)


def narysuj_typ_reki(frame, landmarks, hand_type):
    """Rysuje etykietę lewa/prawa ręka przy nadgarstku (punkt 0)."""
    wrist = landmarks[0]
    label = "Prawa reka" if hand_type == "Right" else "Lewa reka"
    x, y = wrist['x'] - 50, wrist['y'] + 35
    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
    cv2.rectangle(frame, (x - 6, y - th - 8), (x + tw + 6, y + 8), (0, 0, 0), -1)
    cv2.putText(frame, label, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)


def narysuj_panel(frame, fps, detection_ms, hands_data, numery):
    cv2.rectangle(frame, (10, 10), (460, 155), (0, 0, 0), -1)
    cv2.rectangle(frame, (10, 10), (460, 155), (255, 255, 255), 2)
    cv2.putText(frame, "Etap 3: detekcja dloni (KM2)", (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

    kolor_fps = (0, 255, 0) if fps >= 20 else (0, 0, 255)
    cv2.putText(frame, f"FPS: {fps}", (20, 72),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, kolor_fps, 2)
    cv2.putText(frame, f"Detekcja: {detection_ms:.1f} ms", (170, 72),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)

    if hands_data:
        reka = "prawa" if hands_data[0]['hand_type'] == "Right" else "lewa"
        stan = f"Dlon wykryta: {reka}, punktow: {len(hands_data[0]['landmarks'])}"
        kolor = (0, 255, 0)
    else:
        stan, kolor = "Brak dloni w kadrze", (200, 200, 200)
    cv2.putText(frame, stan, (20, 105), cv2.FONT_HERSHEY_SIMPLEX, 0.6, kolor, 1)

    cv2.putText(frame, f"Numery punktow: {'wl.' if numery else 'wyl.'} (N)", (20, 135),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

    h = frame.shape[0]
    cv2.putText(frame, "N - numery punktow | S - zrzut | Q - wyjscie", (10, h - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)


def zapisz_zrzut(frame):
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zrzuty")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, time.strftime("detekcja_%Y%m%d_%H%M%S.png"))
    cv2.imwrite(path, frame)
    print(f"Zapisano zrzut: {path}")


def main():
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)
    if not cap.isOpened():
        print("Nie udało się otworzyć kamery.")
        return

    detector = HandDetector(swap_handedness=ZAMIEN_REKI)

    numery = False
    fps, licznik, t_fps = 0, 0, time.time()

    print("Demo detekcji uruchomione. N - numery punktów, S - zrzut, Q - wyjście.")
    print("Test: pokaż PRAWĄ rękę - na ekranie powinno być 'Prawa reka'.")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Błąd odczytu z kamery")
            break

        # Odbicie lustrzane dla intuicyjności
        frame = cv2.flip(frame, 1)

        # Detekcja dłoni - ten sam interfejs co w main.py
        frame, hands_data = detector.find_hands(frame)

        for hand in hands_data:
            if numery:
                narysuj_numery(frame, hand['landmarks'])
            narysuj_typ_reki(frame, hand['landmarks'], hand['hand_type'])

        licznik += 1
        if time.time() - t_fps >= 1:
            fps, licznik, t_fps = licznik, 0, time.time()

        narysuj_panel(frame, fps, detector.last_detection_ms, hands_data, numery)
        cv2.imshow("Demo detekcji dloni - KM2", frame)

        klawisz = cv2.waitKey(1) & 0xFF
        if klawisz in (ord('q'), ord('Q')):
            break
        if klawisz in (ord('n'), ord('N')):
            numery = not numery
        if klawisz in (ord('s'), ord('S')):
            zapisz_zrzut(frame)

    detector.close()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
