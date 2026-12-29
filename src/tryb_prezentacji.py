"""
Tryb prezentacji
System rozpoznawania gestów dłoni w czasie rzeczywistym

W trybie prezentacji działa wyłącznie przełączanie slajdów - dwoma sposobami:

1. Wskazanie palcem wskazującym w prawo / w lewo, przytrzymane 0,5 s.
   Palec ułożony poziomo, pozostałe palce (poza kciukiem) zgięte. Taki gest
   prawie nie występuje przypadkiem podczas mówienia.

2. Przesunięcie otwartej dłoni w prawo / w lewo. Progi są liczone względem
   wielkości dłoni na obrazie (skali), a nie szerokości kadru - działa tak samo
   z bliska i z kilku metrów. Strefy są liczone od pozycji spoczynkowej, czyli
   miejsca, w którym dłoń ostatnio się zatrzymała - prowadzący może stać
   w dowolnym miejscu kadru.
   Po przesunięciu kierunek przeciwny jest zablokowany do czasu powrotu dłoni
   w okolice pozycji spoczynkowej, więc powrót ręki nie cofa slajdu.

Moduł nie wykonuje akcji - zwraca ich nazwy ("next_slide", "previous_slide").
"""

import math
from collections import deque


def _odl(a, b):
    return math.hypot(a['x'] - b['x'], a['y'] - b['y'])


