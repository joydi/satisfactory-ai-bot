"""
Aktionen-Modul.

Definiert alle Aktionen die der Bot ausführen kann.

Warum begrenzte Aktionen?
========================

Das LLM könnte theoretisch beliebige Befehle ausgeben:
"Drücke W für 3.7 Sekunden, dann bewege die Maus um 127 Pixel"

Das ist problematisch weil:
1. Schwer zu validieren
2. Fehleranfällig
3. Nicht reproduzierbar

Stattdessen definieren wir einen klaren Aktionsraum:
- Feste Liste von möglichen Aktionen
- Jede Aktion hat definierte Parameter
- Das LLM wählt nur aus dieser Liste

Dies macht den Bot vorhersagbarer und sicherer.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Any
import json


class ActionType(Enum):
    """Alle möglichen Aktionstypen."""

    # Bewegung
    MOVE_FORWARD = "move_forward"
    MOVE_BACKWARD = "move_backward"
    MOVE_LEFT = "move_left"
    MOVE_RIGHT = "move_right"
    JUMP = "jump"
    SPRINT_START = "sprint_start"
    SPRINT_STOP = "sprint_stop"

    # Kamera/Blickrichtung
    LOOK_LEFT = "look_left"
    LOOK_RIGHT = "look_right"
    LOOK_UP = "look_up"
    LOOK_DOWN = "look_down"

    # Interaktion
    INTERACT = "interact"           # E-Taste (kurz drücken)
    MINE_RESOURCE = "mine_resource" # E-Taste HALTEN (für Erz abbauen)
    PRIMARY_ACTION = "primary"      # Linke Maustaste (abbauen, schießen)
    SECONDARY_ACTION = "secondary"  # Rechte Maustaste

    # Inventar & Menüs
    OPEN_INVENTORY = "open_inventory"
    CLOSE_MENU = "close_menu"
    OPEN_BUILD_MENU = "open_build_menu"

    # Hotbar
    SELECT_HOTBAR_1 = "hotbar_1"
    SELECT_HOTBAR_2 = "hotbar_2"
    SELECT_HOTBAR_3 = "hotbar_3"
    SELECT_HOTBAR_4 = "hotbar_4"
    SELECT_HOTBAR_5 = "hotbar_5"

    # Maus-Aktionen
    CLICK_AT = "click_at"           # Klick an bestimmter Position
    MOVE_MOUSE_TO = "move_mouse_to" # Maus zu Position bewegen

    # Meta-Aktionen
    WAIT = "wait"                   # Warten/Beobachten
    THINK = "think"                 # Nur nachdenken, keine Aktion


@dataclass
class Action:
    """
    Repräsentiert eine vom LLM gewählte Aktion.

    Attribute:
        type: Die Art der Aktion
        parameters: Optionale Parameter (z.B. Koordinaten für click_at)
        reasoning: Warum das LLM diese Aktion gewählt hat
        confidence: Wie sicher das LLM ist (0-1)
    """
    type: ActionType
    parameters: dict = None
    reasoning: str = ""
    confidence: float = 1.0

    def __post_init__(self):
        if self.parameters is None:
            self.parameters = {}

    def to_dict(self) -> dict:
        """Konvertiert zu Dictionary."""
        return {
            "action": self.type.value,
            "parameters": self.parameters,
            "reasoning": self.reasoning,
            "confidence": self.confidence
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Action":
        """Erstellt eine Action aus einem Dictionary (LLM-Antwort)."""
        action_str = data.get("action", "wait")

        # ActionType finden
        try:
            action_type = ActionType(action_str)
        except ValueError:
            # Fallback auf WAIT wenn unbekannte Aktion
            action_type = ActionType.WAIT

        return cls(
            type=action_type,
            parameters=data.get("parameters", {}),
            reasoning=data.get("reasoning", ""),
            confidence=data.get("confidence", 1.0)
        )

    @classmethod
    def from_json(cls, json_str: str) -> "Action":
        """Parsed eine Action aus einem JSON-String."""
        try:
            data = json.loads(json_str)
            return cls.from_dict(data)
        except json.JSONDecodeError:
            # Bei Parse-Fehler: Warten
            return cls(
                type=ActionType.WAIT,
                reasoning="Konnte LLM-Antwort nicht parsen"
            )


# Dokumentation aller Aktionen für das LLM
AVAILABLE_ACTIONS = """
VERFÜGBARE AKTIONEN:

