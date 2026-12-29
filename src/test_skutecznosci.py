"""
Test skuteczności rozpoznawania gestów - etap 4, kamień milowy KM3
System rozpoznawania gestów dłoni w czasie rzeczywistym

Wersja dla: Python 3.14, MediaPipe 1.2.0

Przebieg testu:
  1. Skrypt kolejno prosi o pokazanie każdego z 8 gestów.
  2. Po naciśnięciu SPACJI odlicza 3 s (czas na ułożenie dłoni),
     a następnie rejestruje zadaną liczbę klatek z wykrytą dłonią.
  3. Dla każdej klatki zapisywany jest gest oczekiwany i rozpoznany.
  4. Na koniec wyliczane są: skuteczność każdego gestu, precyzja, F1,
     dokładność ogólna oraz macierz pomyłek.

Wyniki zapisywane są w folderze results/webcam/:
  test_<data>_klatki.csv        - wynik każdej klatki
  test_<data>_podsumowanie.csv  - skuteczność, precyzja i F1 dla każdego gestu
  test_<data>_macierz.csv       - macierz pomyłek

Klawisze:
  SPACJA - start pomiaru bieżącego gestu / przejście dalej
  R      - powtórz pomiar bieżącego gestu
  N      - pomiń bieżący gest
  Q      - zakończ test i zapisz wyniki

Uruchomienie:  python -m src.test_skutecznosci
               python -m src.test_skutecznosci --klatki 200
"""

import argparse
import csv
import os
import sys
import time

import cv2

# Uruchomienie pliku bezpośrednio (np. przyciskiem Run w VS Code): dodaj katalog repozytorium do ścieżki
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.hand_detector import HandDetector
from src.gesture_recognizer import GestureRecognizer

# Numer kamery: 0 - wbudowana; kamera z telefonu (DroidCam, Iriun, Połącz z telefonem)
# ma zwykle numer 1 lub 2
KAMERA = 0

# Ustaw na True, jeśli w demo_detekcji.py prawa ręka była opisywana jako lewa
ZAMIEN_REKI = False

# Nazwy gestów dokładnie tak, jak zwraca je GestureRecognizer
GESTY = ["Jeden palec", "Victory", "Trzy palce", "Kciuk w gore",
         "Kciuk w dol", "Piesc", "OK Sign", "Otwarta dlon"]
BRAK = "Brak gestu"

ODLICZANIE_S = 3.0

# Katalog główny repozytorium
FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ZIELONY = (0, 220, 0)
SZARY = (140, 140, 140)
CZERWONY = (0, 0, 230)
BIALY = (255, 255, 255)
ZOLTY = (0, 255, 255)
CZARNY = (0, 0, 0)


# ---------------------------------------------------------------------------
# Obliczenia
# ---------------------------------------------------------------------------

def macierz_pomylek(klatki):
    """
    klatki: lista słowników z kluczami 'oczekiwany' i 'rozpoznany'.
    Zwraca słownik macierz[oczekiwany][rozpoznany] = liczba klatek.
    Kolumny obejmują 8 gestów oraz "Brak gestu".
    """
    kolumny = GESTY + [BRAK]
    macierz = {g: {k: 0 for k in kolumny} for g in GESTY}
    for k in klatki:
        rozpoznany = k['rozpoznany'] if k['rozpoznany'] in kolumny else BRAK
        macierz[k['oczekiwany']][rozpoznany] += 1
    return macierz


def oblicz_metryki(klatki):
    """
    Skuteczność (czułość) - jaki odsetek klatek z danym gestem rozpoznano poprawnie.
    Precyzja - jaki odsetek klatek rozpoznanych jako dany gest był tym gestem.
    F1 - średnia harmoniczna skuteczności i precyzji.
    Liczone tylko dla gestów, które zostały przetestowane.
    """
    macierz = macierz_pomylek(klatki)
    testowane = [g for g in GESTY if sum(macierz[g].values()) > 0]

    metryki = []
    for g in testowane:
        tp = macierz[g][g]
        wszystkie = sum(macierz[g].values())
        rozpoznane_jako_g = sum(macierz[o][g] for o in testowane)
        skutecznosc = tp / wszystkie if wszystkie else 0.0
        precyzja = tp / rozpoznane_jako_g if rozpoznane_jako_g else 0.0
        f1 = (2 * precyzja * skutecznosc / (precyzja + skutecznosc)
              if precyzja + skutecznosc else 0.0)
        najczestsza_pomylka = max(
            ((k, n) for k, n in macierz[g].items() if k != g and n > 0),
            key=lambda kn: kn[1], default=("-", 0))
        metryki.append({
            'gest': g, 'klatki': wszystkie, 'poprawne': tp,
            'skutecznosc': skutecznosc, 'precyzja': precyzja, 'f1': f1,
            'pomylka': najczestsza_pomylka[0], 'pomylka_n': najczestsza_pomylka[1],
        })

    poprawne = sum(m['poprawne'] for m in metryki)
    wszystkie = sum(m['klatki'] for m in metryki)
    dokladnosc = poprawne / wszystkie if wszystkie else 0.0
    return metryki, macierz, dokladnosc


