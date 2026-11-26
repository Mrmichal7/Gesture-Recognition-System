"""
Demo rozpoznawania gestów - etap 4, kamień milowy KM3
System rozpoznawania gestów dłoni w czasie rzeczywistym

Wersja dla: Python 3.14, MediaPipe 1.2.0

Łączy detekcję dłoni (hand_detector.py) z klasyfikacją gestów
(gesture_recognizer.py) i pokazuje na żywo:
  - nazwę rozpoznanego gestu i przypisaną do niego akcję,
  - stan 5 palców,
  - zawartość bufora stabilizującego (5 ostatnich klatek),
  - legendę 8 gestów z zaznaczonym aktualnym.

Akcje systemowe NIE są wykonywane - to etap 5.

Klawisze:
  S - zapisz zrzut klatki (folder zrzuty/)
  Q - wyjście

Uruchomienie:  python demo_gestow.py
"""

import os
import time

import cv2

from hand_detector import HandDetector
from gesture_recognizer import GestureRecognizer

# Numer kamery: 0 - wbudowana; kamera z telefonu (DroidCam, Iriun, Połącz z telefonem)
# ma zwykle numer 1 lub 2
KAMERA = 0

# Ustaw na True, jeśli w demo_detekcji.py prawa ręka była opisywana jako lewa
ZAMIEN_REKI = False

# Nazwy gestów zwracane przez GestureRecognizer -> (opis, akcja)
GESTY = {
    "Jeden palec": ("1 palec", "Kursor myszy"),
    "Victory": ("Victory", "Przewin w gore"),
    "Trzy palce": ("3 palce", "Przewin w dol"),
    "Kciuk w gore": ("Kciuk w gore", "Glosnosc +"),
    "Kciuk w dol": ("Kciuk w dol", "Glosnosc -"),
    "Piesc": ("Piesc", "Pauza / wznow"),
    "OK Sign": ("OK", "Zrzut ekranu"),
    "Otwarta dlon": ("Otwarta dlon", "Nastepny utwor"),
}

NAZWY_PALCOW = ["Kciuk", "Wskaz.", "Srodk.", "Serd.", "Maly"]

ZIELONY = (0, 220, 0)
SZARY = (140, 140, 140)
CZERWONY = (0, 0, 230)
BIALY = (255, 255, 255)
ZOLTY = (0, 255, 255)
CZARNY = (0, 0, 0)

FOLDER = os.path.dirname(os.path.abspath(__file__))


def ramka(frame, x0, y0, x1, y1):
    cv2.rectangle(frame, (x0, y0), (x1, y1), CZARNY, -1)
    cv2.rectangle(frame, (x0, y0), (x1, y1), BIALY, 2)