=== BEWEGUNG ===
- move_forward: Einen Schritt vorwärts gehen
- move_backward: Einen Schritt rückwärts gehen
- move_left: Einen Schritt nach links gehen (seitwärts)
- move_right: Einen Schritt nach rechts gehen (seitwärts)
- jump: Springen
- sprint_start: Anfangen zu sprinten (schneller laufen)
- sprint_stop: Aufhören zu sprinten

=== KAMERA/BLICKRICHTUNG ===
- look_left: Blick nach links drehen
- look_right: Blick nach rechts drehen
- look_up: Nach oben schauen
- look_down: Nach unten schauen

=== INTERAKTION ===
- interact: Mit Objekt interagieren (E-Taste kurz drücken). Für Türen, Schalter, NPCs.
- mine_resource: ERZE ABBAUEN (E-Taste 2 Sekunden halten). BENUTZE DIES FÜR EISENERZ/KUPFERERZ!
- primary: Primäre Aktion (linke Maustaste) - Schlagen, Angreifen
- secondary: Sekundäre Aktion (rechte Maustaste)

=== INVENTAR & MENÜS ===
- open_inventory: Inventar öffnen (Tab)
- close_menu: Aktuelles Menü schließen (Escape)
- open_build_menu: Baumenü öffnen (Q)

=== HOTBAR ===
- hotbar_1 bis hotbar_5: Item aus Hotbar-Slot auswählen

=== MAUS ===
- click_at: Klick an Position. Parameter: {"x": 100, "y": 200}
- move_mouse_to: Maus bewegen. Parameter: {"x": 100, "y": 200}

=== META ===
- wait: Einen Moment warten und beobachten
- think: Nur nachdenken, keine physische Aktion

ANTWORTFORMAT:
Antworte NUR mit einem JSON-Objekt:
{
    "action": "action_name",
    "parameters": {},
    "reasoning": "Warum ich diese Aktion wähle",
    "confidence": 0.9
}
"""


def validate_action(action: Action) -> tuple[bool, str]:
    """
    Validiert ob eine Aktion gültig ist.

    Returns:
        (is_valid, error_message)
    """
    # Prüfen ob Parameter korrekt sind
    if action.type in [ActionType.CLICK_AT, ActionType.MOVE_MOUSE_TO]:
        if "x" not in action.parameters or "y" not in action.parameters:
            return False, f"{action.type.value} benötigt 'x' und 'y' Parameter"

        x = action.parameters["x"]
        y = action.parameters["y"]

        if not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
            return False, "x und y müssen Zahlen sein"

        if x < 0 or y < 0:
            return False, "Koordinaten dürfen nicht negativ sein"

    return True, ""


def get_action_for_object(obj_type: str, distance: str) -> Optional[Action]:
    """
    Gibt eine empfohlene Aktion für ein Objekt zurück.

    Hilfsfunktion die dem LLM Vorschläge machen kann.
    """
    if distance == "very_close":
        # Interagierbar
        if obj_type in ["iron_ore", "copper_ore", "limestone", "coal"]:
            return Action(
                type=ActionType.INTERACT,
                reasoning=f"{obj_type} ist in Reichweite"
            )
        elif obj_type in ["tree", "bush"]:
            return Action(
                type=ActionType.PRIMARY_ACTION,
                reasoning="Pflanze kann abgebaut werden"
            )

    elif distance == "close":
        # Hinlaufen
        return Action(
            type=ActionType.MOVE_FORWARD,
            reasoning=f"Näher an {obj_type} heranlaufen"
        )

    return None
