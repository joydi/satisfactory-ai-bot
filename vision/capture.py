"""
Bildschirmaufnahme-Modul.

Dieses Modul ist verantwortlich für das Aufnehmen von Screenshots.
Es unterstützt zwei Backends:
1. mss - Schnell, funktioniert unter X11
2. spectacle - Für Wayland/KDE (Fallback)

Wie es funktioniert:
1. Versuche mss (X11) zu verwenden
2. Falls das fehlschlägt, verwende spectacle (Wayland)
3. Das Bild wird als numpy-Array zurückgegeben
4. OpenCV kann dann damit arbeiten
"""

import numpy as np
import cv2
import subprocess
import tempfile
import os
from dataclasses import dataclass
from PIL import Image

# mss ist optional - funktioniert nur unter X11
try:
    import mss
    MSS_AVAILABLE = True
except ImportError:
    MSS_AVAILABLE = False


@dataclass
class Screenshot:
    """
    Container für einen Screenshot.

    Attribute:
        image: Das Bild als numpy-Array (BGR-Format für OpenCV)
        width: Breite in Pixeln
        height: Höhe in Pixeln
        timestamp: Wann der Screenshot gemacht wurde
    """
    image: np.ndarray
    width: int
    height: int
    timestamp: float

    def to_rgb(self) -> np.ndarray:
        """Konvertiert von BGR (OpenCV) zu RGB (Standard)."""
        return cv2.cvtColor(self.image, cv2.COLOR_BGR2RGB)

    def to_grayscale(self) -> np.ndarray:
        """Konvertiert zu Graustufen (für manche Erkennungen schneller)."""
        return cv2.cvtColor(self.image, cv2.COLOR_BGR2GRAY)

    def get_region(self, x: int, y: int, width: int, height: int) -> np.ndarray:
        """
        Schneidet einen Bereich aus dem Screenshot aus.

        Nützlich um nur bestimmte Teile zu analysieren,
        z.B. nur das Inventar oder die Minimap.
        """
        return self.image[y:y+height, x:x+width]