class TrybPrezentacji:
    """Rozpoznawanie przełączania slajdów: wskazanie palcem i przesunięcie dłoni."""

    # --- Przesunięcie (odległości w wielokrotnościach skali dłoni) ---
    OKNO_S = 0.5                  # okno czasu analizy ruchu
    MIN_RUCH_SKAL = 2.0           # przesunięcie w oknie: min. 2 skale dłoni
    MIN_OD_SPOCZYNKU_SKAL = 1.5   # koniec ruchu min. 1,5 skali od pozycji spoczynkowej
    MAX_PIONOWO = 0.7             # ruch pionowy maks. 70% poziomego
    MIN_PALCOW = 3                # dłoń "otwarta" = min. 3 wyprostowane palce
    MIN_UDZIAL_OTWARTEJ = 0.5     # w min. połowie klatek okna
    PRZERWA_S = 0.6               # minimalny odstęp między przesunięciami

    # --- Pozycja spoczynkowa ---
    SPOCZYNEK_PREDKOSC_SKAL = 1.0  # dłoń "stoi", gdy porusza się wolniej niż 1 skala/s
    SPOCZYNEK_CZAS_S = 0.3         # ... przez co najmniej tyle czasu
    POWROT_SKAL = 1.0              # po przesunięciu: powrót bliżej niż 1 skala = gotowość
    POWROT_MAX_S = 2.5             # albo po tym czasie (np. prowadzący przeszedł w inne miejsce)

    # --- Wskazanie palcem ---
    CZAS_WSKAZANIA_S = 0.5
    MAX_KAT_WSKAZANIA = 35         # stopnie od poziomu
    MIN_DLUGOSC_PALCA_SKAL = 0.55  # podstawa -> czubek palca wskazującego
    WSPOLCZYNNIK_ZGIECIA = 1.3     # palec zgięty: czubek bliżej nadgarstka niż 1,3 x staw

    AKCJE = {"prawo": "next_slide", "lewo": "previous_slide"}

    def __init__(self):
        self.reset()

    def reset(self):
        self.historia = deque()     # (t, x, y, dłoń_otwarta) - nadgarstek w pikselach
        self.predkosc = 0.0         # skale dłoni / s
        self.spoczynek = None       # x pozycji spoczynkowej (px)
        self.t_spokoju = None
        self.blokada = None         # zablokowany kierunek po przesunięciu
        self.t_blokady = 0.0
        self.ostatnie = -10.0
        self.wskazanie = None       # [kierunek, czas początku, wykonane]
        self.skala = None
        self.nieudana = None        # powód ostatniej nieudanej próby przesunięcia
        self.proba = None

    # ------------------------------------------------------------------ wskazanie

    def kierunek_wskazania(self, landmarks, skala):
        """'prawo', 'lewo' albo None - palec wskazujący ułożony poziomo, reszta zgięta."""
        nadgarstek = landmarks[0]
        podstawa, czubek = landmarks[5], landmarks[8]

        vx, vy = czubek['x'] - podstawa['x'], czubek['y'] - podstawa['y']
        if math.hypot(vx, vy) < self.MIN_DLUGOSC_PALCA_SKAL * skala:
            return None
        if math.degrees(math.atan2(abs(vy), abs(vx))) > self.MAX_KAT_WSKAZANIA:
            return None

        # Palec wskazujący wyprostowany, środkowy, serdeczny i mały zgięte -
        # warunki niezależne od obrotu dłoni (odległości od nadgarstka)
        k = self.WSPOLCZYNNIK_ZGIECIA
        if _odl(czubek, nadgarstek) < k * _odl(podstawa, nadgarstek):
            return None
        for czubek_i, staw_i in ((12, 9), (16, 13), (20, 17)):
            if _odl(landmarks[czubek_i], nadgarstek) > k * _odl(landmarks[staw_i], nadgarstek):
                return None

        # Obraz jest odbity lustrzanie - wskazanie w prawo obrazu = w prawo prowadzącego
        return "prawo" if vx > 0 else "lewo"

    def postep_wskazania(self, t):
        """(kierunek, postęp 0-1) trwającego wskazania albo None - do kółka w UI."""
        if self.wskazanie and not self.wskazanie[2]:
            kierunek, t0, _ = self.wskazanie
            return kierunek, min((t - t0) / self.CZAS_WSKAZANIA_S, 1.0)
        return None

    # ------------------------------------------------------------------ aktualizacja

    def brak_dloni(self, t):
        """Wywoływane dla klatki bez dłoni."""
        self.wskazanie = None
        if self.proba and self.historia and t - self.historia[-1][0] > 0.3:
            self.nieudana, self.proba = self.proba, None

    def update(self, landmarks, skala, palce, t):
        """
        Args:
            landmarks: 21 punktów dłoni (piksele)
            skala: skala dłoni w pikselach (GestureRecognizer._calculate_hand_scale)
            palce: stan 5 palców
            t: czas w sekundach

        Returns:
            list[str]: akcje do wykonania ("next_slide" / "previous_slide")
        """
        akcje = []
        self.skala = skala
        x, y = landmarks[0]['x'], landmarks[0]['y']

        # Długa przerwa (dłoń poza kadrem) - nowa historia
        if self.historia and t - self.historia[-1][0] > self.OKNO_S:
            if self.proba:
                self.nieudana, self.proba = self.proba, None
            self.historia.clear()

        self.historia.append((t, x, y, sum(palce) >= self.MIN_PALCOW))
        while self.historia and t - self.historia[0][0] > self.OKNO_S:
            self.historia.popleft()

        # Prędkość (skale dłoni / s) z ostatnich ok. 0,15 s
        najnowsze = [h for h in self.historia if t - h[0] <= 0.15]
        if len(najnowsze) >= 2 and najnowsze[-1][0] > najnowsze[0][0]:
            self.predkosc = (math.hypot(najnowsze[-1][1] - najnowsze[0][1],
                                        najnowsze[-1][2] - najnowsze[0][2])
                             / (najnowsze[-1][0] - najnowsze[0][0]) / skala)
        else:
            self.predkosc = 0.0

        self._aktualizuj_spoczynek(x, skala, t)

        # 1. Wskazanie palcem (tylko gdy dłoń nie wykonuje szybkiego ruchu)
        kierunek = self.kierunek_wskazania(landmarks, skala)
        if kierunek and self.predkosc < 2 * self.SPOCZYNEK_PREDKOSC_SKAL:
            if self.wskazanie is None or self.wskazanie[0] != kierunek:
                self.wskazanie = [kierunek, t, False]
            elif not self.wskazanie[2] and t - self.wskazanie[1] >= self.CZAS_WSKAZANIA_S:
                akcje.append(self.AKCJE[kierunek])
                self.wskazanie[2] = True
            return akcje
        self.wskazanie = None

        # 2. Przesunięcie dłoni
        kierunek = self._przesuniecie(x, y, skala, t)
        if kierunek:
            akcje.append(self.AKCJE[kierunek])
        return akcje

    def _aktualizuj_spoczynek(self, x, skala, t):
        if self.spoczynek is None:
            self.spoczynek = x

        if self.blokada:
            if abs(x - self.spoczynek) < self.POWROT_SKAL * skala:
                # Dłoń wróciła - kolejny ruch musi zacząć się od tego miejsca
                self.blokada = None
                biezacy = self.historia[-1]
                self.historia.clear()
                self.historia.append(biezacy)
            elif t - self.t_blokady > self.POWROT_MAX_S:
                self.blokada = None
                self.spoczynek = x
            return

        if self.predkosc < self.SPOCZYNEK_PREDKOSC_SKAL:
            if self.t_spokoju is None:
                self.t_spokoju = t
            elif t - self.t_spokoju >= self.SPOCZYNEK_CZAS_S:
                self.spoczynek = x
        else:
            self.t_spokoju = None

    def _przesuniecie(self, x, y, skala, t):
        if len(self.historia) < 3:
            return None

        najdalej_lewo = min(self.historia, key=lambda h: h[1])
        najdalej_prawo = max(self.historia, key=lambda h: h[1])
        if x - najdalej_lewo[1] >= najdalej_prawo[1] - x:
            dx, poczatek = x - najdalej_lewo[1], najdalej_lewo
        else:
            dx, poczatek = x - najdalej_prawo[1], najdalej_prawo
        dy = y - poczatek[2]
        kierunek = "prawo" if dx > 0 else "lewo"
        od_spoczynku = x - self.spoczynek
        udzial_otwartej = sum(h[3] for h in self.historia) / len(self.historia)

        if t - self.ostatnie < self.PRZERWA_S:
            powod = "przerwa po poprzednim przesunieciu"
        elif abs(dx) < self.MIN_RUCH_SKAL * skala:
            powod = f"za krotki ruch ({abs(dx) / skala:.1f} < {self.MIN_RUCH_SKAL} szer. dloni)"
        elif abs(dy) > self.MAX_PIONOWO * abs(dx):
            powod = "ruch za bardzo ukosny"
        elif self.blokada == kierunek:
            powod = "powrot reki po przesunieciu"
        elif (od_spoczynku if dx > 0 else -od_spoczynku) < self.MIN_OD_SPOCZYNKU_SKAL * skala:
            powod = "ruch za blisko pozycji spoczynkowej (powrot?)"
        elif udzial_otwartej < self.MIN_UDZIAL_OTWARTEJ:
            powod = f"dlon nie byla otwarta ({udzial_otwartej:.0%} klatek)"
        else:
            powod = None

        if powod is None:
            self.ostatnie = t
            self.historia.clear()
            self.proba = None
            self.blokada = "lewo" if kierunek == "prawo" else "prawo"
            self.t_blokady = t
            return kierunek

        if abs(dx) >= skala and not powod.startswith("przerwa"):
            if self.proba is None or abs(dx) >= abs(self.proba[0]):
                self.proba = (dx / skala, powod)
        if self.proba and self.predkosc < 0.5:
            self.nieudana, self.proba = self.proba, None
        return None
