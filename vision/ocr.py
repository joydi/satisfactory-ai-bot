"""
Texterkennung (OCR) Modul.

OCR = Optical Character Recognition = Optische Zeichenerkennung

Dieses Modul liest Text aus Screenshots:
- Item-Namen im Inventar
- Menü-Texte
- Ressourcen-Anzeigen
- Benachrichtigungen

Wie OCR funktioniert:
====================

1. VORVERARBEITUNG:
   - Bild in Graustufen konvertieren
   - Kontrast erhöhen (Text soll sich abheben)
   - Optional: Binarisierung (nur Schwarz und Weiß)

2. TEXTERKENNUNG:
   - Das OCR-Modell analysiert Pixelmuster
   - Es erkennt Buchstabenformen
   - Es kombiniert Buchstaben zu Wörtern

3. NACHVERARBEITUNG:
   - Rechtschreibkorrektur
   - Filtern von Unsinn-Ergebnissen
   - Confidence-Bewertung
"""

import cv2
import numpy as np
from dataclasses import dataclass


@dataclass
class TextDetection:
    """
    Repräsentiert erkannten Text.

    Attribute:
        text: Der erkannte Text
        x: X-Koordinate (obere linke Ecke)
        y: Y-Koordinate (obere linke Ecke)
        width: Breite des Textbereichs
        height: Höhe des Textbereichs
        confidence: Wie sicher ist die Erkennung (0.0 - 1.0)
    """
    text: str
    x: int
    y: int
    width: int
    height: int
    confidence: float


class TextReader:
    """
    Klasse für Texterkennung mit EasyOCR.

    EasyOCR ist einfacher zu verwenden als Tesseract und
    funktioniert besser mit Spielgrafik.

    Verwendung:
        reader = TextReader()
        texts = reader.read(screenshot)
        for t in texts:
            print(f"Gefunden: {t.text} bei ({t.x}, {t.y})")
    """

    def __init__(self, languages: list[str] = None):
        """
        Initialisiert den TextReader.

        Args:
            languages: Liste der Sprachen. Default: ["en"] (Englisch)
                      Satisfactory ist auf Englisch, also brauchen wir
                      normalerweise nur Englisch.

        Hinweis: Der erste Aufruf lädt das OCR-Modell, was einige
        Sekunden dauern kann.
        """
        self.languages = languages or ["en"]
        self._reader = None  # Lazy loading

    def _get_reader(self):
        """
        Lädt den EasyOCR Reader bei Bedarf (Lazy Loading).

        Lazy Loading bedeutet: Wir laden das Modell erst wenn
        es wirklich gebraucht wird. Das spart Speicher wenn
        OCR nicht verwendet wird.
        """
        if self._reader is None:
            import easyocr
            # gpu=False weil GPU-Setup kompliziert sein kann
            # Für bessere Performance: gpu=True wenn CUDA installiert
            self._reader = easyocr.Reader(self.languages, gpu=False)
        return self._reader

    def read(
        self,
        image: np.ndarray,
        preprocess: bool = True
    ) -> list[TextDetection]:
        """
        Liest Text aus einem Bild.

        Args:
            image: Das Bild als numpy-Array (BGR oder Graustufen)
            preprocess: Ob Vorverarbeitung angewendet werden soll

        Returns:
            Liste von TextDetection-Objekten
        """
        # Vorverarbeitung für bessere Erkennung
        if preprocess:
            image = self._preprocess(image)

        # OCR durchführen
        reader = self._get_reader()
        results = reader.readtext(image)

        detections = []
        for (bbox, text, confidence) in results:
            # bbox ist [[x1,y1], [x2,y1], [x2,y2], [x1,y2]]
            x1 = int(min(p[0] for p in bbox))
            y1 = int(min(p[1] for p in bbox))
            x2 = int(max(p[0] for p in bbox))
            y2 = int(max(p[1] for p in bbox))

            detections.append(TextDetection(
                text=text,
                x=x1,
                y=y1,
                width=x2 - x1,
                height=y2 - y1,
                confidence=confidence
            ))

        return detections

    def read_region(
        self,
        image: np.ndarray,
        x: int,
        y: int,
        width: int,
        height: int
    ) -> list[TextDetection]:
        """
        Liest Text aus einem bestimmten Bildbereich.

        Schneller als das ganze Bild zu analysieren wenn
        man weiß wo der Text ist (z.B. Inventar-Bereich).
        """
        region = image[y:y+height, x:x+width]
        detections = self.read(region)

        # Koordinaten anpassen (relativ -> absolut)
        for d in detections:
            d.x += x
            d.y += y

        return detections

    def find_text(
        self,
        image: np.ndarray,
        search_text: str,
        case_sensitive: bool = False
    ) -> TextDetection | None:
        """
        Sucht nach einem bestimmten Text im Bild.

        Args:
            image: Das Bild
            search_text: Der gesuchte Text
            case_sensitive: Groß/Kleinschreibung beachten?

        Returns:
            Die TextDetection wenn gefunden, sonst None
        """
        detections = self.read(image)

        for d in detections:
            text = d.text if case_sensitive else d.text.lower()
            search = search_text if case_sensitive else search_text.lower()

            if search in text:
                return d

        return None

    def _preprocess(self, image: np.ndarray) -> np.ndarray:
        """
        Bereitet das Bild für bessere OCR-Ergebnisse vor.

        Schritte:
        1. Graustufen (wenn nicht schon)
        2. Kontrast erhöhen (CLAHE)
        3. Leichte Schärfung

        CLAHE = Contrast Limited Adaptive Histogram Equalization
        Das verbessert den Kontrast lokal, was bei ungleichmäßiger
        Beleuchtung hilft.
        """
        # Zu Graustufen konvertieren wenn nötig
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # CLAHE anwenden für besseren Kontrast
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)

        # Leichte Schärfung
        kernel = np.array([
            [0, -1, 0],
            [-1, 5, -1],
            [0, -1, 0]
        ])
        sharpened = cv2.filter2D(enhanced, -1, kernel)

        return sharpened


