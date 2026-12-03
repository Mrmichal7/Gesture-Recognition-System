# Etap 5 – akcje systemowe i integracja (KM4, 23.12.2026)

System rozpoznawania gestów dłoni w czasie rzeczywistym do interakcji z komputerem
Zespół: Filip Adamczyk, Michał Jurczak, Szymon Barański

Wersja dla: Python 3.14, MediaPipe 1.2.0 · gałąź `akcje-systemowe`

## Zawartość

| Plik | Status | Opis |
|---|---|---|
| `main.py` | **nowy** | Pełna aplikacja: detekcja → gesty → decyzja → akcja w systemie; tryb pełny i tryb prezentacji |
| `tryb_prezentacji.py` | **nowy** | Tryb prezentacji: wskazanie palcem i przesunięcie dłoni (progi względem wielkości dłoni) |
| `action_controller.py` | **nowy** | Decyduje, *kiedy* gest wywołuje akcję (przytrzymanie, powtarzanie, tryb myszy) |
| `system_actions.py` | **zmieniony** | Akcje po nazwie, kliknięcie/przeciąganie, slajdy, bez opóźnień, obsługa FAILSAFE |
| `demo_gestow.py` | zmieniony | Legenda zgodna z nowym układem gestów (otwarta dłoń neutralna) |
| `dynamic_gestures.py`, `gesture_recognizer.py`, `hand_detector.py`, `test_skutecznosci.py` | bez zmian | |

## Uruchomienie

```
python main.py
```

**Akcje wykonują się naprawdę** – przewijanie, głośność, kliknięcia, zrzuty ekranu.

- `A` – włącz/wyłącz akcje (okno podglądu musi być aktywne)
- `Q` – wyjście
- fizyczna mysz w rogu ekranu – akcje wyłączone (zabezpieczenie PyAutoGUI)

Na początku `main.py`: `KAMERA`, `ZAMIEN_REKI`, `PEWNOSC`, `AKCJE_NA_STARCIE`.

## Układ gestów

| Gest | Akcja | Wykonanie |
|---|---|---|
| 1 palec | kursor myszy | ciągle |
| Szczypnięcie (w trybie myszy) | kliknięcie; przytrzymanie = przeciąganie | wciśnięcie przy szczypnięciu, puszczenie przy rozwarciu |
| Victory / 3 palce | przewijanie w górę / w dół | po 0,2 s, potem co 0,15 s |
| Kciuk w górę / w dół | głośność + / − | po 0,2 s, potem co 0,15 s |
| Pięść | pauza / wznowienie | przytrzymanie 0,5 s (kółko) |
| OK | zrzut ekranu | przytrzymanie 0,5 s (kółko) |
| Przesunięcie w prawo / lewo | strzałka → / ← (slajdy, zdjęcia, PDF) | od razu, ruch musi skończyć się w strefie po swojej stronie |
| Otwarta dłoń | **brak – gest neutralny** | |

**Zmiany względem wcześniejszych założeń i uzasadnienie:**
- *Otwarta dłoń nie wywołuje już „następnego utworu”.* To naturalna pozycja spoczynkowa,
  pozycja przesunięcia i stan przejściowy między gestami – powodowała przypadkowe akcje.
  Przełączanie przejęło przesunięcie dłoni.
- *Gesty jednorazowe wymagają przytrzymania 0,5 s.* Pojedyncze przejściowe rozpoznanie
  (np. pięść przy zamykaniu dłoni) nie wywołuje akcji; szybki ruch dłoni przerywa odliczanie.
- *Gesty ciągłe startują po 0,2 s* – gest „przelatujący” podczas zmiany ułożenia dłoni nie przewija.
- *W trybie myszy gesty statyczne są ignorowane* – szczypnięcie klasyfikator widzi jako pięść.

## Przesunięcie – strefy kadru

Kadr jest podzielony na trzy strefy (przerywane linie przy otwartej dłoni):
lewa (x < 40%), środkowa i prawa (x > 60%).

- przesunięcie w prawo musi **skończyć się w prawej strefie**, w lewo – w lewej,
- powrót ręki do środka po przesunięciu kończy się w pasie środkowym, więc **nie cofa slajdu**,
- kilka slajdów do przodu: ruch w prawo → powrót do środka → ruch w prawo,
- cofnięcie slajdu: ruch od prawej strony aż do lewej strefy (albo ze środka w lewo).

Szerokość pasa środkowego: `SwipeDetector.STREFA_SRODKA = 0.10` w `dynamic_gestures.py`.
Powrót „z przestrzeleniem” za lewą linię jest traktowany jako cofnięcie – wtedy można zwiększyć tę wartość.

## Kursor – czubek palca

Kursor wskazuje **czubek palca wskazującego**. Pozycja = podstawa palca + przesunięcie do czubka:
ruch całej dłoni przesuwa kursor natychmiast, a samo zginanie palca jest wygładzane
(`MouseMode.SLEDZENIE_PALCA = 0.12`). Gdy kciuk zbliża się do palca, przesunięcie jest
zamrażane (żółta kropka „kursor zatrzymany”) – kliknięcie trafia tam, gdzie celowano.

Test (palec zgina się przy szczypnięciu o 0,28 wysokości ekranu):

