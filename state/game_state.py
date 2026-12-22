"""
Spielzustand-Modul.

Dieses Modul wandelt rohe Vision-Daten in eine strukturierte
Darstellung des Spiels um, die das LLM verstehen kann.

Warum brauchen wir das?
=======================

Das LLM kann nicht mit Pixelkoordinaten arbeiten. Es braucht:
- "Eisenerz ist 3 Meter vor mir"
- "Mein Inventar ist halb voll"
- "Ich habe eine Axt ausgerüstet"

Statt:
- "Orange Pixel bei (823, 456)"
- "Slot bei (100, 200) hat Alpha-Wert > 0"
- "Template 'axe' gefunden bei (50, 900)"

Die GameState-Klasse übersetzt zwischen diesen Welten.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import json


class Direction(Enum):
    """Himmelsrichtungen und relative Richtungen."""
    AHEAD = "ahead"           # Vor dem Spieler
    BEHIND = "behind"         # Hinter dem Spieler
    LEFT = "left"             # Links vom Spieler
    RIGHT = "right"           # Rechts vom Spieler
    ABOVE = "above"           # Über dem Spieler
    BELOW = "below"           # Unter dem Spieler


class Distance(Enum):
    """Ungefähre Entfernungen."""
    VERY_CLOSE = "very_close"   # < 2 Meter (interagierbar)
    CLOSE = "close"             # 2-10 Meter
    MEDIUM = "medium"           # 10-30 Meter
    FAR = "far"                 # 30-100 Meter
    VERY_FAR = "very_far"       # > 100 Meter


class ObjectType(Enum):
    """Typen von Objekten in der Spielwelt."""
    # Ressourcen
    IRON_ORE = "iron_ore"
    COPPER_ORE = "copper_ore"
    LIMESTONE = "limestone"
    COAL = "coal"
    CATERIUM = "caterium"
    SULFUR = "sulfur"
    QUARTZ = "quartz"
    BAUXITE = "bauxite"
    URANIUM = "uranium"
    SAM = "sam"

    # Pflanzen
    TREE = "tree"
    BUSH = "bush"
    FLOWER = "flower"

    # Gebäude
    CONSTRUCTOR = "constructor"
    SMELTER = "smelter"
    ASSEMBLER = "assembler"
    MANUFACTURER = "manufacturer"
    MINER = "miner"
    CONVEYOR = "conveyor"
    STORAGE = "storage"
    POWER_POLE = "power_pole"
    BIOMASS_BURNER = "biomass_burner"
    COAL_GENERATOR = "coal_generator"

    # Sonstiges
    PICKUP = "pickup"           # Aufsammelbares Item
    ENEMY = "enemy"             # Gegner
    UNKNOWN = "unknown"


@dataclass
class WorldObject:
    """
    Repräsentiert ein Objekt in der Spielwelt.

    Diese Klasse abstrahiert von Pixelkoordinaten zu
    spielrelevanten Informationen.
    """
    type: ObjectType
    direction: Direction
    distance: Distance
    confidence: float = 1.0
    metadata: dict = field(default_factory=dict)

    # Originale Bildschirmposition (für Interaktion)
    screen_x: int = 0
    screen_y: int = 0

    def to_text(self) -> str:
        """Konvertiert zu lesbarem Text für das LLM."""
        dist_text = {
            Distance.VERY_CLOSE: "direkt vor dir (erreichbar)",
            Distance.CLOSE: "in der Nähe",
            Distance.MEDIUM: "in mittlerer Entfernung",
            Distance.FAR: "weit entfernt",
            Distance.VERY_FAR: "sehr weit entfernt"
        }

        dir_text = {
            Direction.AHEAD: "vor dir",
            Direction.BEHIND: "hinter dir",
            Direction.LEFT: "links von dir",
            Direction.RIGHT: "rechts von dir",
            Direction.ABOVE: "über dir",
            Direction.BELOW: "unter dir"
        }

        type_text = self.type.value.replace("_", " ").title()

        return f"{type_text} {dir_text[self.direction]} ({dist_text[self.distance]})"


@dataclass
class InventorySlot:
    """Repräsentiert einen Inventar-Slot."""
    index: int
    item: Optional[str] = None  # None = leer
    quantity: int = 0

    @property
    def is_empty(self) -> bool:
        return self.item is None


@dataclass
class PlayerState:
    """
    Zustand des Spielers.

    Enthält alles was der Spieler hat und kann.
    """
    # Inventar
    inventory: list[InventorySlot] = field(default_factory=list)
    hotbar: list[InventorySlot] = field(default_factory=list)

    # Ausrüstung
    equipped_item: Optional[str] = None

    # Status
    health_percent: float = 100.0
    is_sprinting: bool = False
    is_building: bool = False
    is_in_menu: bool = False

    @property
    def free_inventory_slots(self) -> int:
        """Anzahl freier Inventar-Slots."""
        return sum(1 for slot in self.inventory if slot.is_empty)

    @property
    def used_inventory_slots(self) -> int:
        """Anzahl belegter Inventar-Slots."""
        return sum(1 for slot in self.inventory if not slot.is_empty)

    def to_text(self) -> str:
        """Konvertiert zu lesbarem Text für das LLM."""
        lines = []

        # Ausrüstung
        if self.equipped_item:
            lines.append(f"Ausgerüstet: {self.equipped_item}")
        else:
            lines.append("Ausgerüstet: Nichts (Hände)")

        # Inventar-Übersicht
        total = len(self.inventory)
        used = self.used_inventory_slots
        lines.append(f"Inventar: {used}/{total} Slots belegt")

        # Items auflisten (wenn vorhanden)
        items = {}
        for slot in self.inventory:
            if not slot.is_empty:
                if slot.item in items:
                    items[slot.item] += slot.quantity
                else:
                    items[slot.item] = slot.quantity

        if items:
            lines.append("Items:")
            for item, qty in items.items():
                lines.append(f"  - {item}: {qty}")

        # Status
        if self.health_percent < 100:
            lines.append(f"Gesundheit: {self.health_percent:.0f}%")

        if self.is_in_menu:
            lines.append("(Ein Menü ist geöffnet)")

        if self.is_building:
            lines.append("(Im Baumodus)")

        return "\n".join(lines)


@dataclass
class GameState:
    """
    Kompletter Spielzustand zu einem Zeitpunkt.

    Dies ist die Hauptklasse die alle Informationen zusammenfasst
    und an das LLM übergeben wird.
    """
    # Spieler
    player: PlayerState = field(default_factory=PlayerState)

    # Sichtbare Objekte
    visible_objects: list[WorldObject] = field(default_factory=list)

    # Aktueller Kontext
    current_biome: str = "grassland"  # grassland, desert, forest, etc.
    time_of_day: str = "day"          # day, night, dawn, dusk

    # Ziele und Aufgaben
    current_goal: Optional[str] = None
    sub_goals: list[str] = field(default_factory=list)

    # Timestamp
    timestamp: float = 0.0

    def get_nearby_resources(self) -> list[WorldObject]:
        """Gibt alle nahen Ressourcen zurück."""
        resources = [ObjectType.IRON_ORE, ObjectType.COPPER_ORE,
                     ObjectType.LIMESTONE, ObjectType.COAL]

        return [
            obj for obj in self.visible_objects
            if obj.type in resources
            and obj.distance in [Distance.VERY_CLOSE, Distance.CLOSE]
        ]

    def get_interactable_objects(self) -> list[WorldObject]:
        """Gibt alle Objekte zurück mit denen interagiert werden kann."""
        return [
            obj for obj in self.visible_objects
            if obj.distance == Distance.VERY_CLOSE
        ]

    def to_text(self) -> str:
        """
        Konvertiert den kompletten Spielzustand zu Text.

        Dies ist das Format das an das LLM gesendet wird.
        """
        sections = []

        # Umgebung
        sections.append(f"=== UMGEBUNG ===")
        sections.append(f"Biom: {self.current_biome}")
        sections.append(f"Tageszeit: {self.time_of_day}")

        # Spieler
        sections.append(f"\n=== SPIELER ===")
        sections.append(self.player.to_text())

        # Sichtbare Objekte (limitiert auf 15 wichtigste für Performance)
        sections.append(f"\n=== SICHTBARE OBJEKTE ===")
        if self.visible_objects:
            # Nach Entfernung sortieren
            sorted_objects = sorted(
                self.visible_objects,
                key=lambda o: list(Distance).index(o.distance)
            )
            # Nur die 15 nächsten Objekte für schnellere LLM-Verarbeitung
            for obj in sorted_objects[:15]:
                sections.append(f"- {obj.to_text()}")
            if len(sorted_objects) > 15:
                sections.append(f"(... und {len(sorted_objects) - 15} weitere Objekte)")
        else:
            sections.append("Keine besonderen Objekte sichtbar.")

        # Interagierbare Objekte hervorheben
        interactable = self.get_interactable_objects()
        if interactable:
            sections.append(f"\n=== INTERAGIERBAR (E drücken) ===")
            for obj in interactable:
                sections.append(f"- {obj.type.value.replace('_', ' ').title()}")

        # Ziele
        if self.current_goal:
            sections.append(f"\n=== AKTUELLES ZIEL ===")
            sections.append(self.current_goal)
            if self.sub_goals:
                sections.append("Teilziele:")
                for goal in self.sub_goals:
                    sections.append(f"  - {goal}")

        return "\n".join(sections)

    def to_json(self) -> str:
        """Konvertiert zu JSON (für Debugging)."""
        return json.dumps({
            "player": {
                "equipped": self.player.equipped_item,
                "inventory_used": self.player.used_inventory_slots,
                "inventory_free": self.player.free_inventory_slots,
                "health": self.player.health_percent
            },
            "visible_objects": [
                {
                    "type": obj.type.value,
                    "direction": obj.direction.value,
                    "distance": obj.distance.value
                }
                for obj in self.visible_objects
            ],
            "biome": self.current_biome,
            "time": self.time_of_day,
            "goal": self.current_goal
        }, indent=2)


class GameStateBuilder:
    """
    Baut einen GameState aus Vision-Daten auf.

    Diese Klasse übersetzt die rohen Erkennungsdaten
    in die abstrakte GameState-Darstellung.
    """

    def __init__(self, screen_width: int, screen_height: int):
        """
        Args:
            screen_width: Bildschirmbreite in Pixeln
            screen_height: Bildschirmhöhe in Pixeln
        """
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.center_x = screen_width // 2
        self.center_y = screen_height // 2

    def build(
        self,
        detections: dict,
        texts: list = None,
        previous_state: GameState = None
    ) -> GameState:
        """
        Baut einen GameState aus Erkennungsdaten.

        Args:
            detections: Dict von ObjectDetector.find_all()
            texts: Liste von TextReader.read()
            previous_state: Vorheriger Zustand (für Kontinuität)

        Returns:
            Neuer GameState
        """
        state = GameState()

        # Objekte konvertieren
        for obj_type, detection_list in detections.items():
            for det in detection_list:
                world_obj = self._detection_to_world_object(obj_type, det)
                if world_obj:
                    state.visible_objects.append(world_obj)

        # Ziel vom vorherigen Zustand übernehmen
        if previous_state:
            state.current_goal = previous_state.current_goal
            state.sub_goals = previous_state.sub_goals.copy()

        return state

    def _detection_to_world_object(self, type_name: str, detection) -> Optional[WorldObject]:
        """Konvertiert eine Detection zu einem WorldObject."""

        # Typ bestimmen
        try:
            obj_type = ObjectType(type_name)
        except ValueError:
            obj_type = ObjectType.UNKNOWN

        # Richtung aus Bildschirmposition berechnen
        direction = self._calculate_direction(detection.x, detection.y)

        # Entfernung schätzen (basierend auf Größe und Position)
        distance = self._estimate_distance(detection)

        return WorldObject(
            type=obj_type,
            direction=direction,
            distance=distance,
            confidence=detection.confidence,
            screen_x=detection.x,
            screen_y=detection.y
        )

    def _calculate_direction(self, x: int, y: int) -> Direction:
        """
        Berechnet die Richtung eines Objekts relativ zum Spieler.

        In einem Ego-Shooter ist die Bildschirmmitte = "vor dir".
        """
        # Horizontale Richtung
        if x < self.center_x - self.screen_width * 0.2:
            return Direction.LEFT
        elif x > self.center_x + self.screen_width * 0.2:
            return Direction.RIGHT

        # Vertikale Richtung (weniger wichtig in Satisfactory)
        if y < self.center_y - self.screen_height * 0.3:
            return Direction.ABOVE
        elif y > self.center_y + self.screen_height * 0.3:
            return Direction.BELOW

        return Direction.AHEAD

    def _estimate_distance(self, detection) -> Distance:
        """
        Schätzt die Entfernung basierend auf der Größe.

        Größere Objekte im Bild = näher.
        Dies ist eine grobe Schätzung!
        """
        # Fläche als Proxy für Entfernung
        area = detection.width * detection.height
        screen_area = self.screen_width * self.screen_height

        ratio = area / screen_area

        if ratio > 0.1:       # > 10% des Bildschirms
            return Distance.VERY_CLOSE
        elif ratio > 0.03:    # > 3%
            return Distance.CLOSE
        elif ratio > 0.01:    # > 1%
            return Distance.MEDIUM
        elif ratio > 0.003:   # > 0.3%
            return Distance.FAR
        else:
            return Distance.VERY_FAR
