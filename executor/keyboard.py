"""
Tastatur-Controller Modul.

Simuliert Tastatureingaben für das Spiel.

Wie Tastatur-Simulation funktioniert:
====================================

1. TASTENDRUCK (key_press):
   - Taste drücken
   - Kurz warten
   - Taste loslassen
   - Gut für: Springen, Menüs öffnen, Interaktion

2. TASTE HALTEN (key_hold):
   - Taste drücken
   - Bestimmte Zeit halten
   - Taste loslassen
   - Gut für: Bewegung, Sprinten

3. TASTENKOMBINATION (key_combo):
   - Mehrere Tasten gleichzeitig
   - z.B. Shift+W für Sprint+Vorwärts

Wichtig:
- Tasten müssen "losgelassen" werden!
- Timing ist kritisch (zu schnell = wird ignoriert)
- Spiele haben oft Input-Buffer → nicht zu schnell hintereinander
"""

import time
from pynput.keyboard import Key, Controller, KeyCode
from dataclasses import dataclass
from typing import Union


@dataclass
class KeyMapping:
    """
    Mapping zwischen String-Namen und pynput Key-Objekten.

    Warum brauchen wir das?
    - Unsere Config verwendet Strings ("w", "space")
    - pynput braucht Key-Objekte (Key.space) oder KeyCodes
    """

    @staticmethod
    def get_key(key_name: str) -> Union[Key, KeyCode]:
        """
        Konvertiert einen String zu einem pynput Key.

        Args:
            key_name: Name der Taste ("w", "space", "shift", etc.)

        Returns:
            pynput Key oder KeyCode
        """
        # Spezielle Tasten
        special_keys = {
            "space": Key.space,
            "shift": Key.shift,
            "ctrl": Key.ctrl,
            "alt": Key.alt,
            "tab": Key.tab,
            "escape": Key.esc,
            "esc": Key.esc,
            "enter": Key.enter,
            "backspace": Key.backspace,

            # F-Tasten
            "f1": Key.f1, "f2": Key.f2, "f3": Key.f3, "f4": Key.f4,
            "f5": Key.f5, "f6": Key.f6, "f7": Key.f7, "f8": Key.f8,
            "f9": Key.f9, "f10": Key.f10, "f11": Key.f11, "f12": Key.f12,

            # Pfeiltasten
            "up": Key.up, "down": Key.down,
            "left": Key.left, "right": Key.right,
        }

        key_lower = key_name.lower()

        if key_lower in special_keys:
            return special_keys[key_lower]
        elif len(key_name) == 1:
            # Einzelnes Zeichen → KeyCode
            return KeyCode.from_char(key_name)
        else:
            # Unbekannt → versuche als Char
            return KeyCode.from_char(key_name[0])


class KeyboardController:
    """
    Controller für Tastatureingaben.

    Verwendung:
        keyboard = KeyboardController()

        # Einzelner Tastendruck
        keyboard.press("e")

        # Taste halten
        keyboard.hold("w", duration=0.5)

        # Kombination
        keyboard.combo(["shift", "w"], duration=0.5)
    """

    def __init__(self):
        """Initialisiert den Controller."""
        self._controller = Controller()
        self._pressed_keys: set = set()  # Aktuell gedrückte Tasten

    def press(self, key_name: str, duration: float = 0.1):
        """
        Drückt eine Taste kurz.

        Args:
            key_name: Name der Taste
            duration: Wie lange gedrückt halten (Standard: 0.1s)

        Ablauf:
        1. Taste runterdrücken
        2. Warten
        3. Taste loslassen
        """
        key = KeyMapping.get_key(key_name)

        self._controller.press(key)
        self._pressed_keys.add(key)

        time.sleep(duration)

        self._controller.release(key)
        self._pressed_keys.discard(key)

    def hold(self, key_name: str, duration: float):
        """
        Hält eine Taste für eine bestimmte Zeit.

        Args:
            key_name: Name der Taste
            duration: Haltezeit in Sekunden
        """
        self.press(key_name, duration=duration)

    def tap(self, key_name: str):
        """
        Tippt eine Taste schnell an.

        Kürzere Version von press() für schnelle Eingaben.
        """
        self.press(key_name, duration=0.05)

    def combo(self, keys: list[str], duration: float = 0.1):
        """
        Drückt mehrere Tasten gleichzeitig.

        Args:
            keys: Liste der Tasten (z.B. ["shift", "w"])
            duration: Haltezeit

        Ablauf:
        1. Alle Tasten drücken (in Reihenfolge)
        2. Warten
        3. Alle Tasten loslassen (umgekehrte Reihenfolge)
        """
        pynput_keys = [KeyMapping.get_key(k) for k in keys]

        # Alle drücken
        for key in pynput_keys:
            self._controller.press(key)
            self._pressed_keys.add(key)

        time.sleep(duration)

        # Alle loslassen (umgekehrt)
        for key in reversed(pynput_keys):
            self._controller.release(key)
            self._pressed_keys.discard(key)

    def type_text(self, text: str, delay: float = 0.05):
        """
        Tippt einen Text.

        Args:
            text: Der zu tippende Text
            delay: Verzögerung zwischen Zeichen
        """
        for char in text:
            self._controller.type(char)
            time.sleep(delay)

    def release_all(self):
        """
        Lässt alle aktuell gedrückten Tasten los.

        WICHTIG: Sollte im Fehlerfall aufgerufen werden!
        Sonst können Tasten "stecken bleiben".
        """
        for key in list(self._pressed_keys):
            try:
                self._controller.release(key)
            except Exception:
                pass
        self._pressed_keys.clear()

    def is_key_pressed(self, key_name: str) -> bool:
        """Prüft ob eine Taste aktuell gedrückt ist."""
        key = KeyMapping.get_key(key_name)
        return key in self._pressed_keys


