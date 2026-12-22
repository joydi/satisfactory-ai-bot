"""
Maus-Controller Modul.

Simuliert Mausbewegungen und Klicks.

Verwendet xdotool für Wayland/XWayland Kompatibilität.
pynput funktioniert unter Wayland nicht zuverlässig für
relative Mausbewegung.

Wichtige Konzepte:
=================

1. ABSOLUTE vs. RELATIVE BEWEGUNG:

   Absolut: "Bewege Maus zu Position (500, 300)"
   - Gut für: UI-Klicks, Menüs
   - Problem: Funktioniert nicht in Ego-Spielen (Maus ist "gefangen")

   Relativ: "Bewege Maus 200 Pixel nach rechts"
   - Gut für: Kamera-Steuerung in Spielen
   - Funktioniert auch wenn Maus "gefangen" ist

2. MAUS-CAPTURE IN SPIELEN:

   Satisfactory (und andere Ego-Spiele) "fangen" die Maus:
   - Mauszeiger ist unsichtbar
   - Maus kann nicht aus dem Fenster
   - Bewegung wird relativ interpretiert

   Deshalb nutzen wir hauptsächlich relative Bewegung!

3. TIMING:

   Zu schnelle Mausbewegung kann:
   - Vom Spiel ignoriert werden
   - Zu "Snapping" führen
   - Anti-Cheat triggern (!)

   Wir simulieren menschenähnliche Bewegung.
"""

import time
import subprocess
import os
from pynput.mouse import Button, Controller
from dataclasses import dataclass
import math

# Setze DISPLAY für xdotool
os.environ.setdefault('DISPLAY', ':0')


@dataclass
class MousePosition:
    """Repräsentiert eine Mausposition."""
    x: int
    y: int


class MouseController:
    """
    Controller für Mauseingaben.

    Verwendung:
        mouse = MouseController()

        # Klicken
        mouse.click()
        mouse.right_click()

        # Relative Bewegung (für Spiele)
        mouse.move_relative(200, 0)  # 200 Pixel nach rechts

        # Absolute Bewegung (für UI)
        mouse.move_to(500, 300)
    """

    def __init__(self):
        """Initialisiert den Controller."""
        self._controller = Controller()

    @property
    def position(self) -> MousePosition:
        """Gibt die aktuelle Mausposition zurück."""
        x, y = self._controller.position
        return MousePosition(int(x), int(y))

    def move_to(self, x: int, y: int, duration: float = 0.1):
        """
        Bewegt die Maus zu einer absoluten Position.

        Args:
            x: Ziel X-Koordinate
            y: Ziel Y-Koordinate
            duration: Zeit für die Bewegung (für smoothere Animation)

        Verwendet für: UI-Interaktion, Menü-Klicks
        """
        if duration <= 0:
            self._controller.position = (x, y)
            return

        # Smoothe Bewegung
        start = self.position
        steps = max(1, int(duration * 60))  # ~60 FPS

        for i in range(1, steps + 1):
            t = i / steps
            # Ease-out für natürlichere Bewegung
            t = 1 - (1 - t) ** 2

            new_x = int(start.x + (x - start.x) * t)
            new_y = int(start.y + (y - start.y) * t)

            self._controller.position = (new_x, new_y)
            time.sleep(duration / steps)

    def move_relative(self, dx: int, dy: int, duration: float = 0.1):
        """
        Bewegt die Maus relativ zur aktuellen Position.

        Args:
            dx: Bewegung in X-Richtung (positiv = rechts)
            dy: Bewegung in Y-Richtung (positiv = unten)
            duration: Zeit für die Bewegung

        Verwendet für: Kamera-Steuerung in Spielen
        """
        if duration <= 0:
            self._controller.move(dx, dy)
            return

        # Aufteilen in kleinere Schritte für smoothe Bewegung
        steps = max(1, int(duration * 60))
        step_dx = dx / steps
        step_dy = dy / steps

        for _ in range(steps):
            self._controller.move(step_dx, step_dy)
            time.sleep(duration / steps)

    def click(self, button: str = "left"):
        """
        Führt einen Mausklick aus.

        Args:
            button: "left", "right", oder "middle"
        """
        btn = self._get_button(button)
        self._controller.click(btn)

    def double_click(self, button: str = "left"):
        """Führt einen Doppelklick aus."""
        btn = self._get_button(button)
        self._controller.click(btn, 2)

    def right_click(self):
        """Rechtsklick (Shortcut)."""
        self.click("right")

    def press(self, button: str = "left"):
        """
        Drückt eine Maustaste (ohne loszulassen).

        Nützlich für: Drag & Drop, Halten zum Abbauen
        """
        btn = self._get_button(button)
        self._controller.press(btn)

    def release(self, button: str = "left"):
        """Lässt eine Maustaste los."""
        btn = self._get_button(button)
        self._controller.release(btn)

    def hold(self, button: str = "left", duration: float = 1.0):
        """
        Hält eine Maustaste für eine bestimmte Zeit.

        Args:
            button: Welche Taste
            duration: Wie lange halten
        """
        self.press(button)
        time.sleep(duration)
        self.release(button)

    def click_at(self, x: int, y: int, button: str = "left"):
        """
        Bewegt zu Position und klickt.

        Args:
            x: X-Koordinate
            y: Y-Koordinate
            button: Maustaste
        """
        self.move_to(x, y)
        time.sleep(0.05)  # Kurze Pause
        self.click(button)

    def drag(
        self,
        start_x: int, start_y: int,
        end_x: int, end_y: int,
        button: str = "left",
        duration: float = 0.5
    ):
        """
        Führt eine Drag-Operation aus.

        Args:
            start_x, start_y: Startposition
            end_x, end_y: Endposition
            button: Maustaste zum Ziehen
            duration: Dauer der Bewegung
        """
        self.move_to(start_x, start_y)
        time.sleep(0.05)

        self.press(button)
        time.sleep(0.05)

        self.move_to(end_x, end_y, duration=duration)
        time.sleep(0.05)

        self.release(button)

    def scroll(self, amount: int):
        """
        Scrollt das Mausrad.

        Args:
            amount: Scroll-Menge (positiv = hoch, negativ = runter)
        """
        self._controller.scroll(0, amount)

    def _get_button(self, button_name: str) -> Button:
        """Konvertiert String zu pynput Button."""
        buttons = {
            "left": Button.left,
            "right": Button.right,
            "middle": Button.middle
        }
        return buttons.get(button_name.lower(), Button.left)

    def release_all(self):
        """Lässt alle Maustasten los."""
        for btn in [Button.left, Button.right, Button.middle]:
            try:
                self._controller.release(btn)
            except Exception:
                pass


