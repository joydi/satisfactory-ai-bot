"""
Inventar-Leser Modul.

Öffnet das Inventar, liest per OCR was drin ist, und schließt es wieder.

Ablauf:
1. Tab drücken (Inventar öffnen)
2. Kurz warten (UI muss laden)
3. Screenshot machen
4. OCR auf Inventar-Bereich
5. Items extrahieren
6. Tab drücken (Inventar schließen)
"""

import time
import re
from dataclasses import dataclass


@dataclass
class InventoryItem:
    """Ein Item im Inventar."""
    name: str
    quantity: int


class InventoryReader:
    """
    Liest das Inventar durch Öffnen, Screenshot und OCR.
    """

    # Bekannte Item-Namen in Satisfactory (Englisch)
    KNOWN_ITEMS = {
        "iron ore": "iron_ore",
        "iron ingot": "iron_ingot",
        "iron plate": "iron_plate",
        "iron rod": "iron_rod",
        "copper ore": "copper_ore",
        "copper ingot": "copper_ingot",
        "wire": "wire",
        "cable": "cable",
        "limestone": "limestone",
        "concrete": "concrete",
        "screw": "screw",
        "reinforced iron plate": "reinforced_plate",
        "rotor": "rotor",
        "modular frame": "modular_frame",
        "coal": "coal",
        "steel ingot": "steel_ingot",
        "steel beam": "steel_beam",
        "steel pipe": "steel_pipe",
        "leaves": "leaves",
        "wood": "wood",
        "biomass": "biomass",
        "solid biofuel": "biofuel",
    }

    def __init__(self, capture, keyboard, text_reader):
        """
        Args:
            capture: ScreenCapture Instanz
            keyboard: GameKeyboard Instanz
            text_reader: GameTextReader Instanz
        """
        self.capture = capture
        self.keyboard = keyboard
        self.text_reader = text_reader
        self.last_inventory = {}  # Cache

    def check_inventory(self) -> dict[str, int]:
        """
        Öffnet Inventar, liest Items, schließt Inventar.

        Returns:
            Dict mit Item-Namen und Mengen, z.B. {"iron_ore": 15, "copper_ore": 5}
        """
        print("[Inventar-Check] Öffne Inventar...")

        # 1. Tab drücken (öffnen)
        self.keyboard.tap("tab")
        time.sleep(0.5)  # Warten bis UI geladen

        # 2. Screenshot machen
        screenshot = self.capture.grab()

        # 3. OCR auf Inventar-Bereich
        print("[Inventar-Check] Lese mit OCR...")
        texts = self.text_reader.read_inventory(screenshot.image)

        # 4. Items extrahieren
        items = self._parse_inventory_texts(texts)

        # 5. Tab drücken (schließen)
        self.keyboard.tap("tab")
        time.sleep(0.3)

        # Cache aktualisieren
        self.last_inventory = items

        print(f"[Inventar-Check] Gefunden: {items}")
        return items

    def _parse_inventory_texts(self, texts) -> dict[str, int]:
        """
        Parsed OCR-Texte zu Item-Dictionary.

        Satisfactory zeigt Items als "Item Name" mit Anzahl daneben.
        """
        items = {}

        for text_detection in texts:
            text = text_detection.text.lower().strip()

            # Suche nach bekannten Items
            for item_text, item_key in self.KNOWN_ITEMS.items():
                if item_text in text:
                    # Versuche Zahl zu finden
                    quantity = self._extract_quantity(text)
                    if quantity > 0:
                        items[item_key] = items.get(item_key, 0) + quantity
                    else:
                        # Mindestens 1 wenn Item erkannt
                        items[item_key] = items.get(item_key, 0) + 1
                    break

            # Suche nach Zahlen die Items sein könnten
            numbers = re.findall(r'\d+', text)
            if numbers and not any(k in text for k in self.KNOWN_ITEMS.keys()):
                # Könnte eine Mengenangabe sein
                pass

        return items

    def _extract_quantity(self, text: str) -> int:
        """Extrahiert eine Zahl aus dem Text."""
        # Suche nach Zahlen
        numbers = re.findall(r'\d+', text)
        if numbers:
            # Nimm die erste Zahl
            return int(numbers[0])
        return 0

    def has_enough(self, item: str, amount: int) -> bool:
        """Prüft ob genug von einem Item vorhanden ist."""
        return self.last_inventory.get(item, 0) >= amount

    def get_item_count(self, item: str) -> int:
        """Gibt die Anzahl eines Items zurück (aus Cache)."""
        return self.last_inventory.get(item, 0)