def wypisz_podsumowanie(metryki, dokladnosc, czasy_ms):
    print("\n" + "=" * 86)
    print("  WYNIKI TESTU SKUTECZNOŚCI")
    print("=" * 86)
    print(f"  {'Gest':<14}{'Klatki':>8}{'Popr.':>8}{'Skuteczn.':>11}{'Precyzja':>10}"
          f"{'F1':>8}   Najczęstsza pomyłka")
    print("  " + "-" * 84)
    for m in metryki:
        pomylka = f"{m['pomylka']} ({m['pomylka_n']})" if m['pomylka_n'] else "-"
        print(f"  {m['gest']:<14}{m['klatki']:>8}{m['poprawne']:>8}"
              f"{m['skutecznosc'] * 100:>10.1f}%{m['precyzja'] * 100:>9.1f}%"
              f"{m['f1']:>8.3f}   {pomylka}")
    print("  " + "-" * 84)
    print(f"  Dokładność ogólna: {dokladnosc * 100:.1f}%")
    if czasy_ms:
        print(f"  Średni czas detekcji klatki: {sum(czasy_ms) / len(czasy_ms):.1f} ms")
    print("=" * 86 + "\n")


def zapisz_wyniki(klatki, metryki, macierz, dokladnosc, folder):
    os.makedirs(folder, exist_ok=True)
    prefix = os.path.join(folder, time.strftime("test_%Y%m%d_%H%M%S"))

    with open(prefix + "_klatki.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["nr", "oczekiwany", "rozpoznany", "poprawny", "reka", "czas_detekcji_ms"])
        for i, k in enumerate(klatki, 1):
            w.writerow([i, k['oczekiwany'], k['rozpoznany'], int(k['oczekiwany'] == k['rozpoznany']),
                        k['reka'], f"{k['czas_ms']:.1f}"])

    with open(prefix + "_podsumowanie.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["gest", "klatki", "poprawne", "skutecznosc_proc", "precyzja_proc", "f1",
                    "najczestsza_pomylka", "liczba_pomylek"])
        for m in metryki:
            w.writerow([m['gest'], m['klatki'], m['poprawne'],
                        f"{m['skutecznosc'] * 100:.1f}".replace(".", ","),
                        f"{m['precyzja'] * 100:.1f}".replace(".", ","),
                        f"{m['f1']:.3f}".replace(".", ","),
                        m['pomylka'], m['pomylka_n']])
        w.writerow([])
        w.writerow(["dokladnosc_ogolna_proc", f"{dokladnosc * 100:.1f}".replace(".", ",")])

    with open(prefix + "_macierz.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        kolumny = GESTY + [BRAK]
        w.writerow(["oczekiwany \\ rozpoznany"] + kolumny)
        for g in GESTY:
            if sum(macierz[g].values()) > 0:
                w.writerow([g] + [macierz[g][k] for k in kolumny])

    print(f"Wyniki zapisane: {prefix}_*.csv")
    return prefix


# ---------------------------------------------------------------------------
# Interfejs
# ---------------------------------------------------------------------------

def ramka(frame, x0, y0, x1, y1):
    cv2.rectangle(frame, (x0, y0), (x1, y1), CZARNY, -1)
    cv2.rectangle(frame, (x0, y0), (x1, y1), BIALY, 2)


def narysuj(frame, stan, nr, cel, rozpoznany, zebrane, limit, odliczanie, wynik, fps, dlon):
    ramka(frame, 10, 10, 620, 200)
    cv2.putText(frame, f"Test skutecznosci - gest {nr + 1}/{len(GESTY)}", (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, BIALY, 2)
    cv2.putText(frame, f"FPS: {fps}", (520, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                ZIELONY if fps >= 20 else CZERWONY, 1)
    cv2.putText(frame, f"Pokaz: {cel}", (20, 85), cv2.FONT_HERSHEY_SIMPLEX, 1.0, ZOLTY, 2)

    if stan == "wybor":
        cv2.putText(frame, "SPACJA - start | N - pomin | Q - zakoncz", (20, 125),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, BIALY, 1)
    elif stan == "odliczanie":
        cv2.putText(frame, f"Start za {odliczanie:.1f} s", (20, 125),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, ZOLTY, 2)
    elif stan == "pomiar":
        cv2.putText(frame, f"Pomiar: {zebrane}/{limit} klatek", (20, 125),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, ZIELONY, 2)
        cv2.rectangle(frame, (20, 140), (600, 155), (60, 60, 60), -1)
        cv2.rectangle(frame, (20, 140), (20 + int(580 * zebrane / limit), 155), ZIELONY, -1)
    elif stan == "wynik":
        poprawne, wszystkie = wynik
        proc = 100 * poprawne / wszystkie if wszystkie else 0
        kolor = ZIELONY if proc >= 80 else (ZOLTY if proc >= 60 else CZERWONY)
        cv2.putText(frame, f"Wynik: {poprawne}/{wszystkie} ({proc:.0f}%)", (20, 125),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, kolor, 2)
        cv2.putText(frame, "SPACJA - dalej | R - powtorz | Q - zakoncz", (20, 160),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, BIALY, 1)

    if stan in ("odliczanie", "pomiar"):
        tekst = f"Rozpoznano: {rozpoznany}" if dlon else "Brak dloni w kadrze"
        kolor = ZIELONY if rozpoznany == cel else (SZARY if not dlon else CZERWONY)
        cv2.putText(frame, tekst, (20, 185), cv2.FONT_HERSHEY_SIMPLEX, 0.6, kolor, 1)


def main():
    parser = argparse.ArgumentParser(description="Test skuteczności rozpoznawania gestów")
    parser.add_argument("--klatki", type=int, default=100,
                        help="liczba klatek z wykrytą dłonią na jeden gest (domyślnie 100)")
    parser.add_argument("--kamera", default=str(KAMERA),
                        help="numer kamery albo adres strumienia (domyślnie 0)")
    args = parser.parse_args()
    kamera = int(args.kamera) if args.kamera.isdigit() else args.kamera
    limit = max(10, args.klatki)

    cap = cv2.VideoCapture(kamera)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)
    if not cap.isOpened():
        print(f"Nie udało się otworzyć kamery: {kamera}. Podaj inną, np.: --kamera 1")
        return

    detector = HandDetector(swap_handedness=ZAMIEN_REKI)
    recognizer = GestureRecognizer()

    klatki = []          # wszystkie zarejestrowane klatki
    biezace = []         # klatki bieżącego gestu
    nr = 0
    stan = "wybor"
    t_start = 0.0
    wynik = (0, 0)
    fps, licznik, t_fps = 0, 0, time.time()

    print(f"Test skuteczności: {len(GESTY)} gestów po {limit} klatek.")

    bledy = 0
    while nr < len(GESTY):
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

        cel = GESTY[nr]
        rozpoznany, reka = BRAK, ""
        if hands_data:
            reka = hands_data[0]['hand_type']
            rozpoznany = recognizer.recognize_gesture(hands_data[0]['landmarks'], reka)

        odliczanie = 0.0
        if stan == "odliczanie":
            odliczanie = ODLICZANIE_S - (time.time() - t_start)
            if odliczanie <= 0:
                stan, biezace = "pomiar", []
        elif stan == "pomiar" and hands_data:
            biezace.append({'oczekiwany': cel, 'rozpoznany': rozpoznany, 'reka': reka,
                            'czas_ms': detector.last_detection_ms})
            if len(biezace) >= limit:
                klatki.extend(biezace)
                poprawne = sum(k['rozpoznany'] == cel for k in biezace)
                wynik = (poprawne, len(biezace))
                print(f"  {cel:<14} {poprawne}/{len(biezace)} ({100 * poprawne / len(biezace):.0f}%)")
                stan = "wynik"

        licznik += 1
        if time.time() - t_fps >= 1:
            fps, licznik, t_fps = licznik, 0, time.time()

        narysuj(frame, stan, nr, cel, rozpoznany, len(biezace), limit, odliczanie, wynik,
                fps, bool(hands_data))
        cv2.imshow("Test skutecznosci gestow - KM3", frame)

        klawisz = cv2.waitKey(1) & 0xFF
        if klawisz in (ord('q'), ord('Q')):
            break
        if klawisz == ord(' '):
            if stan == "wybor":
                stan, t_start = "odliczanie", time.time()
            elif stan == "wynik":
                nr, stan = nr + 1, "wybor"
        elif klawisz in (ord('n'), ord('N')) and stan == "wybor":
            nr += 1
        elif klawisz in (ord('r'), ord('R')) and stan == "wynik":
            # Usunięcie ostatniego pomiaru tego gestu i powtórzenie
            del klatki[-wynik[1]:]
            stan, t_start = "odliczanie", time.time()

    detector.close()
    cap.release()
    cv2.destroyAllWindows()

    if not klatki:
        print("Brak zarejestrowanych pomiarów - nic nie zapisano.")
        return

    metryki, macierz, dokladnosc = oblicz_metryki(klatki)
    wypisz_podsumowanie(metryki, dokladnosc, [k['czas_ms'] for k in klatki])
    zapisz_wyniki(klatki, metryki, macierz, dokladnosc, os.path.join(FOLDER, "results", "webcam"))


if __name__ == "__main__":
    main()
