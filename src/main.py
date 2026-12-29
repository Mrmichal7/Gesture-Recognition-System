"""
System Rozpoznawania Gestów Dłoni w Czasie Rzeczywistym
Zespół: Filip Adamczyk, Michał Jurczak, Szymon Barański
Politechnika Krakowska, 2026/2027

Wersja dla: Python 3.14, MediaPipe 1.2.0

Potok przetwarzania:
  kamera -> hand_detector.py (MediaPipe) -> gesture_recognizer.py (gesty statyczne)
         -> dynamic_gestures.py (tryb myszy, szczypnięcie, przesunięcie)
         -> action_controller.py (kiedy wykonać akcję)
         -> system_actions.py (PyAutoGUI)

Uruchomienie:  python -m src.main
               python -m src.main --prezentacja   (tryb prezentacji od startu)
Klawisze (okno podglądu musi być aktywne):
  P - przełącz tryb: pełny / prezentacja (tylko slajdy)
  A - włącz / wyłącz wykonywanie akcji
  Q - wyjście

UWAGA: akcje są wykonywane naprawdę (przewijanie, głośność, kliknięcia, zrzuty ekranu).
Zabezpieczenie: przesunięcie fizycznej myszy w róg ekranu wyłącza akcje.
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
from src.action_controller import ActionController
from src.system_actions import SystemActions
from src.tryb_prezentacji import TrybPrezentacji

# Numer kamery: 0 - wbudowana; kamera z telefonu ma zwykle numer 1 lub 2
# (albo parametr: --kamera 1, --kamera http://adres-telefonu:8080/video)
KAMERA = 0

# Ustaw na True, jeśli prawa ręka jest opisywana jako lewa
ZAMIEN_REKI = False

# Minimalna pewność detekcji i śledzenia dłoni (0-1); przy gubieniu dłoni zmniejsz do 0.5
PEWNOSC = 0.8

# Czy akcje mają być włączone od startu (klawisz A przełącza w trakcie)
AKCJE_NA_STARCIE = True

# Tryb prezentacji od startu (albo: python -m src.main --prezentacja; klawisz P przełącza)
TRYB_PREZENTACJI = False

# Pewność detekcji, gdy program startuje w trybie prezentacji - niższa, bo prowadzący
# stoi dalej od kamery i dłoń jest na obrazie mała
PEWNOSC_PREZENTACJI = 0.5

# Ile kolejnych nieudanych odczytów (co 0,05 s) przerywa program: ok. 5 s bez obrazu
BLEDY_KAMERY = 100

LEGENDA_PREZENTACJI = [
    ("Wskazanie w prawo", "Palec w prawo (0,5 s)", "Nastepny slajd"),
    ("Wskazanie w lewo", "Palec w lewo (0,5 s)", "Poprzedni slajd"),
    ("Przesuniecie w prawo", "Przesun dlon w prawo", "Nastepny slajd"),
    ("Przesuniecie w lewo", "Przesun dlon w lewo", "Poprzedni slajd"),
]

# Legenda: gest -> akcja
LEGENDA = [
    ("Jeden palec", "1 palec", "Kursor myszy"),
    ("Klikniecie", "Szczypniecie", "Klik / przeciaganie"),
    ("Victory", "Victory", "Przewin w gore"),
    ("Trzy palce", "3 palce", "Przewin w dol"),
    ("Kciuk w gore", "Kciuk w gore", "Glosnosc +"),
    ("Kciuk w dol", "Kciuk w dol", "Glosnosc -"),
    ("Piesc", "Piesc (0,5 s)", "Pauza / wznow"),
    ("OK Sign", "OK (0,5 s)", "Zrzut ekranu"),
    ("Przesuniecie w prawo", "Przesun w prawo", "Nastepny slajd"),
    ("Przesuniecie w lewo", "Przesun w lewo", "Poprzedni slajd"),
    ("Otwarta dlon", "Otwarta dlon", "Brak (neutralny)"),
]

NAZWY_GESTOW = {
    "Jeden palec": "1 palec", "Victory": "Victory", "Trzy palce": "3 palce",
    "Kciuk w gore": "Kciuk w gore", "Kciuk w dol": "Kciuk w dol", "Piesc": "Piesc",
    "OK Sign": "OK", "Otwarta dlon": "Otwarta dlon",
}

ZIELONY = (0, 220, 0)
SZARY = (140, 140, 140)
CZERWONY = (0, 0, 230)
POMARANCZOWY = (0, 140, 255)
BIALY = (255, 255, 255)
ZOLTY = (0, 255, 255)
CZARNY = (0, 0, 0)


def ramka(frame, x0, y0, x1, y1):
    cv2.rectangle(frame, (x0, y0), (x1, y1), CZARNY, -1)
    cv2.rectangle(frame, (x0, y0), (x1, y1), BIALY, 2)


class Dziennik:
    """Ostatnie wykonane akcje (powtórzenia tej samej akcji są zliczane)."""

    def __init__(self, rozmiar=5):
        self.wpisy = deque(maxlen=rozmiar)

    def dodaj(self, opis, t):
        if self.wpisy and self.wpisy[-1][0] == opis and t - self.wpisy[-1][2] < 1.0:
            opis_, licznik, _ = self.wpisy.pop()
            self.wpisy.append((opis_, licznik + 1, t))
        else:
            self.wpisy.append((opis, 1, t))

    def ostatnia(self, t, czas=1.5):
        if self.wpisy and t - self.wpisy[-1][2] < czas:
            return self.wpisy[-1][0]
        return None


class GestureControlApp:
    """Główna klasa aplikacji sterującej gestem"""

    def __init__(self):
        self.kamera = zrodlo_kamery(KAMERA)
        print(f"Kamera: {self.kamera}  (inna: --kamera N, lista kamer: python -m src.kamery)")
        self.cap = cv2.VideoCapture(self.kamera)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.cap.set(cv2.CAP_PROP_FPS, 30)

        self.prezentacja_aktywna = TRYB_PREZENTACJI or "--prezentacja" in sys.argv
        pewnosc = PEWNOSC_PREZENTACJI if self.prezentacja_aktywna else PEWNOSC
        self.hand_detector = HandDetector(detection_confidence=pewnosc,
                                          tracking_confidence=pewnosc,
                                          swap_handedness=ZAMIEN_REKI)
        self.prezentacja = TrybPrezentacji()
        self.prezentacja_napis = None      # (opis, do kiedy) - ostatnie przełączenie slajdu
        self.gesture_recognizer = GestureRecognizer()
        self.mysz = MouseMode()
        self.przesuniecie = SwipeDetector()
        self.sterownik = ActionController()
        self.system_actions = SystemActions()
        self.system_actions.wlaczone = AKCJE_NA_STARCIE
        self.dziennik = Dziennik()

        print("\n" + "=" * 70)
        print("  SYSTEM ROZPOZNAWANIA GESTÓW URUCHOMIONY")
        print("=" * 70)
        for _, gest, akcja in LEGENDA:
            print(f"  {gest:<18} -> {akcja}")
        print("\n  TRYB PREZENTACJI (tylko slajdy):")
        for _, gest, akcja in LEGENDA_PREZENTACJI:
            print(f"  {gest:<22} -> {akcja}")
        print(f"\n  Tryb na starcie: {'PREZENTACJA' if self.prezentacja_aktywna else 'PEŁNY'}")
        print("  P - zmiana trybu   A - akcje wł./wył.   Q - wyjście")
        print("  Fizyczna mysz w rogu ekranu wyłącza akcje (zabezpieczenie).")
        print("=" * 70 + "\n")

    def przetworz_klatke(self, frame, t):
        """
        Jedna iteracja potoku: detekcja -> gesty -> decyzja -> akcje.
        Zwraca słownik z danymi do wyświetlenia.
        """
        frame, hands_data = self.hand_detector.find_hands(frame)

        if self.prezentacja_aktywna:
            return frame, self._przetworz_prezentacje(hands_data, t)

        gest, landmarks, skala = "Brak gestu", None, None
        zdarzenie_myszy = przesuniecie = None

        if hands_data:
            landmarks = hands_data[0]['landmarks']
            reka = hands_data[0]['hand_type']
            gest = self.gesture_recognizer.recognize_gesture(landmarks, reka)
            skala = self.gesture_recognizer._calculate_hand_scale(landmarks)
            palce = self.gesture_recognizer._get_fingers_status(landmarks, reka, skala)

            zdarzenie_myszy = self.mysz.update(landmarks, gest, palce, skala, t)
            if not self.mysz.aktywny:
                przesuniecie = self.przesuniecie.update(landmarks, palce, t)
        else:
            self.mysz.reset()
            self.przesuniecie.brak_dloni(t)
            # Dłoń zniknęła - bufor nie może pamiętać gestu sprzed jej zniknięcia
            self.gesture_recognizer.gesture_buffer.clear()
            self.gesture_recognizer.previous_gesture = "Brak gestu"

        # Kursor przesuwany przed kliknięciem, żeby kliknięcie trafiło w aktualne miejsce
        if self.mysz.aktywny and self.mysz.kursor:
            self.system_actions.move_mouse(*self.mysz.kursor)

        akcje = self.sterownik.update(
            t, gest,
            tryb_myszy=self.mysz.aktywny,
            zdarzenie_myszy=zdarzenie_myszy,
            przesuniecie=przesuniecie,
            szybki_ruch=bool(hands_data) and self.przesuniecie.szybki_ruch(),
        )
        for nazwa in akcje:
            if self.system_actions.wykonaj(nazwa) and nazwa != "mouse_up":
                self.dziennik.dodaj(SystemActions.OPISY.get(nazwa, nazwa), t)

        # Co pokazać jako aktualny gest
        if self.mysz.przeciaganie(t):
            wyswietlany = "Przeciaganie"
        elif self.mysz.szczypniecie:
            wyswietlany = "Klikniecie"
        elif self.mysz.aktywny:
            wyswietlany = "Jeden palec"
        else:
            wyswietlany = przesuniecie or gest

        return frame, {'gest': wyswietlany, 'landmarks': landmarks, 'skala': skala,
                       'dlon': bool(hands_data)}

    def _przetworz_prezentacje(self, hands_data, t):
        """Tryb prezentacji: tylko przełączanie slajdów (wskazanie palcem, przesunięcie)."""
        landmarks = skala = None
        akcje = []
        if hands_data:
            landmarks = hands_data[0]['landmarks']
            reka = hands_data[0]['hand_type']
            skala = self.gesture_recognizer._calculate_hand_scale(landmarks)
            palce = self.gesture_recognizer._get_fingers_status(landmarks, reka, skala)
            akcje = self.prezentacja.update(landmarks, skala, palce, t)
        else:
            self.prezentacja.brak_dloni(t)

        for nazwa in akcje:
            if self.system_actions.wykonaj(nazwa):
                self.dziennik.dodaj(SystemActions.OPISY.get(nazwa, nazwa), t)
            # Wskazanie zakończone w tej klatce czy przesunięcie
            wsk = self.prezentacja.wskazanie
            kierunek = "prawo" if nazwa == "next_slide" else "lewo"
            zrodlo = "Wskazanie" if wsk and wsk[2] else "Przesuniecie"
            self.prezentacja_napis = (f"{zrodlo} w {kierunek}", t + 0.8)

        postep = self.prezentacja.postep_wskazania(t)
        if self.prezentacja_napis and t < self.prezentacja_napis[1]:
            gest = self.prezentacja_napis[0]
        elif postep:
            gest = f"Wskazanie w {postep[0]}"
        else:
            gest = "Dlon" if hands_data else "Brak gestu"
        return {'gest': gest, 'landmarks': landmarks, 'skala': skala, 'dlon': bool(hands_data)}

    def przelacz_tryb(self):
        """Pełny tryb <-> tryb prezentacji (stany gestów są zerowane)."""
        for nazwa in self.sterownik.zwolnij():
            self.system_actions.wykonaj(nazwa)
        self.system_actions.zwolnij()
        self.sterownik = ActionController()
        self.mysz.reset()
        self.przesuniecie.reset()
        self.prezentacja.reset()
        self.prezentacja_napis = None
        self.prezentacja_aktywna = not self.prezentacja_aktywna
        print("Tryb: " + ("PREZENTACJA (tylko slajdy)" if self.prezentacja_aktywna else "PEŁNY"))

    def run(self):
        """Główna pętla aplikacji"""
        if not self.cap.isOpened():
            print(f"Nie udało się otworzyć kamery: {self.kamera}. Podaj inną, np.: --kamera 1")
            return

        fps, licznik, t_fps = 0, 0, time.time()
        bledy = 0
        try:
            while True:
                success, frame = self.cap.read()
                if not success:
                    # Kamera z telefonu potrzebuje chwili na start i czasem gubi klatki
                    bledy += 1
                    if bledy > BLEDY_KAMERY:
                        print("Błąd odczytu z kamery: brak obrazu przez ok. 5 s")
                        break
                    time.sleep(0.05)
                    continue
                bledy = 0

                # Odbicie lustrzane dla intuicyjności
                frame = cv2.flip(frame, 1)
                t = time.monotonic()
                frame, stan = self.przetworz_klatke(frame, t)

                licznik += 1
                if time.time() - t_fps >= 1:
                    fps, licznik, t_fps = licznik, 0, time.time()

                self.rysuj(frame, stan, fps, t)
                cv2.imshow("System Rozpoznawania Gestow", frame)

                klawisz = cv2.waitKey(1) & 0xFF
                if klawisz in (ord('q'), ord('Q')):
                    break
                if klawisz in (ord('a'), ord('A')):
                    self.przelacz_akcje()
                if klawisz in (ord('p'), ord('P')):
                    self.przelacz_tryb()
        finally:
            self.cleanup()

    def przelacz_akcje(self):
        sa = self.system_actions
        if sa.wlaczone:
            for nazwa in self.sterownik.zwolnij():
                sa.wykonaj(nazwa)
            sa.zwolnij()
        sa.wlaczone = not sa.wlaczone
        print("Akcje " + ("WŁĄCZONE" if sa.wlaczone else "WYŁĄCZONE"))

    # ------------------------------------------------------------------ interfejs

    def rysuj(self, frame, stan, fps, t):
        if self.prezentacja_aktywna:
            if stan['landmarks']:
                self._rysuj_prezentacje(frame, stan['landmarks'], stan['skala'], t)
            self._rysuj_panel(frame, stan, fps, t)
            self._rysuj_legende(frame, stan['gest'])
            self._rysuj_dziennik(frame, t)
            h = frame.shape[0]
            cv2.putText(frame, "P - tryb pelny | A - akcje wl./wyl. | Q - wyjscie",
                        (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, BIALY, 1)
            return
        if self.mysz.aktywny:
            self._rysuj_strefe(frame)
        elif stan['gest'] in ("Otwarta dlon", "Przesuniecie w prawo", "Przesuniecie w lewo"):
            self._rysuj_strefy_przesuniecia(frame)
        if stan['landmarks']:
            self._rysuj_przytrzymanie(frame, stan['landmarks'], stan['skala'], t)
        self._rysuj_panel(frame, stan, fps, t)
        self._rysuj_legende(frame, stan['gest'])
        self._rysuj_dziennik(frame, t)
        h = frame.shape[0]
        cv2.putText(frame, "P - tryb prezentacji | A - akcje wl./wyl. | Q - wyjscie | mysz w rogu = stop",
                    (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, BIALY, 1)

    def _rysuj_panel(self, frame, stan, fps, t):
        ramka(frame, 10, 10, 480, 165)
        cv2.putText(frame, "Sterowanie gestami", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, BIALY, 2)
        cv2.putText(frame, f"FPS: {fps}", (385, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    ZIELONY if fps >= 20 else CZERWONY, 2)

        gest = stan['gest']
        opisy = {**NAZWY_GESTOW, "Klikniecie": "Szczypniecie", "Przeciaganie": "Przeciaganie",
                 "Przesuniecie w prawo": "Przesun w prawo", "Przesuniecie w lewo": "Przesun w lewo",
                 "Wskazanie w prawo": "Wskazanie ->", "Wskazanie w lewo": "<- Wskazanie",
                 "Dlon": "Dlon w kadrze"}
        if gest in opisy:
            kolor = POMARANCZOWY if self.mysz.aktywny or gest.startswith(("Przesun", "Wskaz")) else ZIELONY
            if gest == "Dlon":
                kolor = SZARY
            cv2.putText(frame, opisy[gest], (20, 85), cv2.FONT_HERSHEY_SIMPLEX, 1.0, kolor, 3)
        else:
            tekst = "Brak dloni" if not stan['dlon'] else "Brak gestu"
            cv2.putText(frame, tekst, (20, 85), cv2.FONT_HERSHEY_SIMPLEX, 1.0, SZARY, 3)

        ostatnia = self.dziennik.ostatnia(t)
        cv2.putText(frame, f"Akcja: {ostatnia}" if ostatnia else "Akcja: -", (20, 118),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, ZOLTY if ostatnia else SZARY, 1)

        if self.system_actions.wlaczone:
            cv2.putText(frame, "AKCJE: WLACZONE", (20, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.55, ZIELONY, 2)
        else:
            cv2.putText(frame, "AKCJE: WYLACZONE (A)", (20, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                        CZERWONY, 2)
        if self.prezentacja_aktywna:
            cv2.rectangle(frame, (300, 132), (472, 158), POMARANCZOWY, -1)
            cv2.putText(frame, "PREZENTACJA", (312, 151), cv2.FONT_HERSHEY_SIMPLEX, 0.6, CZARNY, 2)
        elif self.mysz.aktywny:
            cv2.putText(frame, "TRYB MYSZY", (330, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                        POMARANCZOWY, 2)

    def _rysuj_legende(self, frame, gest):
        w = frame.shape[1]
        x0 = w - 350
        legenda = LEGENDA_PREZENTACJI if self.prezentacja_aktywna else LEGENDA
        ramka(frame, x0, 10, w - 10, 30 + 30 * len(legenda) + 12)
        tytul = "Tryb prezentacji (tylko slajdy):" if self.prezentacja_aktywna else "Gesty:"
        cv2.putText(frame, tytul, (x0 + 10, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.6, BIALY, 2)
        aktywny = "Klikniecie" if gest == "Przeciaganie" else gest
        for i, (nazwa, opis, akcja) in enumerate(legenda):
            y = 64 + i * 29
            if nazwa == aktywny:
                cv2.rectangle(frame, (x0 + 5, y - 20), (w - 15, y + 8), (0, 90, 0), -1)
            kolor = ZIELONY if nazwa == aktywny else (SZARY if nazwa == "Otwarta dlon" else BIALY)
            cv2.putText(frame, f"{opis} -> {akcja}", (x0 + 12, y), cv2.FONT_HERSHEY_SIMPLEX,
                        0.5, kolor, 1)

    def _rysuj_dziennik(self, frame, t):
        h = frame.shape[0]
        x0, y0 = 10, h - 40 - 25 - 24 * 5
        ramka(frame, x0, y0, x0 + 330, h - 40)
        cv2.putText(frame, "Ostatnie akcje:", (x0 + 10, y0 + 22), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, BIALY, 1)
        for i, (opis, licznik, tw) in enumerate(reversed(self.dziennik.wpisy)):
            tekst = f"{opis}" + (f"  x{licznik}" if licznik > 1 else "")
            wiek = t - tw
            kolor = ZOLTY if wiek < 1.5 else SZARY
            cv2.putText(frame, f"{wiek:4.0f} s temu  {tekst}", (x0 + 10, y0 + 47 + i * 24),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, kolor, 1)

    def _rysuj_strefe(self, frame):
        h, w = frame.shape[:2]
        sx0, sy0, sx1, sy1 = MouseMode.STREFA
        cv2.rectangle(frame, (int(sx0 * w), int(sy0 * h)), (int(sx1 * w), int(sy1 * h)),
                      POMARANCZOWY, 2)
        cv2.putText(frame, "Strefa aktywna = caly ekran", (int(sx0 * w) + 6, int(sy1 * h) - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, POMARANCZOWY, 1)
        if self.mysz.punkt_kadru:
            px, py = int(self.mysz.punkt_kadru[0] * w), int(self.mysz.punkt_kadru[1] * h)
            if self.mysz.szczypniecie:
                kolor, opis = CZERWONY, "klik"
            elif self.mysz.zakotwiczony():
                kolor, opis = ZOLTY, "kursor zatrzymany"
            else:
                kolor, opis = POMARANCZOWY, ""
            cv2.circle(frame, (px, py), 10, kolor, -1)
            cv2.circle(frame, (px, py), 10, BIALY, 2)
            if opis:
                cv2.putText(frame, opis, (px + 16, py + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, kolor, 2)

    def _rysuj_strefy_przesuniecia(self, frame):
        """Granice stref: przesunięcie musi skończyć się za linią po swojej stronie."""
        h, w = frame.shape[:2]
        m = SwipeDetector.STREFA_SRODKA
        for x, opis in ((0.5 - m, "<- poprzedni"), (0.5 + m, "nastepny ->")):
            px = int(x * w)
            for y in range(180, h - 200, 24):
                cv2.line(frame, (px, y), (px, y + 12), POMARANCZOWY, 2)
            (tw, _), _ = cv2.getTextSize(opis, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            tx = px - tw - 8 if x < 0.5 else px + 8
            cv2.putText(frame, opis, (tx, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.5, POMARANCZOWY, 1)

    def _rysuj_prezentacje(self, frame, landmarks, skala, t):
        """Pozycja spoczynkowa, granice przesunięcia, kółko wskazania, powód nieudanej próby."""
        p = self.prezentacja
        h, w = frame.shape[:2]
        y_nadg = landmarks[0]['y']
        y0, y1 = max(y_nadg - int(2.5 * skala), 200), min(y_nadg + int(0.8 * skala), h - 60)

        if p.spoczynek is not None:
            xs = int(p.spoczynek)
            cv2.line(frame, (xs, y0), (xs, y1), SZARY, 2)
            odl = int(TrybPrezentacji.MIN_OD_SPOCZYNKU_SKAL * skala)
            for x, opis, zablokowany in ((xs + odl, "nastepny ->", p.blokada == "prawo"),
                                         (xs - odl, "<- poprzedni", p.blokada == "lewo")):
                kolor = SZARY if zablokowany else POMARANCZOWY
                for y in range(y0, y1, 20):
                    cv2.line(frame, (x, y), (x, min(y + 10, y1)), kolor, 2)
                (tw, _), _ = cv2.getTextSize(opis, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
                tx = x + 6 if x > xs else x - tw - 6
                cv2.putText(frame, opis, (tx, y0 + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, kolor, 1)
            if p.blokada:
                cv2.putText(frame, "czekam na powrot reki", (xs - 90, y1 + 18),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, SZARY, 1)

        # Kółko i strzałka przy wskazaniu palcem
        postep = p.postep_wskazania(t)
        if postep:
            kierunek, wart = postep
            srodek = (landmarks[9]['x'], landmarks[9]['y'])
            r = int(skala * 1.1)
            cv2.circle(frame, srodek, r, (80, 80, 80), 6)
            cv2.ellipse(frame, srodek, (r, r), -90, 0, int(360 * wart), ZOLTY, 6)
            znak = 1 if kierunek == "prawo" else -1
            cv2.arrowedLine(frame, (srodek[0] + znak * (r + 10), srodek[1]),
                            (srodek[0] + znak * (r + 10 + int(skala)), srodek[1]), ZOLTY, 4,
                            tipLength=0.4)

        if p.nieudana:
            dx, powod = p.nieudana
            cv2.putText(frame, f"Ostatnia proba przesuniecia ({dx:+.1f} szer. dloni): {powod}",
                        (360, h - 45), cv2.FONT_HERSHEY_SIMPLEX, 0.45, POMARANCZOWY, 1)

    def _rysuj_przytrzymanie(self, frame, landmarks, skala, t):
        """Kółko wokół dłoni wypełniające się podczas przytrzymania gestu jednorazowego."""
        postep = self.sterownik.postep_przytrzymania(t)
        if postep is None:
            return
        srodek = (landmarks[9]['x'], landmarks[9]['y'])
        r = int(skala * 1.1)
        cv2.circle(frame, srodek, r, (80, 80, 80), 6)
        cv2.ellipse(frame, srodek, (r, r), -90, 0, int(360 * postep),
                    ZIELONY if postep >= 1 else ZOLTY, 6)

    def cleanup(self):
        """Zwolnienie zasobów"""
        for nazwa in self.sterownik.zwolnij():
            self.system_actions.wykonaj(nazwa)
        self.system_actions.zwolnij()
        self.hand_detector.close()
        self.cap.release()
        cv2.destroyAllWindows()
        print("\n" + "=" * 70)
        print("  Aplikacja zakończona")
        print("=" * 70)


def main():
    """Funkcja główna"""
    try:
        app = GestureControlApp()
        app.run()
    except KeyboardInterrupt:
        print("\n\nPrzerwano przez użytkownika")


if __name__ == "__main__":
    main()