| Ustawienie | Ruch kursora przy szybkim szczypnięciu | Opóźnienie przy samym zginaniu palca |
|---|---|---|
| kursor wprost na czubku | 0,278 | brak |
| poprzednio (podstawa palca) | 0 – ale kursor nie na czubku | – |
| **0,12 (domyślnie)** | **0,019 (ok. 20 px)** | ok. 0,7 s |
| 0,06 | 0,010 | ok. 1,3 s |
| 0,20 | 0,030 | ok. 0,5 s |

Strefa aktywna została przesunięta w górę (`STREFA = (0.20, 0.10, 0.80, 0.60)`), bo czubek
palca jest wyżej niż jego podstawa.

## Tryb prezentacji

```
python main.py --prezentacja
```

albo klawisz `P` w trakcie działania (okno podglądu musi być aktywne). W tym trybie działa
**wyłącznie przełączanie slajdów** – mysz, przewijanie, głośność, pauza i zrzut ekranu są wyłączone.

| Gest | Akcja |
|---|---|
| Palec wskazujący poziomo w prawo, przytrzymany 0,5 s (kółko) | następny slajd |
| Palec wskazujący poziomo w lewo, przytrzymany 0,5 s | poprzedni slajd |
| Przesunięcie otwartej dłoni w prawo | następny slajd |
| Przesunięcie otwartej dłoni w lewo | poprzedni slajd |

**Wskazanie palcem** – najpewniejszy sposób: prawie nie występuje przypadkiem podczas mówienia.
Palec ułożony poziomo (do 35° od poziomu), środkowy, serdeczny i mały zgięte.
Warunki są niezależne od obrotu dłoni.

**Przesunięcie** – inaczej niż w trybie pełnym:
- progi w **szerokościach dłoni**, nie w procentach kadru – działa tak samo z bliska i z kilku metrów
  (ruch ≥ 2 szerokości dłoni w 0,5 s, koniec ≥ 1,5 szerokości od pozycji spoczynkowej),
- **pozycja spoczynkowa** = miejsce, w którym dłoń ostatnio się zatrzymała (szara linia) –
  prowadzący może stać w dowolnym miejscu kadru,
- po przesunięciu kierunek przeciwny jest zablokowany, dopóki dłoń nie wróci do pozycji
  spoczynkowej („czekam na powrót ręki”) – powrót ręki nie cofa slajdu,
- gestykulacja podczas mówienia (krótkie lub wolne ruchy) nie przełącza slajdów.

Przy starcie z `--prezentacja` pewność detekcji wynosi 0,5 (`PEWNOSC_PREZENTACJI`), bo dłoń
z kilku metrów jest na obrazie mała.

**Wskazówki:** kamera (np. telefon na statywie) skierowana na miejsce, w którym stoi prowadzący;
w kadrze najlepiej od pasa w górę. Slajdy przełączają się w oknie, które jest aktywne –
przed prezentacją kliknij w okno PowerPointa / PDF.

Test na danych syntetycznych (dłoń z bliska i 3× mniejsza, prowadzący przy krawędzi kadru):
przesunięcia w obie strony rozpoznane; powrót ręki, powrót z przestrzeleniem, krótkie i wolne
ruchy – bez przełączenia; wskazanie 0,5 s – jedno przełączenie, także przy dłuższym trzymaniu.

## Architektura

```
kamera → hand_detector → gesture_recognizer ─┐
                       → dynamic_gestures ───┼→ action_controller → system_actions (PyAutoGUI)
                         (mysz, przesunięcie)┘
```

`action_controller.py` nie wykonuje akcji – zwraca ich nazwy. Dzięki temu logikę czasową
(przytrzymanie, powtarzanie, wstrzymywanie) można testować bez kamery i bez ekranu.

## Poprawka wydajności w `system_actions.py`

Oryginał ustawiał `pyautogui.PAUSE = 0.05` (50 ms przerwy po każdej operacji) i przesuwał
kursor z `duration=0.05` (kolejne 50 ms). W trybie myszy kursor jest przesuwany w każdej
klatce, więc pętla zwolniłaby do ok. 10 FPS. Teraz `PAUSE = 0`, ruch bez animacji –
wygładzanie zapewnia `MouseMode`.

## Testy (bez kamery)

- `action_controller`: opóźnienie gestów ciągłych, przytrzymanie, przerwanie ruchem,
  ignorowanie gestów w trybie myszy, puszczenie przycisku po utracie dłoni – poprawne.
- Pełny przebieg `main.py` na symulowanej kamerze (11 etapów: mysz, klik, przewijanie,
  pauza, slajd, głośność, gest neutralny, krótkie OK): wszystkie akcje zgodne z oczekiwaniami;
  otwarta dłoń i OK przytrzymane 0,3 s nie wywołały akcji.
- FAILSAFE przy wciśniętym przycisku: przycisk puszczony, akcje wyłączone, program działa dalej.

**Znane zachowanie:** po zmianie gestu ciągłego na inny może wykonać się jeszcze jedno
powtórzenie poprzedniej akcji – bufor stabilizujący trzyma poprzedni gest przez 2–3 klatki.

## Do sprawdzenia na kamerze

1. Mysz: płynność kursora, czy kliknięcie nie przesuwa kursora, przeciąganie okna.
2. Przewijanie i głośność: czy nie startują przypadkiem przy zmianie gestu.
3. Pięść i OK: czy 0,5 s przytrzymania to dobry czas.
4. Slajdy: otwórz prezentację lub PDF i przełączaj przesunięciem.