class GameTextReader(TextReader):
    """
    Spezialisierter TextReader für Satisfactory.

    Kennt typische Textpositionen und Formate im Spiel.
    """

    # Typische Bildschirmbereiche in Satisfactory (relativ zur Auflösung)
    REGIONS = {
        "inventory": (0.7, 0.2, 0.3, 0.6),   # Rechts, Mitte
        "hotbar": (0.3, 0.9, 0.4, 0.1),      # Unten, Mitte
        "notifications": (0.0, 0.0, 0.3, 0.3), # Oben links
        "tooltip": (0.4, 0.4, 0.2, 0.2),     # Mitte (bei Hover)
    }

    def read_inventory(self, image: np.ndarray) -> list[TextDetection]:
        """Liest Text aus dem Inventar-Bereich."""
        h, w = image.shape[:2]
        rx, ry, rw, rh = self.REGIONS["inventory"]
        return self.read_region(
            image,
            int(w * rx), int(h * ry),
            int(w * rw), int(h * rh)
        )

    def read_hotbar(self, image: np.ndarray) -> list[TextDetection]:
        """Liest Text aus der Hotbar."""
        h, w = image.shape[:2]
        rx, ry, rw, rh = self.REGIONS["hotbar"]
        return self.read_region(
            image,
            int(w * rx), int(h * ry),
            int(w * rw), int(h * rh)
        )

    def read_tooltip(self, image: np.ndarray) -> TextDetection | None:
        """
        Versucht einen Tooltip zu lesen (erscheint bei Hover).

        Returns:
            Den Tooltip-Text oder None wenn keiner sichtbar.
        """
        h, w = image.shape[:2]
        rx, ry, rw, rh = self.REGIONS["tooltip"]

        detections = self.read_region(
            image,
            int(w * rx), int(h * ry),
            int(w * rw), int(h * rh)
        )

        # Tooltip ist normalerweise der Text mit höchster Confidence
        if detections:
            return max(detections, key=lambda d: d.confidence)
        return None


# Beispiel zur Verwendung
if __name__ == "__main__":
    from .capture import ScreenCapture

    print("Teste Texterkennung...")
    print("(Das erste Mal dauert es etwas, weil das Modell geladen wird)")

    capture = ScreenCapture()
    reader = TextReader()

    screenshot = capture.grab()
    texts = reader.read(screenshot.image)

    print(f"\nGefunden: {len(texts)} Texte")
    for t in texts:
        if t.confidence > 0.5:  # Nur sichere Ergebnisse
            print(f"  '{t.text}' bei ({t.x}, {t.y}) - {t.confidence:.0%}")
