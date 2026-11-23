"""
Demo stanu palców - etap 4, tydzień 1 (20.11 - 26.11)
System rozpoznawania gestów dłoni w czasie rzeczywistym

Wersja dla: Python 3.14, MediaPipe 1.2.0

Łączy moduł detekcji (hand_detector.py) z modułem klasyfikacji
(gesture_recognizer.py) i pokazuje na żywo wielkości, na podstawie których
rozpoznawane są gesty:
  - stan każdego z 5 palców (wyprostowany / zgięty),
  - liczbę wyprostowanych palców,
  - stopień otwarcia dłoni na tle progów pięści (0.35) i otwartej dłoni (0.5),
  - skalę dłoni w pikselach (podstawa dynamicznych progów),
  - odległość kciuk - palec wskazujący względem skali (próg gestu OK: 0.4).

Moduł gesture_recognizer.py jest używany bez żadnych zmian.

Klawisze:
  R - start / stop zapisu pomiarów do pliku CSV (folder pomiary/)
  S - zapisz zrzut klatki (folder zrzuty/)
  Q - wyjście

Uruchomienie:  python demo_palcow.py
"""

import csv
import os
import time

import cv2

from hand_detector import HandDetector
from gesture_recognizer import GestureRecognizer

# Ustaw na True, jeśli w demo_detekcji.py prawa ręka była opisywana jako lewa
ZAMIEN_REKI = False

# Progi z gesture_recognizer.py (do wizualizacji)
PROG_PIESC = 0.35
PROG_OTWARTA = 0.5
PROG_OK = 0.4

NAZWY_PALCOW = ["Kciuk", "Wskaz.", "Srodk.", "Serd.", "Maly"]
TIP_IDS = [4, 8, 12, 16, 20]

ZIELONY = (0, 220, 0)
SZARY = (140, 140, 140)
CZERWONY = (0, 0, 230)
BIALY = (255, 255, 255)
ZOLTY = (0, 255, 255)

FOLDER = os.path.dirname(os.path.abspath(__file__))


def analizuj(recognizer, landmarks, hand_type):
    """
    Wylicza wielkości używane przez GestureRecognizer do klasyfikacji gestu.
    Korzysta wprost z metod klasy GestureRecognizer.
    """
    skala = recognizer._calculate_hand_scale(landmarks)
    palce = recognizer._get_fingers_status(landmarks, hand_type, skala)
    return {
        'reka': hand_type,
        'palce': palce,
        'liczba_palcow': recognizer._count_fingers_up(landmarks, hand_type, skala),
        'otwarcie': recognizer._calculate_hand_openness(landmarks, skala),
        'skala': skala,
        'kciuk_wskazujacy': recognizer._calculate_distance(landmarks[4], landmarks[8]) / skala,
    }


def narysuj_czubki(frame, landmarks, palce):
    """Zaznacza czubki palców: zielony - wyprostowany, czerwony - zgięty."""
    for tip_id, up in zip(TIP_IDS, palce):
        lm = landmarks[tip_id]
        cv2.circle(frame, (lm['x'], lm['y']), 11, ZIELONY if up else CZERWONY, -1)
        cv2.circle(frame, (lm['x'], lm['y']), 11, BIALY, 2)


