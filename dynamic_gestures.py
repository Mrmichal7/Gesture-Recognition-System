"""
Moduł gestów rozszerzonych
System rozpoznawania gestów dłoni w czasie rzeczywistym

Uzupełnia klasyfikację gestów statycznych (gesture_recognizer.py) o:
  - tryb myszy z wygładzaniem kursora i strefą aktywną kadru,
  - szczypnięcie (kciuk + wskazujący) = kliknięcie, przytrzymanie = przeciąganie,
  - przesunięcie otwartej dłoni w lewo / w prawo = poprzedni / następny slajd,
  - wykrywanie szybkiego ruchu dłoni (do wstrzymywania gestów jednorazowych).

Moduł tylko rozpoznaje gesty - nie wykonuje akcji systemowych.
Korzysta z tego samego formatu punktów dłoni co pozostałe moduły
(lista 21 słowników z kluczami x, y, norm_x, norm_y).
"""

import math
from collections import deque


def _odleglosc(p1, p2):
    return math.hypot(p1['x'] - p2['x'], p1['y'] - p2['y'])


class MouseMode:
    """
    Tryb myszy: wygładzanie kursora, strefa aktywna i szczypnięcie.

    Tryb włącza się gestem "Jeden palec" i trwa, dopóki środkowy, serdeczny
    i mały palec są zgięte. Dzięki temu szczypnięcie (przy którym palec
    wskazujący się zgina) nie wyłącza trybu myszy.
    """

    # Strefa aktywna kadru (współrzędne znormalizowane) mapowana na cały ekran
    STREFA = (0.20, 0.15, 0.80, 0.70)  # x0, y0, x1, y1

    # Wygładzanie wykładnicze: 0 - kursor stoi, 1 - brak wygładzania
    WSPOLCZYNNIK_WYGLADZANIA = 0.3

    # Progi szczypnięcia jako ułamek skali dłoni (histereza)
    PROG_SZCZYPNIECIA = 0.30   # poniżej - szczypnięcie
    PROG_PUSZCZENIA = 0.45     # powyżej - puszczenie
    CZAS_PRZECIAGANIA = 0.4    # s; dłuższe przytrzymanie = przeciąganie

    def __init__(self):
        self.aktywny = False
        self.kursor = None          # wygładzona pozycja kursora (0-1, 0-1) na ekranie
        self.punkt_kadru = None     # śledzony punkt dłoni w kadrze (0-1, 0-1)
        self.szczypniecie = False
        self.t_szczypniecia = 0.0
        self.odleglosc = None       # odległość kciuk-wskazujący / skala dłoni

    def reset(self):
        self.aktywny = False
        self.kursor = None
        self.punkt_kadru = None
        self.szczypniecie = False
        self.odleglosc = None

    def update(self, landmarks, gest, palce, skala, t):
        """
        Aktualizuje stan trybu myszy.

        Args:
            landmarks: 21 punktów dłoni
            gest: gest statyczny z GestureRecognizer
            palce: stan 5 palców (lista bool)
            skala: skala dłoni w pikselach
            t: czas w sekundach

        Returns:
            str | None: zdarzenie "Klikniecie", "Przeciaganie start",
                        "Puszczenie" albo None
        """
        if any(palce[2:5]):
            # Wyprostowany środkowy, serdeczny lub mały palec kończy tryb myszy
            # (sprawdzane przed gestem, bo gest z bufora może być jeszcze nieaktualny)
            zdarzenie = "Puszczenie" if self.szczypniecie else None
            self.reset()
            return zdarzenie
        if gest == "Jeden palec":
            self.aktywny = True

        if not self.aktywny:
            return None

        # Kursor prowadzony za podstawą palca wskazującego (punkt 5) -
        # prawie nie rusza się przy szczypnięciu, więc kliknięcie nie przesuwa kursora
        p = landmarks[5]
        self.punkt_kadru = (p['norm_x'], p['norm_y'])
        x0, y0, x1, y1 = self.STREFA
        cel = (min(max((p['norm_x'] - x0) / (x1 - x0), 0.0), 1.0),
               min(max((p['norm_y'] - y0) / (y1 - y0), 0.0), 1.0))
        if self.kursor is None:
            self.kursor = cel
        else:
            a = self.WSPOLCZYNNIK_WYGLADZANIA
            self.kursor = (self.kursor[0] + a * (cel[0] - self.kursor[0]),
                           self.kursor[1] + a * (cel[1] - self.kursor[1]))

        # Szczypnięcie z histerezą
        self.odleglosc = _odleglosc(landmarks[4], landmarks[8]) / skala
        if not self.szczypniecie and self.odleglosc < self.PROG_SZCZYPNIECIA:
            self.szczypniecie = True
            self.t_szczypniecia = t
            return "Klikniecie"
        if self.szczypniecie and self.odleglosc > self.PROG_PUSZCZENIA:
            self.szczypniecie = False
            return "Puszczenie"
        return None

    def przeciaganie(self, t):
        """Czy szczypnięcie trwa na tyle długo, że jest przeciąganiem."""
        return self.szczypniecie and t - self.t_szczypniecia >= self.CZAS_PRZECIAGANIA


