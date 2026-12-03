"""
Moduł sterowania akcjami
System rozpoznawania gestów dłoni w czasie rzeczywistym

Decyduje, KIEDY rozpoznany gest ma wywołać akcję systemową:
  - gesty ciągłe (przewijanie, głośność) - po 0,2 s stabilnego gestu,
    potem powtarzane co 150 ms,
  - gesty jednorazowe (pauza, zrzut ekranu) - po przytrzymaniu 0,5 s,
    jeden raz; ponownie dopiero po zmianie gestu,
  - przesunięcie dłoni - od razu (slajdy),
  - tryb myszy - szczypnięcie wciska przycisk, puszczenie go zwalnia;
    w trybie myszy gesty statyczne są ignorowane,
  - szybki ruch dłoni przerywa przytrzymanie gestu jednorazowego.

Moduł nie wykonuje akcji - zwraca ich nazwy (wykonuje je system_actions.py).
Otwarta dłoń jest gestem neutralnym - nie ma przypisanej akcji.
"""

# Gest -> nazwa akcji w SystemActions
GESTY_CIAGLE = {
    "Victory": "scroll_up",
    "Trzy palce": "scroll_down",
    "Kciuk w gore": "volume_up",
    "Kciuk w dol": "volume_down",
}

GESTY_JEDNORAZOWE = {
    "Piesc": "pause_media",
    "OK Sign": "screenshot",
}

PRZESUNIECIA = {
    "Przesuniecie w prawo": "next_slide",
    "Przesuniecie w lewo": "previous_slide",
}


class ActionController:
    """Wybór momentu wykonania akcji na podstawie gestów i czasu."""

    OPOZNIENIE_CIAGLYCH_S = 0.2    # gest ciągły musi trwać tyle, zanim zadziała
    INTERWAL_CIAGLYCH_S = 0.15     # odstęp między powtórzeniami akcji ciągłej
    CZAS_PRZYTRZYMANIA_S = 0.5     # przytrzymanie gestu jednorazowego

    def __init__(self):
        self.gest = None
        self.t_start = 0.0
        self.t_ostatniej = float("-inf")
        self.wykonany = False
        self.wcisniety = False

    def update(self, t, gest, tryb_myszy=False, zdarzenie_myszy=None,
               przesuniecie=None, szybki_ruch=False):
        """
        Args:
            t: czas w sekundach
            gest: gest statyczny z GestureRecognizer ("Brak gestu" bez dłoni)
            tryb_myszy: czy tryb myszy jest aktywny (MouseMode.aktywny)
            zdarzenie_myszy: zdarzenie z MouseMode.update ("Klikniecie", "Puszczenie")
            przesuniecie: zdarzenie z SwipeDetector.update
            szybki_ruch: SwipeDetector.szybki_ruch()

        Returns:
            list[str]: nazwy akcji do wykonania w tej klatce
        """
        akcje = []

        # Przycisk myszy
        if zdarzenie_myszy == "Klikniecie" and not self.wcisniety:
            akcje.append("mouse_down")
            self.wcisniety = True
        elif self.wcisniety and (zdarzenie_myszy == "Puszczenie" or not tryb_myszy):
            # Puszczenie szczypnięcia, koniec trybu myszy albo utrata dłoni
            akcje.append("mouse_up")
            self.wcisniety = False

        if przesuniecie in PRZESUNIECIA:
            akcje.append(PRZESUNIECIA[przesuniecie])

        # W trybie myszy gesty statyczne są ignorowane (np. "Piesc" przy szczypnięciu)
        if tryb_myszy:
            gest = None

        if gest != self.gest:
            self.gest = gest
            self.t_start = t
            self.t_ostatniej = float("-inf")
            self.wykonany = False

        if gest in GESTY_CIAGLE:
            if (t - self.t_start >= self.OPOZNIENIE_CIAGLYCH_S
                    and t - self.t_ostatniej >= self.INTERWAL_CIAGLYCH_S):
                akcje.append(GESTY_CIAGLE[gest])
                self.t_ostatniej = t

        elif gest in GESTY_JEDNORAZOWE and not self.wykonany:
            if szybki_ruch:
                # Ruch dłoni przerywa przytrzymanie - liczenie od nowa
                self.t_start = t
            elif t - self.t_start >= self.CZAS_PRZYTRZYMANIA_S:
                akcje.append(GESTY_JEDNORAZOWE[gest])
                self.wykonany = True

        return akcje

    def postep_przytrzymania(self, t):
        """Postęp przytrzymania gestu jednorazowego (0-1) albo None - do kółka w UI."""
        if self.gest in GESTY_JEDNORAZOWE and not self.wykonany:
            return min((t - self.t_start) / self.CZAS_PRZYTRZYMANIA_S, 1.0)
        return None

    def zwolnij(self):
        """Akcje do wykonania przy zamykaniu programu (puszczenie przycisku myszy)."""
        if self.wcisniety:
            self.wcisniety = False
            return ["mouse_up"]
        return []
