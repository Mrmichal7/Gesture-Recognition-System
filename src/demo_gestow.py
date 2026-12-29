"""
Demo rozpoznawania gestów - etap 4, kamień milowy KM3
System rozpoznawania gestów dłoni w czasie rzeczywistym

Wersja dla: Python 3.14, MediaPipe 1.2.0

Łączy detekcję dłoni (hand_detector.py), klasyfikację gestów statycznych
(gesture_recognizer.py) i gesty rozszerzone (dynamic_gestures.py).
Pokazuje na żywo:
  - nazwę rozpoznanego gestu i przypisaną do niego akcję,
  - stan 5 palców i zawartość bufora stabilizującego,
  - tryb myszy: strefę aktywną kadru i wygładzony kursor na podglądzie ekranu,
  - szczypnięcie (kliknięcie / przeciąganie) i przesunięcie dłoni (slajdy),
  - legendę wszystkich gestów z zaznaczonym aktualnym.

Akcje systemowe NIE są wykonywane - to etap 5 i 6.

Klawisze:
  D - włącz / wyłącz diagnostykę przesunięcia (ślad ruchu, wartości, powód)
  S - zapisz zrzut klatki (folder zrzuty/)
  Q - wyjście

Uruchomienie:  python -m src.demo_gestow
"""

import os
import sys
import time
from collections import deque

import cv2

# Uruchomienie pliku bezpośrednio (np. przyciskiem Run w VS Code): dodaj katalog repozytorium do ścieżki
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.hand_detector import HandDetector, zrodlo_kamery
from src.gesture_recognizer import GestureRecognizer
from src.dynamic_gestures import MouseMode, SwipeDetector

# Numer kamery: 0 - wbudowana; kamera z telefonu (DroidCam, Iriun, Połącz z telefonem)
# ma zwykle numer 1 lub 2
KAMERA = 0

# Ustaw na True, jeśli w demo_detekcji.py prawa ręka była opisywana jako lewa
ZAMIEN_REKI = False

# Minimalna pewność detekcji i śledzenia dłoni (0-1). Przy szybkim ruchu obraz
# się rozmywa i przy wysokim progu dłoń jest gubiona. Jeśli diagnostyka pokazuje
# dużo utraconych klatek podczas przesunięcia, zmniejsz do 0.5.
PEWNOSC = 0.8

# Gesty statyczne (nazwy z GestureRecognizer) -> (opis, akcja)
GESTY = {
    "Jeden palec": ("1 palec", "Kursor myszy"),
    "Victory": ("Victory", "Przewin w gore"),
    "Trzy palce": ("3 palce", "Przewin w dol"),
    "Kciuk w gore": ("Kciuk w gore", "Glosnosc +"),
    "Kciuk w dol": ("Kciuk w dol", "Glosnosc -"),
    "Piesc": ("Piesc", "Pauza / wznow"),
    "OK Sign": ("OK", "Zrzut ekranu"),
    "Otwarta dlon": ("Otwarta dlon", "Brak (neutralny)"),
}

# Gesty rozszerzone (dynamic_gestures.py) -> (opis, akcja)
NOWE_GESTY = {
    "Klikniecie": ("Szczypniecie", "Klikniecie"),
    "Przeciaganie": ("Przytrzymanie", "Przeciaganie"),
    "Przesuniecie w prawo": ("Przesun w prawo", "Nastepny slajd"),
    "Przesuniecie w lewo": ("Przesun w lewo", "Poprzedni slajd"),
}

WSZYSTKIE = {**GESTY, **NOWE_GESTY}

# Gesty jednorazowe - wstrzymywane przy szybkim ruchu dłoni
JEDNORAZOWE = {"Piesc", "OK Sign"}

CZAS_WYSWIETLANIA_S = 0.8   # jak długo pokazywać przesunięcie na ekranie

NAZWY_PALCOW = ["Kciuk", "Wskaz.", "Srodk.", "Serd.", "Maly"]

