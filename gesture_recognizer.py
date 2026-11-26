"""
Moduł rozpoznawania gestów dłoni
"""

import math


class GestureRecognizer:
    """Klasa rozpoznająca gesty dłoni z obsługą prawej i lewej ręki oraz dynamicznymi progami"""
    
    def __init__(self):
        """Inicjalizacja rozpoznawacza gestów"""
        self.gesture_buffer = []
        self.buffer_size = 5
        self.previous_gesture = "Brak gestu"
    
    def _calculate_hand_scale(self, landmarks):
        """
        Oblicza skalę dłoni na podstawie odległości nadgarstek-środkowy MCP.
        Ta odległość jest stabilna i dobrze reprezentuje rozmiar dłoni na obrazie.
        
        Returns:
            float: Skala dłoni w pikselach (typowo 80-200px w zależności od odległości)
        """
        wrist = landmarks[0]       # Nadgarstek
        middle_mcp = landmarks[9]  # Podstawa środkowego palca
        
        hand_scale = self._calculate_distance(wrist, middle_mcp)
        
        # Minimalny rozmiar zabezpieczający przed dzieleniem przez małe wartości
        return max(hand_scale, 30.0)
    
    def recognize_gesture(self, landmarks, hand_type="Right"):
        """
        Główna metoda rozpoznająca gest na podstawie punktów dłoni
        
        Args:
            landmarks: Lista punktów kluczowych dłoni
            hand_type: Typ dłoni - "Right" lub "Left"
            
        Returns:
            str: Nazwa rozpoznanego gestu
        """
        # Oblicz skalę dłoni dla dynamicznych progów
        hand_scale = self._calculate_hand_scale(landmarks)
        
        fingers_up = self._count_fingers_up(landmarks, hand_type, hand_scale)
        fingers_status = self._get_fingers_status(landmarks, hand_type, hand_scale)
        hand_openness = self._calculate_hand_openness(landmarks, hand_scale)
        thumb_index_distance = self._calculate_distance(landmarks[4], landmarks[8])
        
        gesture = "Brak gestu"
        
        # === ROZPOZNAWANIE GESTÓW ===
        
        # 1. PIĘŚĆ (0 palców) - Pauza
        if fingers_up == 0 and hand_openness < 0.35:
            gesture = "Piesc"
        
        # 2. OTWARTA DŁOŃ (5 palców) - Next
        # Zmniejszone progi dla lepszego działania z daleka
        elif (fingers_up == 5 and hand_openness > 0.5) or (fingers_up == 4 and hand_openness > 0.6):
            gesture = "Otwarta dlon"
        
        # 3. KCIUK W GÓRĘ - Volume up
        elif self._is_thumbs_up(landmarks, fingers_status, hand_scale):
            gesture = "Kciuk w gore"
        
        # 4. KCIUK W DÓŁ - Volume down
        elif self._is_thumbs_down(landmarks, fingers_status, hand_scale):
            gesture = "Kciuk w dol"
        
        # 5. TRZY PALCE (wskazujący + środkowy + serdeczny) - Scroll down
        elif self._is_three_fingers(landmarks, fingers_status):
            gesture = "Trzy palce"
        
        # 6. DWA PALCE Victory - Scroll up
        elif fingers_up == 2 and self._is_victory_sign(landmarks, fingers_status):
            gesture = "Victory"
        
        # 7. OK SIGN (kciuk + wskazujący tworzą okrąg) - Screenshot
        elif self._is_ok_sign(landmarks, thumb_index_distance, fingers_status, hand_scale):
            gesture = "OK Sign"
        
        # 8. JEDEN PALEC (wskazujący) - Sterowanie myszką
        elif self._is_index_finger_only(landmarks, fingers_status, hand_scale):
            gesture = "Jeden palec"
        
        # Stabilizacja gestu za pomocą bufora
        gesture = self._stabilize_gesture(gesture)
        
        return gesture
    
    def _count_fingers_up(self, landmarks, hand_type="Right", hand_scale=100.0):
        """
        Zlicza liczbę wyprostowanych palców z dynamicznymi progami
        
        Args:
            landmarks: Lista punktów kluczowych dłoni
            hand_type: Typ dłoni - nieużywany od poprawki kciuka, zachowany dla zgodności
            hand_scale: Skala dłoni do normalizacji progów
        """
        fingers_up = 0
        tip_ids = [4, 8, 12, 16, 20]
        pip_ids = [3, 6, 10, 14, 18]
        
        # Dynamiczne progi jako procent rozmiaru dłoni
        finger_threshold = hand_scale * 0.15  # ~15% rozmiaru dłoni dla palców

        # Kciuk - warunek niezależny od ręki i orientacji dłoni
        if self._is_thumb_extended(landmarks, hand_scale):
            fingers_up += 1
        
        # Pozostałe palce - dynamiczny próg
        for i in range(1, 5):
            if landmarks[tip_ids[i]]['y'] < landmarks[pip_ids[i]]['y'] - finger_threshold:
                fingers_up += 1
        
        return fingers_up
    
    def _get_fingers_status(self, landmarks, hand_type="Right", hand_scale=100.0):
        """
        Zwraca szczegółowy status każdego palca z dynamicznymi progami
        
        Args:
            landmarks: Lista punktów kluczowych dłoni
            hand_type: Typ dłoni - nieużywany od poprawki kciuka, zachowany dla zgodności
            hand_scale: Skala dłoni do normalizacji progów
        """
        fingers = []
        tip_ids = [4, 8, 12, 16, 20]
        pip_ids = [3, 6, 10, 14, 18]
        
        # Dynamiczne progi
        finger_threshold = hand_scale * 0.15

        # Kciuk - warunek niezależny od ręki i orientacji dłoni
        fingers.append(self._is_thumb_extended(landmarks, hand_scale))
        
        # Pozostałe palce
        for i in range(1, 5):
            fingers.append(landmarks[tip_ids[i]]['y'] < landmarks[pip_ids[i]]['y'] - finger_threshold)
        
        return fingers
    
    def _is_thumb_extended(self, landmarks, hand_scale=100.0):
        """
        Sprawdza czy kciuk jest wyprostowany (odchylony od dłoni).

        Kierunek "na zewnątrz dłoni" wyznaczany jest z dłoni, a nie z typu ręki:
        wektor od podstawy małego palca (punkt 17) do podstawy palca
        wskazującego (punkt 5) zawsze wskazuje stronę kciuka - niezależnie od
        tego, czy do kamery zwrócone jest wnętrze czy grzbiet dłoni, oraz od
        obrotu dłoni (np. kciuk w górę przy dłoni ustawionej bokiem).

        Kciuk jest wyprostowany, gdy jego czubek (4) jest przesunięty względem
        podstawy kciuka (1) w tym kierunku o co najmniej 40% skali dłoni.
        Dla dłoni ustawionej pionowo wnętrzem do kamery warunek jest
        równoważny poprzedniemu porównaniu współrzędnych x.
        """
        thumb_tip = landmarks[4]
        thumb_mcp = landmarks[1]
        index_mcp = landmarks[5]
        pinky_mcp = landmarks[17]

        # Kierunek w poprzek dłoni, w stronę kciuka (wektor jednostkowy)
        dx = index_mcp['x'] - pinky_mcp['x']
        dy = index_mcp['y'] - pinky_mcp['y']
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return False
        ux, uy = dx / length, dy / length

        # Rzut przesunięcia czubka kciuka na ten kierunek
        offset = (thumb_tip['x'] - thumb_mcp['x']) * ux + (thumb_tip['y'] - thumb_mcp['y']) * uy

        return offset > hand_scale * 0.4

    def _is_victory_sign(self, landmarks, fingers_status):
        """Sprawdza czy to znak Victory"""
        if not (fingers_status[1] and fingers_status[2]):
            return False
        if fingers_status[3] or fingers_status[4]:
            return False
        if fingers_status[0]:
            return False
        return True
    
    def _is_thumbs_up(self, landmarks, fingers_status, hand_scale=100.0):
        """Sprawdza czy to kciuk w górę z dynamicznym progiem"""
        if any(fingers_status[1:]):
            return False
        
        thumb_tip_y = landmarks[4]['y']
        thumb_mcp_y = landmarks[1]['y']
        wrist_y = landmarks[0]['y']
        
        # Dynamiczny próg - kciuk musi być wyżej o ~25% rozmiaru dłoni
        vertical_threshold = hand_scale * 0.25
        
        thumb_up = thumb_tip_y < thumb_mcp_y - vertical_threshold
        hand_vertical = wrist_y > thumb_tip_y
        return thumb_up and hand_vertical
    
    def _is_thumbs_down(self, landmarks, fingers_status, hand_scale=100.0):
        """
        Sprawdza czy to kciuk w dół z dynamicznymi progami
        """
        # Wszystkie palce oprócz kciuka zgięte
        if any(fingers_status[1:]):
            return False
        
        thumb_tip = landmarks[4]
        thumb_mcp = landmarks[1]
        thumb_ip = landmarks[3]
        wrist = landmarks[0]
        index_mcp = landmarks[5]
        
        # Dynamiczne progi
        large_threshold = hand_scale * 0.35   # ~35% dla głównego warunku
        medium_threshold = hand_scale * 0.25  # ~25% dla warunku nadgarstka
        
        # 1. Końcówka kciuka musi być NIŻEJ niż podstawa
        thumb_pointing_down = thumb_tip['y'] > thumb_mcp['y'] + large_threshold
        
        # 2. Kciuk musi być niżej niż nadgarstek
        thumb_below_wrist = thumb_tip['y'] > wrist['y'] + medium_threshold
        
        # 3. Kciuk musi być niżej niż pozostałe palce
        thumb_below_fingers = thumb_tip['y'] > index_mcp['y']
        
        # 4. Kciuk musi być "wyprostowany" w dół
        thumb_extended = thumb_tip['y'] > thumb_ip['y'] > thumb_mcp['y']
        
        return thumb_pointing_down and thumb_below_wrist and thumb_below_fingers and thumb_extended
    
    def _is_ok_sign(self, landmarks, thumb_index_distance, fingers_status, hand_scale=100.0):
        """Sprawdza czy to znak OK z dynamicznym progiem"""
        # Dynamiczny próg dla odległości kciuk-wskazujący
        distance_threshold = hand_scale * 0.4  # ~40% rozmiaru dłoni
        
        if thumb_index_distance > distance_threshold:
            return False
        if not all(fingers_status[2:5]):
            return False
        return True
    
    def _is_index_finger_only(self, landmarks, fingers_status, hand_scale=100.0):
        """
        Sprawdza czy tylko wskazujący palec jest wyprostowany z dynamicznym progiem
        """
        # Tylko wskazujący wyprostowany
        if not fingers_status[1]:
            return False
        
        # Wszystkie pozostałe zgięte
        if fingers_status[0] or fingers_status[2] or fingers_status[3] or fingers_status[4]:
            return False
        
        # Dodatkowe sprawdzenie - palec musi być MOCNO wyprostowany
        index_tip = landmarks[8]
        index_mcp = landmarks[5]
        
        # Dynamiczny próg - ~40% rozmiaru dłoni
        height_threshold = hand_scale * 0.4
        height_difference = index_mcp['y'] - index_tip['y']
        
        if height_difference < height_threshold:
            return False
        
        return True
    
    def _is_three_fingers(self, landmarks, fingers_status):
        """Sprawdza czy to trzy środkowe palce (wskazujący + środkowy + serdeczny)"""
        # Wskazujący, środkowy i serdeczny wyprostowane
        if not (fingers_status[1] and fingers_status[2] and fingers_status[3]):
            return False
        
        # Kciuk i mały palec zgięte
        if fingers_status[0] or fingers_status[4]:
            return False
        
        return True
    
    def _calculate_hand_openness(self, landmarks, hand_scale=100.0):
        """
        Oblicza jak bardzo otwarta jest dłoń - znormalizowane względem rozmiaru dłoni
        """
        palm_center = landmarks[9]
        finger_tips = [4, 8, 12, 16, 20]
        total_distance = 0
        
        for tip_id in finger_tips:
            distance = self._calculate_distance(landmarks[tip_id], palm_center)
            total_distance += distance
        
        avg_distance = total_distance / 5
        
        # Normalizacja względem rozmiaru dłoni zamiast stałej wartości 200
        # Dla otwartej dłoni średnia odległość to około 1.5x rozmiar dłoni
        openness = min(avg_distance / (hand_scale * 1.5), 1.0)
        return openness
    
    def _calculate_distance(self, point1, point2):
        """Oblicza odległość euklidesową między dwoma punktami"""
        return math.sqrt(
            (point1['x'] - point2['x'])**2 + 
            (point1['y'] - point2['y'])**2
        )
    
    def _stabilize_gesture(self, current_gesture):
        """Stabilizuje rozpoznawanie gestu używając bufora"""
        self.gesture_buffer.append(current_gesture)
        
        if len(self.gesture_buffer) > self.buffer_size:
            self.gesture_buffer.pop(0)
        
        if len(self.gesture_buffer) >= self.buffer_size:
            gesture_counts = {}
            for g in self.gesture_buffer:
                gesture_counts[g] = gesture_counts.get(g, 0) + 1
            
            most_common = max(gesture_counts, key=gesture_counts.get)
            
            if gesture_counts[most_common] >= self.buffer_size * 0.6:
                self.previous_gesture = most_common
                return most_common
        
        return self.previous_gesture
    
    def get_index_finger_position(self, landmarks):
        """
        Zwraca pozycję palca wskazującego (do sterowania myszką)
        
        Returns:
            tuple: (x, y, norm_x, norm_y) - pozycja w pikselach i znormalizowana
        """
        index_tip = landmarks[8]
        return (
            index_tip['x'], 
            index_tip['y'],
            index_tip['norm_x'],
            index_tip['norm_y']
        )