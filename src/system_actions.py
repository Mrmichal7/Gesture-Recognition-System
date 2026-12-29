"""
Moduł wykonujący akcje systemowe przy użyciu PyAutoGUI

Wersja etapu 5:
  - akcje wywoływane po nazwie (wybór momentu wykonania: action_controller.py),
  - kliknięcie i przeciąganie (mouse_down / mouse_up),
  - przełączanie slajdów strzałkami,
  - brak opóźnień PyAutoGUI w pętli (PAUSE = 0, ruch kursora bez animacji) -
    wygładzanie kursora realizuje MouseMode w dynamic_gestures.py,
  - obsługa zabezpieczenia FAILSAFE bez przerywania programu.
"""

import platform

import pyautogui


class SystemActions:
    """Klasa obsługująca akcje systemowe"""

    # Margines od krawędzi ekranu (px) - kursor sterowany gestem nie wchodzi w rogi,
    # które uruchamiają zabezpieczenie FAILSAFE
    MARGINES = 5

    # Nazwy akcji do wyświetlania w interfejsie
    OPISY = {
        "scroll_up": "Przewijanie w gore",
        "scroll_down": "Przewijanie w dol",
        "volume_up": "Glosnosc +",
        "volume_down": "Glosnosc -",
        "pause_media": "Pauza / wznowienie",
        "screenshot": "Zrzut ekranu",
        "next_slide": "Nastepny slajd",
        "previous_slide": "Poprzedni slajd",
        "mouse_down": "Klikniecie (wcisniecie)",
        "mouse_up": "Puszczenie przycisku",
    }

    def __init__(self):
        """Inicjalizacja modułu akcji"""
        self.system = platform.system()

        # Zabezpieczenie PyAutoGUI: fizyczna mysz w rogu ekranu zatrzymuje akcje
        pyautogui.FAILSAFE = True
        # Brak opóźnienia po każdej operacji - inaczej pętla programu zwalnia
        pyautogui.PAUSE = 0

        # Pobierz rozmiar ekranu
        self.screen_width, self.screen_height = pyautogui.size()

        # Czy akcje są wykonywane (można wyłączyć w trakcie działania programu)
        self.wlaczone = True
        self.przycisk_wcisniety = False

        self.akcje = {
            "scroll_up": self.scroll_up,
            "scroll_down": self.scroll_down,
            "volume_up": self.volume_up,
            "volume_down": self.volume_down,
            "pause_media": self.pause_media,
            "screenshot": self.screenshot,
            "next_slide": self.next_slide,
            "previous_slide": self.previous_slide,
            "mouse_down": self.mouse_down,
            "mouse_up": self.mouse_up,
        }

        print(f"System Actions zainicjalizowany dla systemu: {self.system}")
        print(f"Rozdzielczość ekranu: {self.screen_width}x{self.screen_height}")

    def wykonaj(self, nazwa):
        """
        Wykonuje akcję o podanej nazwie.

        Returns:
            bool: True, jeśli akcja została wykonana
        """
        if not self.wlaczone and nazwa != "mouse_up":
            return False
        akcja = self.akcje.get(nazwa)
        if akcja is None:
            return False
        try:
            akcja()
            print(f"Wykonano akcję: {self.OPISY.get(nazwa, nazwa)}")
            return True
        except pyautogui.FailSafeException:
            self._failsafe()
        except Exception as e:
            print(f"Błąd podczas wykonywania akcji '{nazwa}': {e}")
        return False

    def _failsafe(self):
        """Fizyczna mysz w rogu ekranu - akcje zostają wyłączone (bez zamykania programu)."""
        self.wlaczone = False
        if self.przycisk_wcisniety:
            # Przycisk nie może zostać wciśnięty w systemie - puszczenie mimo FAILSAFE
            pyautogui.FAILSAFE = False
            try:
                pyautogui.mouseUp()
            finally:
                pyautogui.FAILSAFE = True
            self.przycisk_wcisniety = False
        print("FAILSAFE: mysz w rogu ekranu - akcje wyłączone. Włącz ponownie klawiszem A.")

    def volume_up(self):
        """Zwiększa głośność systemową"""
        pyautogui.press('volumeup')

    def volume_down(self):
        """Zmniejsza głośność systemową"""
        pyautogui.press('volumedown')

    def pause_media(self):
        """Pauzuje/wznawia odtwarzanie mediów"""
        pyautogui.press('playpause')

    def screenshot(self):
        """Robi zrzut ekranu"""
        if self.system == "Darwin":
            pyautogui.hotkey('command', 'shift', '3')
        elif self.system == "Windows":
            pyautogui.hotkey('win', 'printscreen')
        else:
            pyautogui.press('printscreen')

    def next_slide(self):
        """Następny slajd (strzałka w prawo - prezentacje, zdjęcia, PDF)"""
        pyautogui.press('right')

    def previous_slide(self):
        """Poprzedni slajd (strzałka w lewo)"""
        pyautogui.press('left')

    def scroll_up(self):
        """Przewija w górę"""
        pyautogui.scroll(100)

    def scroll_down(self):
        """Przewija w dół"""
        pyautogui.scroll(-100)

    def mouse_down(self):
        """Wciśnięcie lewego przycisku myszy (początek kliknięcia lub przeciągania)"""
        if not self.przycisk_wcisniety:
            pyautogui.mouseDown()
            self.przycisk_wcisniety = True

    def mouse_up(self):
        """Puszczenie lewego przycisku myszy"""
        if self.przycisk_wcisniety:
            pyautogui.mouseUp()
            self.przycisk_wcisniety = False

    def move_mouse(self, norm_x, norm_y):
        """
        Przesuwa kursor myszy na podstawie znormalizowanych współrzędnych

        Args:
            norm_x: Znormalizowana współrzędna X (0-1)
            norm_y: Znormalizowana współrzędna Y (0-1)
        """
        if not self.wlaczone:
            return
        # Konwersja na pozycję ekranu z marginesem od krawędzi
        m = self.MARGINES
        screen_x = min(max(int(norm_x * self.screen_width), m), self.screen_width - 1 - m)
        screen_y = min(max(int(norm_y * self.screen_height), m), self.screen_height - 1 - m)
        try:
            # Bez animacji - wygładzanie ruchu realizuje MouseMode
            pyautogui.moveTo(screen_x, screen_y)
        except pyautogui.FailSafeException:
            self._failsafe()

    def zwolnij(self):
        """Puszcza przycisk myszy, jeśli jest wciśnięty (np. przy zamykaniu programu)."""
        try:
            self.mouse_up()
        except Exception:
            self.przycisk_wcisniety = False
