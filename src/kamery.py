"""Lista kamer widocznych dla programu, z podglądem każdej z nich.

python -m src.kamery            (wersja exe: GestureControl.exe --kamery)

Dla każdego numeru 0-5 próbuje otworzyć kamerę, wypisuje wynik i przez chwilę pokazuje
obraz z numerem na środku. Numer kamery z telefonu podaje się potem jako --kamera N.
"""
import os
import sys
import time

import cv2

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

MAKS_NUMER = 5
CZAS_PODGLADU_S = 3.0


def podglad(numer, cap):
    """Pokazuje obraz z kamery przez kilka sekund (Q lub Esc - dalej)."""
    koniec = time.time() + CZAS_PODGLADU_S
    while time.time() < koniec:
        ok, frame = cap.read()
        if not ok:
            break
        h, w = frame.shape[:2]
        tekst = f"KAMERA {numer}"
        cv2.putText(frame, tekst, (w // 2 - 170, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (0, 0, 0), 8)
        cv2.putText(frame, tekst, (w // 2 - 170, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (0, 255, 255), 3)
        cv2.putText(frame, f"uruchom z: --kamera {numer}", (20, h - 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
        cv2.imshow("Lista kamer", frame)
        if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q"), 27):
            break


def main():
    print("Szukam kamer (0-%d)..." % MAKS_NUMER)
    znalezione = []
    for numer in range(MAKS_NUMER + 1):
        cap = cv2.VideoCapture(numer)
        ok = cap.isOpened() and cap.read()[0]
        if ok:
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            print(f"  kamera {numer}: działa ({w}x{h})")
            znalezione.append(numer)
            podglad(numer, cap)
        else:
            print(f"  kamera {numer}: brak")
        cap.release()
    cv2.destroyAllWindows()
    if znalezione:
        print("\nDziałające kamery:", ", ".join(map(str, znalezione)))
        print("Uruchom aplikację z wybranym numerem, np.: --kamera", znalezione[-1])
    else:
        print("\nNie znaleziono żadnej kamery.")


if __name__ == "__main__":
    main()