class SwipeDetector:
    """
    Przesunięcie otwartej dłoni w poziomie.

    Śledzi położenie nadgarstka (punkt 0) w oknie czasu OKNO_S. Przesunięcie
    jest rozpoznawane, gdy dłoń przebędzie poziomo co najmniej MIN_DYSTANS
    szerokości kadru, ruch jest głównie poziomy, a w większości klatek dłoń
    była otwarta.

    Krótka utrata dłoni (rozmycie przy szybkim ruchu) nie przerywa śledzenia -
    stare punkty są usuwane tylko na podstawie czasu.
    """

    OKNO_S = 0.5             # okno czasu analizy ruchu
    MIN_DYSTANS = 0.18       # minimalne przesunięcie (ułamek szerokości kadru)
    MAX_PIONOWO = 0.7        # ruch pionowy maks. 70% poziomego
    MIN_PALCOW = 3           # dłoń "otwarta" = min. 3 wyprostowane palce
    MIN_UDZIAL_OTWARTEJ = 0.5  # w min. połowie klatek okna
    PRZERWA_S = 0.8          # minimalny odstęp między przesunięciami
    PROG_SZYBKIEGO_RUCHU = 0.9  # prędkość (szerokości kadru / s)
    PROG_PROBY = 0.08        # od takiego ruchu zapisywana jest nieudana próba

    def __init__(self):
        self.historia = deque()   # (t, x, y, dłoń_otwarta)
        self.ostatnie = -10.0
        self.predkosc = 0.0
        self.diagnostyka = {}     # bieżące wartości do podglądu
        self.proba = None         # trwająca próba (dx, powód)
        self.nieudana = None      # ostatnia nieudana próba: (dx, powód)

    def reset(self):
        self.historia.clear()
        self.predkosc = 0.0
        self.proba = None

    def brak_dloni(self, t):
        """Wywoływane dla klatki bez dłoni. Po dłuższej przerwie zamyka trwającą próbę."""
        if self.proba and self.historia and t - self.historia[-1][0] > 0.3:
            self.nieudana, self.proba = self.proba, None

    def szybki_ruch(self):
        """Czy dłoń porusza się szybko - wtedy gesty jednorazowe są wstrzymywane."""
        return self.predkosc > self.PROG_SZYBKIEGO_RUCHU

    def update(self, landmarks, palce, t):
        """
        Returns:
            str | None: "Przesuniecie w prawo", "Przesuniecie w lewo" albo None
        """
        # Długa przerwa (dłoń poza kadrem) kończy poprzednią próbę
        if self.historia and t - self.historia[-1][0] > self.OKNO_S:
            if self.proba:
                self.nieudana, self.proba = self.proba, None
            self.historia.clear()

        nadgarstek = landmarks[0]
        x, y = nadgarstek['norm_x'], nadgarstek['norm_y']
        self.historia.append((t, x, y, sum(palce) >= self.MIN_PALCOW))
        while self.historia and t - self.historia[0][0] > self.OKNO_S:
            self.historia.popleft()

        # Prędkość z ostatnich ok. 0,15 s
        najnowsze = [h for h in self.historia if t - h[0] <= 0.15]
        if len(najnowsze) >= 2 and najnowsze[-1][0] > najnowsze[0][0]:
            self.predkosc = (math.hypot(najnowsze[-1][1] - najnowsze[0][1],
                                        najnowsze[-1][2] - najnowsze[0][2])
                             / (najnowsze[-1][0] - najnowsze[0][0]))
        else:
            self.predkosc = 0.0

        # Największe przesunięcie w oknie: od skrajnego punktu do bieżącego
        najdalej_lewo = min(self.historia, key=lambda h: h[1])
        najdalej_prawo = max(self.historia, key=lambda h: h[1])
        if x - najdalej_lewo[1] >= najdalej_prawo[1] - x:
            dx, poczatek = x - najdalej_lewo[1], najdalej_lewo
        else:
            dx, poczatek = x - najdalej_prawo[1], najdalej_prawo
        dy = y - poczatek[2]
        udzial_otwartej = sum(h[3] for h in self.historia) / len(self.historia)

        self.diagnostyka = {'dx': dx, 'dy': dy, 'otwarta': udzial_otwartej,
                            'predkosc': self.predkosc, 'klatki': len(self.historia)}

        # Ocena ruchu
        if t - self.ostatnie < self.PRZERWA_S:
            powod = "przerwa po poprzednim przesunieciu"
        elif len(self.historia) < 3:
            powod = "za malo klatek"
        elif abs(dx) < self.MIN_DYSTANS:
            powod = f"za krotki lub za wolny ruch ({abs(dx):.2f} < {self.MIN_DYSTANS})"
        elif abs(dy) > self.MAX_PIONOWO * abs(dx):
            powod = "ruch za bardzo ukosny"
        elif udzial_otwartej < self.MIN_UDZIAL_OTWARTEJ:
            powod = f"dlon nie byla otwarta ({udzial_otwartej:.0%} klatek)"
        else:
            powod = None

        if powod is None:
            self.ostatnie = t
            self.historia.clear()
            self.proba = None
            # Obraz jest odbity lustrzanie, więc ruch w prawo = wzrost x
            return "Przesuniecie w prawo" if dx > 0 else "Przesuniecie w lewo"

        # Zapamiętanie nieudanej próby (do diagnostyki)
        if abs(dx) >= self.PROG_PROBY and not powod.startswith("przerwa"):
            if self.proba is None or abs(dx) >= abs(self.proba[0]):
                self.proba = (dx, powod)
        if self.proba and self.predkosc < 0.2:
            self.nieudana = self.proba
            self.proba = None
        return None