def narysuj_pasek(frame, x, y, w, wartosc, progi):
    """Pasek 0-1 z zaznaczonymi progami."""
    h = 14
    cv2.rectangle(frame, (x, y), (x + w, y + h), (60, 60, 60), -1)
    fill = int(min(max(wartosc, 0.0), 1.0) * w)
    cv2.rectangle(frame, (x, y), (x + fill, y + h), ZOLTY, -1)
    for prog, opis in progi:
        px = x + int(prog * w)
        cv2.line(frame, (px, y - 4), (px, y + h + 4), BIALY, 2)
        cv2.putText(frame, opis, (px - 14, y + h + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.4, BIALY, 1)
    cv2.rectangle(frame, (x, y), (x + w, y + h), BIALY, 1)


def narysuj_panel(frame, fps, a, zapis):
    x0, y0, x1, y1 = 10, 10, 470, 345
    cv2.rectangle(frame, (x0, y0), (x1, y1), (0, 0, 0), -1)
    cv2.rectangle(frame, (x0, y0), (x1, y1), BIALY, 2)
    cv2.putText(frame, "Etap 4: stan palcow", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, BIALY, 2)

    kolor_fps = ZIELONY if fps >= 20 else CZERWONY
    cv2.putText(frame, f"FPS: {fps}", (330, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.6, kolor_fps, 2)

    if a is None:
        cv2.putText(frame, "Brak dloni w kadrze", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.6, SZARY, 1)
    else:
        reka = "prawa" if a['reka'] == "Right" else "lewa"
        cv2.putText(frame, f"Reka: {reka}", (20, 72), cv2.FONT_HERSHEY_SIMPLEX, 0.55, ZOLTY, 1)

        # 5 pól - stan palców
        for i, (nazwa, up) in enumerate(zip(NAZWY_PALCOW, a['palce'])):
            bx = 20 + i * 88
            cv2.rectangle(frame, (bx, 85), (bx + 80, 125), ZIELONY if up else (50, 50, 50), -1)
            cv2.rectangle(frame, (bx, 85), (bx + 80, 125), BIALY, 1)
            cv2.putText(frame, nazwa, (bx + 6, 105), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                        (0, 0, 0) if up else BIALY, 1)
            cv2.putText(frame, "1" if up else "0", (bx + 34, 121), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                        (0, 0, 0) if up else BIALY, 1)

        cv2.putText(frame, f"Wyprostowane palce: {a['liczba_palcow']}/5", (20, 152),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, BIALY, 1)

        cv2.putText(frame, f"Otwarcie dloni: {a['otwarcie']:.2f}", (20, 182),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, BIALY, 1)
        narysuj_pasek(frame, 20, 192, 430, a['otwarcie'],
                      [(PROG_PIESC, "piesc"), (PROG_OTWARTA, "otwarta")])

        cv2.putText(frame, f"Kciuk-wskazujacy: {a['kciuk_wskazujacy']:.2f} skali", (20, 248),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, BIALY, 1)
        narysuj_pasek(frame, 20, 258, 430, a['kciuk_wskazujacy'] / 2, [(PROG_OK / 2, "OK")])

        cv2.putText(frame, f"Skala dloni: {a['skala']:.0f} px", (20, 315),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, BIALY, 1)

    if zapis:
        cv2.circle(frame, (440, 315), 8, CZERWONY, -1)
        cv2.putText(frame, "REC", (395, 320), cv2.FONT_HERSHEY_SIMPLEX, 0.5, CZERWONY, 2)

    h = frame.shape[0]
    cv2.putText(frame, "R - zapis pomiarow | S - zrzut | Q - wyjscie", (10, h - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, BIALY, 1)


class ZapisPomiarow:
    """Zapis pomiarów klatka po klatce do pliku CSV."""

    KOLUMNY = ["czas_s", "reka", "kciuk", "wskazujacy", "srodkowy", "serdeczny", "maly",
               "liczba_palcow", "otwarcie", "skala_px", "kciuk_wskazujacy", "fps"]

    def __init__(self):
        self.plik = None
        self.writer = None
        self.start = 0.0

    @property
    def aktywny(self):
        return self.plik is not None

    def przelacz(self):
        if self.aktywny:
            self.plik.close()
            print(f"Zapis zakończony: {self.sciezka}")
            self.plik = self.writer = None
            return
        folder = os.path.join(FOLDER, "pomiary")
        os.makedirs(folder, exist_ok=True)
        self.sciezka = os.path.join(folder, time.strftime("pomiary_%Y%m%d_%H%M%S.csv"))
        self.plik = open(self.sciezka, "w", newline="", encoding="utf-8")
        self.writer = csv.writer(self.plik, delimiter=";")
        self.writer.writerow(self.KOLUMNY)
        self.start = time.time()
        print(f"Zapis pomiarów: {self.sciezka}")

    def zapisz(self, a, fps):
        if not self.aktywny or a is None:
            return
        self.writer.writerow([
            f"{time.time() - self.start:.3f}", a['reka'], *[int(p) for p in a['palce']],
            a['liczba_palcow'], f"{a['otwarcie']:.3f}", f"{a['skala']:.1f}",
            f"{a['kciuk_wskazujacy']:.3f}", fps,
        ])

    def zamknij(self):
        if self.aktywny:
            self.przelacz()


def zapisz_zrzut(frame):
    folder = os.path.join(FOLDER, "zrzuty")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, time.strftime("palce_%Y%m%d_%H%M%S.png"))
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
    recognizer = GestureRecognizer()
    zapis = ZapisPomiarow()

    fps, licznik, t_fps = 0, 0, time.time()
    print("Demo uruchomione. R - zapis pomiarów, S - zrzut, Q - wyjście.")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Błąd odczytu z kamery")
            break

        #frame = cv2.flip(frame, 1)
        frame, hands_data = detector.find_hands(frame)

        a = None
        if hands_data:
            hand = hands_data[0]
            a = analizuj(recognizer, hand['landmarks'], hand['hand_type'])
            narysuj_czubki(frame, hand['landmarks'], a['palce'])

        licznik += 1
        if time.time() - t_fps >= 1:
            fps, licznik, t_fps = licznik, 0, time.time()

        zapis.zapisz(a, fps)
        narysuj_panel(frame, fps, a, zapis.aktywny)
        cv2.imshow("Demo stanu palcow - etap 4", frame)

        klawisz = cv2.waitKey(1) & 0xFF
        if klawisz in (ord('q'), ord('Q')):
            break
        if klawisz in (ord('r'), ord('R')):
            zapis.przelacz()
        if klawisz in (ord('s'), ord('S')):
            zapisz_zrzut(frame)

    zapis.zamknij()
    detector.close()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