class ScreenCapture:
    """
    Klasse zum Aufnehmen von Screenshots.

    Unterstützt zwei Backends:
    - mss: Schnell, X11-basiert
    - spectacle: Wayland/KDE-kompatibel (Fallback)

    Verwendung:
        capture = ScreenCapture()
        screenshot = capture.grab()
        # screenshot.image enthält jetzt das Bild
    """

    def __init__(self, monitor_index: int = 1):
        """
        Initialisiert die Bildschirmaufnahme.

        Args:
            monitor_index: Welcher Monitor verwendet werden soll.
                          0 = Alle Monitore zusammen
                          1 = Erster Monitor (Standard)
                          2 = Zweiter Monitor, etc.
        """
        self.monitor_index = monitor_index
        self._sct = None
        self._backend = None
        self._spectacle_cmd = None

        # Versuche mss (X11) zu initialisieren
        if MSS_AVAILABLE:
            try:
                self._sct = mss.mss()
                # Teste ob Screenshot funktioniert
                test_monitor = self._sct.monitors[monitor_index]
                self._sct.grab(test_monitor)
                self._backend = "mss"
                self.monitor = test_monitor
                self.width = self.monitor["width"]
                self.height = self.monitor["height"]
                print(f"Screenshot-Backend: mss (X11)")
                return
            except Exception as e:
                print(f"mss nicht verfügbar: {e}")
                if self._sct:
                    self._sct.close()
                    self._sct = None

        # Fallback: spectacle (Wayland/KDE)
        if self._check_spectacle():
            self._backend = "spectacle"
            # Hole Bildschirmgröße über einen Test-Screenshot
            self.width, self.height = self._get_screen_size_spectacle()
            self.monitor = {"width": self.width, "height": self.height}
            print(f"Screenshot-Backend: spectacle (Wayland)")
        else:
            raise RuntimeError("Kein Screenshot-Backend verfügbar (weder mss noch spectacle)")

    def _check_spectacle(self) -> bool:
        """Prüft ob spectacle verfügbar ist (direkt oder über distrobox-host-exec)."""
        # Erst direkt prüfen
        try:
            result = subprocess.run(
                ["which", "spectacle"],
                capture_output=True,
                timeout=5
            )
            if result.returncode == 0:
                self._spectacle_cmd = ["spectacle"]
                return True
        except Exception:
            pass

        # Dann über distrobox-host-exec (für Container)
        try:
            result = subprocess.run(
                ["distrobox-host-exec", "which", "spectacle"],
                capture_output=True,
                timeout=5
            )
            if result.returncode == 0:
                self._spectacle_cmd = ["distrobox-host-exec", "spectacle"]
                return True
        except Exception:
            pass

        return False

    def _get_screen_size_spectacle(self) -> tuple[int, int]:
        """Ermittelt Bildschirmgröße über einen Test-Screenshot."""
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            temp_path = f.name

        try:
            subprocess.run(
                self._spectacle_cmd + ["-b", "-n", "-f", "-o", temp_path],
                capture_output=True,
                timeout=10
            )
            img = Image.open(temp_path)
            return img.size
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def grab(self) -> Screenshot:
        """
        Nimmt einen Screenshot auf.

        Returns:
            Screenshot-Objekt mit dem Bild und Metadaten.
        """
        import time

        if self._backend == "mss":
            return self._grab_mss()
        else:
            return self._grab_spectacle()

    def _grab_mss(self) -> Screenshot:
        """Screenshot mit mss (X11)."""
        import time

        sct_img = self._sct.grab(self.monitor)
        img = np.array(sct_img)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

        return Screenshot(
            image=img,
            width=self.width,
            height=self.height,
            timestamp=time.time()
        )

    def _grab_spectacle(self) -> Screenshot:
        """Screenshot mit spectacle (Wayland/KDE)."""
        import time

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            temp_path = f.name

        try:
            # -b = background (kein GUI)
            # -n = no notification
            # -f = fullscreen
            subprocess.run(
                self._spectacle_cmd + ["-b", "-n", "-f", "-o", temp_path],
                capture_output=True,
                timeout=10
            )

            # Bild laden und zu OpenCV-Format konvertieren
            pil_img = Image.open(temp_path)
            img = np.array(pil_img)
            # PIL gibt RGB, OpenCV braucht BGR
            img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)

            return Screenshot(
                image=img,
                width=img.shape[1],
                height=img.shape[0],
                timestamp=time.time()
            )
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def grab_region(self, x: int, y: int, width: int, height: int) -> Screenshot:
        """
        Nimmt nur einen bestimmten Bildschirmbereich auf.

        Bei spectacle wird der ganze Bildschirm aufgenommen und dann zugeschnitten.

        Args:
            x: X-Koordinate der oberen linken Ecke
            y: Y-Koordinate der oberen linken Ecke
            width: Breite des Bereichs
            height: Höhe des Bereichs
        """
        import time

        if self._backend == "mss":
            region = {
                "left": self.monitor.get("left", 0) + x,
                "top": self.monitor.get("top", 0) + y,
                "width": width,
                "height": height
            }
            sct_img = self._sct.grab(region)
            img = np.array(sct_img)
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        else:
            # spectacle: ganzen Bildschirm holen und zuschneiden
            full = self.grab()
            img = full.image[y:y+height, x:x+width]

        return Screenshot(
            image=img,
            width=width,
            height=height,
            timestamp=time.time()
        )

    def __del__(self):
        """Räumt auf wenn das Objekt gelöscht wird."""
        if self._sct:
            self._sct.close()


# Beispiel zur Verwendung (wird nur ausgeführt wenn Datei direkt gestartet wird)
if __name__ == "__main__":
    print("Teste Bildschirmaufnahme...")

    capture = ScreenCapture()
    print(f"Monitor: {capture.width}x{capture.height}")

    screenshot = capture.grab()
    print(f"Screenshot aufgenommen: {screenshot.width}x{screenshot.height}")

    # Screenshot speichern zum Testen
    cv2.imwrite("/tmp/test_screenshot.png", screenshot.image)
    print("Screenshot gespeichert unter /tmp/test_screenshot.png")
