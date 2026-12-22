"""
Objekterkennung-Modul.

Dieses Modul erkennt Objekte im Screenshot:
- UI-Elemente (Buttons, Inventar-Slots) via Template-Matching
- Ressourcen (Erze, Pflanzen) via Farberkennung
- Gebäude via Konturerkennung

Wie Objekterkennung funktioniert:
================================

1. TEMPLATE-MATCHING:
   - Du hast ein kleines Bild (Template), z.B. einen Button
   - OpenCV schiebt dieses Template über den Screenshot
   - An jeder Position wird berechnet wie ähnlich die Pixel sind
   - Hohe Ähnlichkeit = Match gefunden

2. FARBERKENNUNG:
   - Konvertiere Bild zu HSV (Hue, Saturation, Value)
   - HSV ist besser als RGB weil Helligkeit separat ist
   - Definiere einen Farbbereich (z.B. Orange für Eisen)
   - Finde alle Pixel in diesem Bereich

3. KONTURERKENNUNG:
   - Finde Kanten im Bild (Übergänge zwischen Farben)
   - Verbinde Kanten zu geschlossenen Formen
   - Analysiere die Formen (Größe, Form, Position)
"""

import cv2
import numpy as np
from dataclasses import dataclass
from pathlib import Path
from .capture import Screenshot


@dataclass
class Detection:
    """
    Repräsentiert ein erkanntes Objekt.

    Attribute:
        type: Art des Objekts ("iron_ore", "button", etc.)
        x: X-Koordinate (Mittelpunkt)
        y: Y-Koordinate (Mittelpunkt)
        width: Breite des Objekts
        height: Höhe des Objekts
        confidence: Wie sicher sind wir (0.0 - 1.0)
        metadata: Zusätzliche Informationen
    """
    type: str
    x: int
    y: int
    width: int
    height: int
    confidence: float
    metadata: dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    @property
    def center(self) -> tuple[int, int]:
        """Gibt den Mittelpunkt zurück."""
        return (self.x, self.y)

    @property
    def bounds(self) -> tuple[int, int, int, int]:
        """Gibt die Grenzen zurück (x1, y1, x2, y2)."""
        half_w = self.width // 2
        half_h = self.height // 2
        return (
            self.x - half_w,
            self.y - half_h,
            self.x + half_w,
            self.y + half_h
        )