ZIELONY = (0, 220, 0)
SZARY = (140, 140, 140)
CZERWONY = (0, 0, 230)
POMARANCZOWY = (0, 140, 255)
BIALY = (255, 255, 255)
ZOLTY = (0, 255, 255)
CZARNY = (0, 0, 0)

# Katalog główny repozytorium
FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ramka(frame, x0, y0, x1, y1):
    cv2.rectangle(frame, (x0, y0), (x1, y1), CZARNY, -1)
    cv2.rectangle(frame, (x0, y0), (x1, y1), BIALY, 2)


def narysuj_panel(frame, fps, wyswietlany, reka, palce, bufor, gest, tryb_myszy, wstrzymany):
    ramka(frame, 10, 10, 470, 255)
    cv2.putText(frame, "Etap 4: rozpoznawanie gestow", (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, BIALY, 2)
    cv2.putText(frame, f"FPS: {fps}", (370, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                ZIELONY if fps >= 20 else CZERWONY, 2)

    # Rozpoznany gest i akcja
    if wyswietlany in WSZYSTKIE:
        opis, akcja = WSZYSTKIE[wyswietlany]
        kolor = POMARANCZOWY if wyswietlany in NOWE_GESTY else ZIELONY
        if wstrzymany:
            kolor = SZARY
        cv2.putText(frame, opis, (20, 88), cv2.FONT_HERSHEY_SIMPLEX, 1.1, kolor, 3)
        tekst = "Wstrzymany - szybki ruch dloni" if wstrzymany else f"Akcja: {akcja}"
        cv2.putText(frame, tekst, (20, 118), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    SZARY if wstrzymany else ZOLTY, 1)
    else:
        cv2.putText(frame, "Brak gestu", (20, 88), cv2.FONT_HERSHEY_SIMPLEX, 1.1, SZARY, 3)
        tekst = "Brak dloni w kadrze" if reka is None else "Gest nierozpoznany"
        cv2.putText(frame, tekst, (20, 118), cv2.FONT_HERSHEY_SIMPLEX, 0.6, SZARY, 1)

    if reka is not None:
        cv2.putText(frame, "Reka: " + ("prawa" if reka == "Right" else "lewa"), (330, 118),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, ZOLTY, 1)
    if tryb_myszy:
        cv2.putText(frame, "TRYB MYSZY", (330, 88), cv2.FONT_HERSHEY_SIMPLEX, 0.55, POMARANCZOWY, 2)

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


def narysuj_legende(frame, wyswietlany):
    w = frame.shape[1]
    x0 = w - 340
    ramka(frame, x0, 10, w - 10, 440)
    cv2.putText(frame, "Gesty:", (x0 + 10, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.6, BIALY, 2)

    def wiersz(y, nazwa, opis, akcja, kolor_aktywny):
        if nazwa == wyswietlany:
            cv2.rectangle(frame, (x0 + 5, y - 20), (w - 15, y + 8), (0, 90, 0), -1)
        cv2.putText(frame, f"{opis} -> {akcja}", (x0 + 12, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    kolor_aktywny if nazwa == wyswietlany else BIALY, 1)

    for i, (nazwa, (opis, akcja)) in enumerate(GESTY.items()):
        wiersz(68 + i * 29, nazwa, opis, akcja, ZIELONY)

    y0 = 68 + len(GESTY) * 29 + 10
    cv2.line(frame, (x0 + 10, y0 - 18), (w - 20, y0 - 18), SZARY, 1)
    cv2.putText(frame, "Nowe gesty (etap 5-6):", (x0 + 10, y0), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                POMARANCZOWY, 1)
    for i, (nazwa, (opis, akcja)) in enumerate(NOWE_GESTY.items()):
        wiersz(y0 + 29 + i * 29, nazwa, opis, akcja, POMARANCZOWY)


def narysuj_mysz(frame, mysz, t):
    """Strefa aktywna na obrazie z kamery i podgląd kursora na miniaturze ekranu."""
    h, w = frame.shape[:2]

    # Strefa aktywna kadru
    sx0, sy0, sx1, sy1 = MouseMode.STREFA
    cv2.rectangle(frame, (int(sx0 * w), int(sy0 * h)), (int(sx1 * w), int(sy1 * h)),
                  POMARANCZOWY, 2)
    cv2.putText(frame, "Strefa aktywna", (int(sx0 * w) + 6, int(sy1 * h) - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, POMARANCZOWY, 1)
    if mysz.punkt_kadru:
        px, py = int(mysz.punkt_kadru[0] * w), int(mysz.punkt_kadru[1] * h)
        kolor = CZERWONY if mysz.szczypniecie else (ZOLTY if mysz.zakotwiczony() else POMARANCZOWY)
        cv2.circle(frame, (px, py), 9, kolor, -1)
        cv2.circle(frame, (px, py), 9, BIALY, 2)

    # Miniatura ekranu z wygładzonym kursorem
    mw, mh = 320, 180
    mx0, my0 = w - mw - 20, h - mh - 50
    ramka(frame, mx0 - 10, my0 - 32, mx0 + mw + 10, my0 + mh + 10)
    naglowek = "Podglad ekranu"
    if mysz.odleglosc is not None:
        naglowek += f" | szczypniecie {mysz.odleglosc:.2f} (<{MouseMode.PROG_SZCZYPNIECIA:.2f})"
    cv2.putText(frame, naglowek, (mx0, my0 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, BIALY, 1)
    cv2.rectangle(frame, (mx0, my0), (mx0 + mw, my0 + mh), (70, 70, 70), -1)
    if mysz.kursor:
        kx, ky = mx0 + int(mysz.kursor[0] * mw), my0 + int(mysz.kursor[1] * mh)
        if mysz.przeciaganie(t):
            kolor, opis = POMARANCZOWY, "przeciaganie"
        elif mysz.szczypniecie:
            kolor, opis = CZERWONY, "klik"
        else:
            kolor, opis = ZIELONY, ""
        cv2.circle(frame, (kx, ky), 8, kolor, -1)
        cv2.circle(frame, (kx, ky), 8, BIALY, 1)
        if opis:
            cv2.putText(frame, opis, (kx + 12, ky + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.45, BIALY, 1)


def narysuj_przesuniecie(frame, kierunek):
    """Duża strzałka przy rozpoznanym przesunięciu dłoni."""
    h, w = frame.shape[:2]
    cy = h // 2
    if kierunek == "Przesuniecie w prawo":
        start, koniec, tekst = (w // 2 - 160, cy), (w // 2 + 160, cy), "NASTEPNY SLAJD"
    else:
        start, koniec, tekst = (w // 2 + 160, cy), (w // 2 - 160, cy), "POPRZEDNI SLAJD"
    cv2.arrowedLine(frame, start, koniec, POMARANCZOWY, 14, tipLength=0.25)
    (tw, _), _ = cv2.getTextSize(tekst, cv2.FONT_HERSHEY_SIMPLEX, 1.1, 3)
    cv2.putText(frame, tekst, (w // 2 - tw // 2, cy + 130), cv2.FONT_HERSHEY_SIMPLEX, 1.1,
                POMARANCZOWY, 3)


def narysuj_diagnostyke(frame, przesuniecie, utracone, aktywna):
    """Ślad ruchu nadgarstka i wartości używane do rozpoznania przesunięcia."""
    h, w = frame.shape[:2]
    if not aktywna:
        return

    d = przesuniecie.diagnostyka
    x0, y0 = 10, h - 175
    ramka(frame, x0, y0, x0 + 560, h - 40)
    cv2.putText(frame, "Diagnostyka przesuniecia (D - ukryj)", (x0 + 10, y0 + 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, BIALY, 1)
    if d:
        sw = przesuniecie
        ok_dx = abs(d['dx']) >= sw.MIN_DYSTANS
        cv2.putText(frame, f"Ruch poziomy: {abs(d['dx']):.2f} (wymagane {sw.MIN_DYSTANS} w "
                    f"{sw.OKNO_S} s)", (x0 + 10, y0 + 47), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    ZIELONY if ok_dx else BIALY, 1)
        cv2.putText(frame, f"Dlon otwarta: {d['otwarta']:.0%} klatek (wymagane "
                    f"{sw.MIN_UDZIAL_OTWARTEJ:.0%})   Predkosc: {d['predkosc']:.2f}/s",
                    (x0 + 10, y0 + 70), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    ZIELONY if d['otwarta'] >= sw.MIN_UDZIAL_OTWARTEJ else CZERWONY, 1)
    n = len(utracone)
    cv2.putText(frame, f"Utracone klatki (ostatnie 2 s): {n}", (x0 + 10, y0 + 93),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, CZERWONY if n > 5 else BIALY, 1)
    if przesuniecie.nieudana:
        dx, powod = przesuniecie.nieudana
        cv2.putText(frame, f"Ostatnia proba ({dx:+.2f}): {powod}", (x0 + 10, y0 + 118),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, POMARANCZOWY, 1)

    # Granice stref przesunięcia (przerywane linie)
    m = SwipeDetector.STREFA_SRODKA
    for x in (0.5 - m, 0.5 + m):
        px = int(x * w)
        for y in range(270, h - 190, 24):
            cv2.line(frame, (px, y), (px, y + 12), POMARANCZOWY, 2)

    # Ślad nadgarstka z ostatnich OKNO_S sekund (na wierzchu panelu)
    punkty = [(int(px * w), int(py * h)) for _, px, py, _ in przesuniecie.historia]
    for i in range(1, len(punkty)):
        cv2.line(frame, punkty[i - 1], punkty[i], ZOLTY, 3)
    for (_, _, _, otwarta), p in zip(przesuniecie.historia, punkty):
        cv2.circle(frame, p, 6, ZIELONY if otwarta else CZERWONY, -1)
        cv2.circle(frame, p, 6, CZARNY, 1)


def zapisz_zrzut(frame):
    folder = os.path.join(FOLDER, "zrzuty")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, time.strftime("gesty_%Y%m%d_%H%M%S.png"))
    cv2.imwrite(path, frame)
    print(f"Zapisano zrzut: {path}")


def analizuj_klatke(recognizer, mysz, przesuniecie, hands_data, t, stan):
    """
    Przetwarza jedną klatkę: gest statyczny, tryb myszy, przesunięcie.
    stan: słownik z polami 'przesuniecie' i 'przesuniecie_do' (pamięć między klatkami).
    Zwraca słownik z danymi do wyświetlenia.
    """
    wynik = {'gest': "Brak gestu", 'reka': None, 'palce': None,
             'wyswietlany': "Brak gestu", 'wstrzymany': False}

    if not hands_data:
        mysz.reset()
        # Historia przesunięcia NIE jest zerowana - przy szybkim ruchu dłoń bywa
        # gubiona na kilka klatek; stare punkty usuwa sam detektor (po czasie)
        stan.setdefault('utracone', deque()).append(t)
        przesuniecie.brak_dloni(t)
        # Dłoń zniknęła z kadru - bufor nie może pamiętać gestu sprzed jej zniknięcia
        recognizer.gesture_buffer.clear()
        recognizer.previous_gesture = "Brak gestu"
    else:
        landmarks = hands_data[0]['landmarks']
        reka = hands_data[0]['hand_type']
        gest = recognizer.recognize_gesture(landmarks, reka)
        skala = recognizer._calculate_hand_scale(landmarks)
        palce = recognizer._get_fingers_status(landmarks, reka, skala)
        wynik.update(gest=gest, reka=reka, palce=palce, wyswietlany=gest)

        mysz.update(landmarks, gest, palce, skala, t)
        if not mysz.aktywny:
            kierunek = przesuniecie.update(landmarks, palce, t)
            if kierunek:
                stan['przesuniecie'] = kierunek
                stan['przesuniecie_do'] = t + CZAS_WYSWIETLANIA_S

        if mysz.przeciaganie(t):
            wynik['wyswietlany'] = "Przeciaganie"
        elif mysz.szczypniecie:
            wynik['wyswietlany'] = "Klikniecie"
        elif mysz.aktywny:
            wynik['wyswietlany'] = "Jeden palec"
        elif gest in JEDNORAZOWE and przesuniecie.szybki_ruch():
            wynik['wstrzymany'] = True

    utracone = stan.setdefault('utracone', deque())
    while utracone and t - utracone[0] > 2.0:
        utracone.popleft()

    if stan.get('przesuniecie') and t < stan.get('przesuniecie_do', 0):
        wynik['wyswietlany'] = stan['przesuniecie']
        wynik['wstrzymany'] = False
    else:
        stan['przesuniecie'] = None
    return wynik


def main():
    kamera = zrodlo_kamery(KAMERA)
    print(f"Kamera: {kamera}  (inna: --kamera N, lista kamer: python -m src.kamery)")
    cap = cv2.VideoCapture(kamera)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)
    if not cap.isOpened():
        print(f"Nie udało się otworzyć kamery: {kamera}. Podaj inną, np.: --kamera 1")
        return

    detector = HandDetector(detection_confidence=PEWNOSC, tracking_confidence=PEWNOSC,
                            swap_handedness=ZAMIEN_REKI)
    recognizer = GestureRecognizer()
    mysz = MouseMode()
    przesuniecie = SwipeDetector()
    stan = {}
    diagnostyka = True
    ostatnia_nieudana = None

    fps, licznik, t_fps = 0, 0, time.time()
    print("Demo gestów uruchomione. D - diagnostyka, S - zrzut, Q - wyjście.")

    bledy = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            # Kamera z telefonu potrzebuje chwili na start i czasem gubi klatki
            bledy += 1
            if bledy > 100:
                print("Błąd odczytu z kamery: brak obrazu przez ok. 5 s")
                break
            time.sleep(0.05)
            continue
        bledy = 0

        frame = cv2.flip(frame, 1)
        frame, hands_data = detector.find_hands(frame)
        t = time.monotonic()

        w = analizuj_klatke(recognizer, mysz, przesuniecie, hands_data, t, stan)

        if w['wyswietlany'] in ("Przesuniecie w prawo", "Przesuniecie w lewo") \
                and stan.get('wypisane') != stan.get('przesuniecie_do'):
            stan['wypisane'] = stan.get('przesuniecie_do')
            print(f"Rozpoznano: {w['wyswietlany']}")
        if przesuniecie.nieudana is not ostatnia_nieudana:
            ostatnia_nieudana = przesuniecie.nieudana
            print(f"Nieudane przesuniecie ({ostatnia_nieudana[0]:+.2f}): {ostatnia_nieudana[1]}")

        licznik += 1
        if time.time() - t_fps >= 1:
            fps, licznik, t_fps = licznik, 0, time.time()

        if mysz.aktywny:
            narysuj_mysz(frame, mysz, t)
        else:
            narysuj_diagnostyke(frame, przesuniecie, stan['utracone'], diagnostyka)
        if w['wyswietlany'] in ("Przesuniecie w prawo", "Przesuniecie w lewo"):
            narysuj_przesuniecie(frame, w['wyswietlany'])
        narysuj_panel(frame, fps, w['wyswietlany'], w['reka'], w['palce'],
                      recognizer.gesture_buffer, w['gest'], mysz.aktywny, w['wstrzymany'])
        narysuj_legende(frame, w['wyswietlany'])
        h = frame.shape[0]
        cv2.putText(frame, "D - diagnostyka | S - zrzut | Q - wyjscie   (akcje systemowe wylaczone)",
                    (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, BIALY, 1)
        cv2.imshow("Demo rozpoznawania gestow - KM3", frame)

        klawisz = cv2.waitKey(1) & 0xFF
        if klawisz in (ord('q'), ord('Q')):
            break
        if klawisz in (ord('s'), ord('S')):
            zapisz_zrzut(frame)
        if klawisz in (ord('d'), ord('D')):
            diagnostyka = not diagnostyka

    detector.close()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