class GameKeyboard(KeyboardController):
    """
    Spezialisierter Keyboard-Controller für Satisfactory.

    Enthält vordefinierte Methoden für häufige Aktionen.
    """

    def __init__(self, controls: dict = None):
        """
        Args:
            controls: Dictionary mit Tastenbelegung
                     {"move_forward": "w", "interact": "e", ...}
        """
        super().__init__()
        self.controls = controls or {
            "move_forward": "w",
            "move_back": "s",
            "move_left": "a",
            "move_right": "d",
            "jump": "space",
            "sprint": "shift",
            "interact": "e",
            "inventory": "tab",
            "build_menu": "q",
            "escape": "escape"
        }

    def move_forward(self, duration: float = 0.5):
        """Bewegt vorwärts."""
        self.hold(self.controls["move_forward"], duration)

    def move_backward(self, duration: float = 0.5):
        """Bewegt rückwärts."""
        self.hold(self.controls["move_back"], duration)

    def move_left(self, duration: float = 0.5):
        """Bewegt nach links (seitwärts)."""
        self.hold(self.controls["move_left"], duration)

    def move_right(self, duration: float = 0.5):
        """Bewegt nach rechts (seitwärts)."""
        self.hold(self.controls["move_right"], duration)

    def jump(self):
        """Springt."""
        self.tap(self.controls["jump"])

    def interact(self):
        """Interagiert (E-Taste kurz drücken)."""
        self.tap(self.controls["interact"])

    def mine_resource(self, duration: float = 2.0):
        """Baut Ressource ab (E-Taste HALTEN)."""
        self.hold(self.controls["interact"], duration)

    def sprint_forward(self, duration: float = 0.5):
        """Sprintet vorwärts (Shift+W)."""
        self.combo(
            [self.controls["sprint"], self.controls["move_forward"]],
            duration=duration
        )

    def open_inventory(self):
        """Öffnet das Inventar."""
        self.tap(self.controls["inventory"])

    def open_build_menu(self):
        """Öffnet das Baumenü."""
        self.tap(self.controls["build_menu"])

    def close_menu(self):
        """Schließt das aktuelle Menü."""
        self.tap(self.controls["escape"])

    def select_hotbar(self, slot: int):
        """
        Wählt einen Hotbar-Slot.

        Args:
            slot: Slot-Nummer (1-5)
        """
        if 1 <= slot <= 5:
            self.tap(str(slot))


# Beispiel zur Verwendung
if __name__ == "__main__":
    print("Teste Tastatur-Controller...")
    print("WARNUNG: Dies wird echte Tastenanschläge senden!")
    print("Wechsle in 3 Sekunden zu einem Textfeld...")

    time.sleep(3)

    keyboard = KeyboardController()
    keyboard.type_text("Hello from Python!")

    print("\nTest abgeschlossen.")