class ObjectDetector:
    """
    Hauptklasse für Objekterkennung.

    Kombiniert verschiedene Erkennungsmethoden:
    - Template-Matching für UI
    - Farberkennung für Ressourcen
    - Konturerkennung für Gebäude
    """

    def __init__(self, templates_dir: Path = None, color_ranges: dict = None):
        """
        Initialisiert den Detektor.

        Args:
            templates_dir: Ordner mit Template-Bildern
            color_ranges: Dictionary mit Farbbereichen für Ressourcen
        """
        self.templates_dir = templates_dir
        self.templates: dict[str, np.ndarray] = {}
        self.color_ranges = color_ranges or {}

        # Templates laden wenn Ordner existiert
        if templates_dir and templates_dir.exists():
            self._load_templates()

    def _load_templates(self):
        """
        Lädt alle Template-Bilder aus dem Ordner.

        Dateiname wird zum Template-Namen:
        - iron_ore.png -> "iron_ore"
        - inventory_slot.png -> "inventory_slot"
        """
        for file in self.templates_dir.glob("*.png"):
            name = file.stem  # Dateiname ohne Endung
            template = cv2.imread(str(file), cv2.IMREAD_COLOR)
            if template is not None:
                self.templates[name] = template
                print(f"Template geladen: {name}")

    def find_template(
        self,
        screenshot: Screenshot,
        template_name: str,
        threshold: float = 0.8
    ) -> list[Detection]:
        """
        Sucht ein Template im Screenshot.

        Args:
            screenshot: Der Screenshot zum Durchsuchen
            template_name: Name des Templates
            threshold: Minimale Übereinstimmung (0.0 - 1.0)

        Returns:
            Liste von Detections wo das Template gefunden wurde

        Wie es funktioniert:
        1. cv2.matchTemplate() berechnet Ähnlichkeit an jeder Position
        2. Das Ergebnis ist eine "Heatmap" der Ähnlichkeiten
        3. Wir finden alle Positionen über dem Threshold
        4. Überlappende Treffer werden zusammengeführt
        """
        if template_name not in self.templates:
            return []

        template = self.templates[template_name]
        template_h, template_w = template.shape[:2]

        # Template-Matching durchführen
        # TM_CCOEFF_NORMED: Normalisierte Kreuzkorrelation (-1 bis 1)
        result = cv2.matchTemplate(
            screenshot.image,
            template,
            cv2.TM_CCOEFF_NORMED
        )

        # Alle Positionen über Threshold finden
        locations = np.where(result >= threshold)

        detections = []
        for pt in zip(*locations[::-1]):  # locations gibt (y,x), wir brauchen (x,y)
            x, y = pt
            confidence = result[y, x]

            # Mittelpunkt berechnen
            center_x = x + template_w // 2
            center_y = y + template_h // 2

            detections.append(Detection(
                type=template_name,
                x=center_x,
                y=center_y,
                width=template_w,
                height=template_h,
                confidence=float(confidence)
            ))

        # Überlappende Detections zusammenführen (Non-Maximum Suppression)
        return self._non_max_suppression(detections)

    def find_by_color(
        self,
        screenshot: Screenshot,
        color_name: str
    ) -> list[Detection]:
        """
        Findet Objekte anhand ihrer Farbe.

        Args:
            screenshot: Der Screenshot
            color_name: Name der Farbe (muss in color_ranges definiert sein)

        Returns:
            Liste von Detections

        Wie Farberkennung funktioniert:
        1. Bild von BGR zu HSV konvertieren
        2. Maske erstellen: Pixel im Farbbereich = Weiß, Rest = Schwarz
        3. Konturen in der Maske finden
        4. Konturen zu Detections umwandeln
        """
        if color_name not in self.color_ranges:
            return []

        color_range = self.color_ranges[color_name]
        lower = np.array(color_range["lower"])
        upper = np.array(color_range["upper"])

        # BGR zu HSV konvertieren
        hsv = cv2.cvtColor(screenshot.image, cv2.COLOR_BGR2HSV)

        # Maske erstellen
        mask = cv2.inRange(hsv, lower, upper)

        # Rauschen entfernen durch Morphologie-Operationen
        # Erosion entfernt kleine Punkte, Dilation füllt Löcher
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.erode(mask, kernel, iterations=1)
        mask = cv2.dilate(mask, kernel, iterations=2)

        # Konturen finden
        contours, _ = cv2.findContours(
            mask,
            cv2.RETR_EXTERNAL,  # Nur äußere Konturen
            cv2.CHAIN_APPROX_SIMPLE  # Komprimierte Darstellung
        )

        detections = []
        for contour in contours:
            # Zu kleine Konturen ignorieren (Rauschen)
            area = cv2.contourArea(contour)
            if area < 100:  # Mindestgröße in Pixeln
                continue

            # Bounding Box berechnen
            x, y, w, h = cv2.boundingRect(contour)

            # Mittelpunkt
            center_x = x + w // 2
            center_y = y + h // 2

            # Confidence basierend auf Größe (größer = wahrscheinlicher echt)
            confidence = min(1.0, area / 5000)

            detections.append(Detection(
                type=color_name,
                x=center_x,
                y=center_y,
                width=w,
                height=h,
                confidence=confidence,
                metadata={"area": area}
            ))

        return detections

    def find_all(self, screenshot: Screenshot) -> dict[str, list[Detection]]:
        """
        Führt alle Erkennungen auf einmal durch.

        Returns:
            Dictionary mit Erkennungstyp -> Liste von Detections
        """
        results = {}

        # Alle Templates suchen
        for template_name in self.templates:
            detections = self.find_template(screenshot, template_name)
            if detections:
                results[template_name] = detections

        # Alle Farben suchen
        for color_name in self.color_ranges:
            detections = self.find_by_color(screenshot, color_name)
            if detections:
                results[color_name] = detections

        return results

    def _non_max_suppression(
        self,
        detections: list[Detection],
        overlap_threshold: float = 0.5
    ) -> list[Detection]:
        """
        Entfernt überlappende Detections.

        Wenn mehrere Detections sich überlappen, behalten wir
        nur die mit der höchsten Confidence.

        Dies ist wichtig weil Template-Matching oft mehrere
        Treffer für das gleiche Objekt findet.
        """
        if len(detections) <= 1:
            return detections

        # Nach Confidence sortieren (höchste zuerst)
        detections = sorted(detections, key=lambda d: d.confidence, reverse=True)

        keep = []
        while detections:
            # Beste Detection behalten
            best = detections.pop(0)
            keep.append(best)

            # Überlappende entfernen
            detections = [
                d for d in detections
                if self._iou(best, d) < overlap_threshold
            ]

        return keep

    def _iou(self, det1: Detection, det2: Detection) -> float:
        """
        Berechnet Intersection over Union (IoU) zwischen zwei Detections.

        IoU = Überlappende Fläche / Gesamte Fläche

        Wert zwischen 0 (keine Überlappung) und 1 (identisch).
        """
        x1_1, y1_1, x2_1, y2_1 = det1.bounds
        x1_2, y1_2, x2_2, y2_2 = det2.bounds

        # Überlappungsbereich
        x1_i = max(x1_1, x1_2)
        y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2)
        y2_i = min(y2_1, y2_2)

        if x2_i < x1_i or y2_i < y1_i:
            return 0.0  # Keine Überlappung

        intersection = (x2_i - x1_i) * (y2_i - y1_i)

        area1 = det1.width * det1.height
        area2 = det2.width * det2.height
        union = area1 + area2 - intersection

        return intersection / union if union > 0 else 0.0


# Beispiel zur Verwendung
if __name__ == "__main__":
    from .capture import ScreenCapture

    print("Teste Objekterkennung...")

    # Farbbereiche für Satisfactory-Ressourcen
    color_ranges = {
        "iron_ore": {
            "lower": (5, 100, 100),
            "upper": (20, 255, 255)
        }
    }

    capture = ScreenCapture()
    detector = ObjectDetector(color_ranges=color_ranges)

    screenshot = capture.grab()
    detections = detector.find_by_color(screenshot, "iron_ore")

    print(f"Gefunden: {len(detections)} mögliche Eisenerz-Vorkommen")
    for d in detections:
        print(f"  - Position: ({d.x}, {d.y}), Confidence: {d.confidence:.2f}")