def narysuj_panel(frame, fps, gest, reka, palce, bufor):
    ramka(frame, 10, 10, 470, 255)
    cv2.putText(frame, "Etap 4: rozpoznawanie gestow", (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, BIALY, 2)
    cv2.putText(frame, f"FPS: {fps}", (370, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                ZIELONY if fps >= 20 else CZERWONY, 2)

    # Rozpoznany gest i akcja
    if gest in GESTY:
        opis, akcja = GESTY[gest]
        cv2.putText(frame, opis, (20, 88), cv2.FONT_HERSHEY_SIMPLEX, 1.1, ZIELONY, 3)
        cv2.putText(frame, f"Akcja: {akcja}", (20, 118), cv2.FONT_HERSHEY_SIMPLEX, 0.6, ZOLTY, 1)
    else:
        cv2.putText(frame, "Brak gestu", (20, 88), cv2.FONT_HERSHEY_SIMPLEX, 1.1, SZARY, 3)
        tekst = "Brak dloni w kadrze" if reka is None else "Gest nierozpoznany"
        cv2.putText(frame, tekst, (20, 118), cv2.FONT_HERSHEY_SIMPLEX, 0.6, SZARY, 1)

    if reka is not None:
        cv2.putText(frame, "Reka: " + ("prawa" if reka == "Right" else "lewa"), (330, 118),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, ZOLTY, 1)

    # Stan palców
    for i, nazwa in enumerate(NAZWY_PALCOW):
        up = palce is not None and palce[i]
        bx = 20 + i * 88
        cv2.rectangle(frame, (bx, 135), (bx + 80, 170), ZIELONY if up else (50, 50, 50), -1)
        cv2.rectangle(frame, (bx, 135), (bx + 80, 170), BIALY, 1)
        cv2.putText(frame, nazwa, (bx + 8, 158), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                    CZARNY if up else BIALY, 1)

    # Bufor stabilizujący - surowe wyniki z ostatnich klatek
    cv2.putText(frame, "Bufor (5 ostatnich klatek, prog 60%):", (20, 195),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, BIALY, 1)
    for i in range(5):
        bx = 20 + i * 88
        g = bufor[i] if i < len(bufor) else None
        zgodny = g is not None and g == gest and g in GESTY
        cv2.rectangle(frame, (bx, 205), (bx + 80, 240), (0, 90, 0) if zgodny else (50, 50, 50), -1)
        cv2.rectangle(frame, (bx, 205), (bx + 80, 240), BIALY, 1)
        etykieta = GESTY[g][0] if g in GESTY else "-"
        cv2.putText(frame, etykieta[:12], (bx + 4, 228), cv2.FONT_HERSHEY_SIMPLEX, 0.36, BIALY, 1)


def narysuj_legende(frame, gest):
    w = frame.shape[1]
    x0 = w - 330
    ramka(frame, x0, 10, w - 10, 300)
    cv2.putText(frame, "Gesty:", (x0 + 10, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.6, BIALY, 2)
    for i, (nazwa, (opis, akcja)) in enumerate(GESTY.items()):
        y = 68 + i * 29
        aktywny = nazwa == gest
        if aktywny:
            cv2.rectangle(frame, (x0 + 5, y - 20), (w - 15, y + 8), (0, 90, 0), -1)
        cv2.putText(frame, f"{opis} -> {akcja}", (x0 + 12, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    ZIELONY if aktywny else BIALY, 1)


def zapisz_zrzut(frame):
    folder = os.path.join(FOLDER, "zrzuty")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, time.strftime("gesty_%Y%m%d_%H%M%S.png"))
    cv2.imwrite(path, frame)
    print(f"Zapisano zrzut: {path}")


def main():
    cap = cv2.VideoCapture(KAMERA)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)
    if not cap.isOpened():
        print(f"Nie udało się otworzyć kamery nr {KAMERA}. Zmień KAMERA na początku pliku.")
        return

    detector = HandDetector(swap_handedness=ZAMIEN_REKI)
    recognizer = GestureRecognizer()

    fps, licznik, t_fps = 0, 0, time.time()
    print("Demo gestów uruchomione. S - zrzut, Q - wyjście.")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Błąd odczytu z kamery")
            break

        frame = cv2.flip(frame, 1)
        frame, hands_data = detector.find_hands(frame)

        gest, reka, palce = "Brak gestu", None, None
        if hands_data:
            landmarks = hands_data[0]['landmarks']
            reka = hands_data[0]['hand_type']
            gest = recognizer.recognize_gesture(landmarks, reka)
            skala = recognizer._calculate_hand_scale(landmarks)
            palce = recognizer._get_fingers_status(landmarks, reka, skala)

        licznik += 1
        if time.time() - t_fps >= 1:
            fps, licznik, t_fps = licznik, 0, time.time()

        narysuj_panel(frame, fps, gest, reka, palce, recognizer.gesture_buffer)
        narysuj_legende(frame, gest)
        h = frame.shape[0]
        cv2.putText(frame, "S - zrzut | Q - wyjscie   (akcje systemowe wylaczone - etap 5)",
                    (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, BIALY, 1)
        cv2.imshow("Demo rozpoznawania gestow - KM3", frame)

        klawisz = cv2.waitKey(1) & 0xFF
        if klawisz in (ord('q'), ord('Q')):
            break
        if klawisz in (ord('s'), ord('S')):
            zapisz_zrzut(frame)

    detector.close()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