class GameMouse(MouseController):
    """
    Spezialisierter Maus-Controller für Satisfactory.

    Verwendet xdotool für Wayland/XWayland Kompatibilität.

    Optimiert für:
    - Ego-Perspektive Kamera-Steuerung
    - In-Game UI Interaktion
    """

    def __init__(self, sensitivity: float = 1.0):
        """
        Args:
            sensitivity: Mausempfindlichkeit (1.0 = normal)
        """
        super().__init__()
        self.sensitivity = sensitivity

        # Basis-Werte für Kamerabewegung
        self.look_pixels = 200  # Pixel pro "look" Aktion

        # Prüfe ob xdotool verfügbar ist
        self._use_xdotool = self._check_xdotool()
        if self._use_xdotool:
            print("Maus-Backend: xdotool (Wayland-kompatibel)")
        else:
            print("Maus-Backend: pynput")

    def _check_xdotool(self) -> bool:
        """Prüft ob xdotool verfügbar ist."""
        try:
            result = subprocess.run(
                ["which", "xdotool"],
                capture_output=True,
                timeout=5
            )
            return result.returncode == 0
        except Exception:
            return False

    def _xdotool_move(self, dx: int, dy: int):
        """Bewegt Maus relativ mit xdotool."""
        try:
            subprocess.run(
                ["xdotool", "mousemove_relative", "--", str(dx), str(dy)],
                capture_output=True,
                timeout=5
            )
        except Exception as e:
            print(f"xdotool Fehler: {e}")

    def look_left(self, amount: float = 1.0):
        """
        Dreht die Kamera nach links.

        Args:
            amount: Multiplikator (0.5 = halb so weit, 2.0 = doppelt)
        """
        pixels = int(self.look_pixels * amount * self.sensitivity)
        if self._use_xdotool:
            self._xdotool_move(-pixels, 0)
        else:
            self.move_relative(-pixels, 0)

    def look_right(self, amount: float = 1.0):
        """Dreht die Kamera nach rechts."""
        pixels = int(self.look_pixels * amount * self.sensitivity)
        if self._use_xdotool:
            self._xdotool_move(pixels, 0)
        else:
            self.move_relative(pixels, 0)

    def look_up(self, amount: float = 1.0):
        """Schaut nach oben."""
        pixels = int(self.look_pixels * amount * self.sensitivity)
        if self._use_xdotool:
            self._xdotool_move(0, -pixels)
        else:
            self.move_relative(0, -pixels)

    def look_down(self, amount: float = 1.0):
        """Schaut nach unten."""
        pixels = int(self.look_pixels * amount * self.sensitivity)
        if self._use_xdotool:
            self._xdotool_move(0, pixels)
        else:
            self.move_relative(0, pixels)

    def look_at_angle(self, angle_degrees: float, amount: float = 1.0):
        """
        Dreht die Kamera in eine bestimmte Richtung.

        Args:
            angle_degrees: Winkel (0 = rechts, 90 = oben, 180 = links, 270 = unten)
            amount: Stärke der Drehung
        """
        radians = math.radians(angle_degrees)
        pixels = int(self.look_pixels * amount * self.sensitivity)

        dx = int(math.cos(radians) * pixels)
        dy = int(-math.sin(radians) * pixels)  # Negativ weil Y nach unten wächst

        self.move_relative(dx, dy)

    def mine(self, duration: float = 1.0):
        """
        Führt Abbau-Aktion aus (linke Maustaste halten).

        In Satisfactory hält man die linke Maustaste zum Abbauen.
        """
        self.hold("left", duration)

    def place(self):
        """Platziert ein Objekt (linksklick im Baumodus)."""
        self.click("left")

    def cancel(self):
        """Bricht aktuelle Aktion ab (rechtsklick)."""
        self.click("right")


# Beispiel zur Verwendung
if __name__ == "__main__":
    print("Teste Maus-Controller...")
    print("WARNUNG: Die Maus wird sich bewegen!")

    mouse = MouseController()

    print(f"Aktuelle Position: {mouse.position}")

    print("Bewege Maus 100 Pixel nach rechts...")
    mouse.move_relative(100, 0, duration=0.5)

    print(f"Neue Position: {mouse.position}")

    print("\nTest abgeschlossen.")
