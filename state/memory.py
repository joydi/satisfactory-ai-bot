"""
Gedächtnis-Modul.

LLMs haben kein Gedächtnis zwischen Aufrufen. Jeder API-Call
startet bei Null. Dieses Modul löst das Problem.

Zwei Arten von Gedächtnis:
=========================

1. KURZZEITGEDÄCHTNIS (ShortTermMemory):
   - Letzte Aktionen und Beobachtungen
   - Wird bei jedem Zyklus aktualisiert
   - Begrenzte Größe (z.B. letzte 20 Einträge)
   - Dient zur Vermeidung von Schleifen

2. LANGZEITGEDÄCHTNIS (LongTermMemory):
   - Entdeckte Ressourcen und ihre Positionen
   - Gebaute Fabriken
   - Gelernte Informationen
   - Wird auf Festplatte gespeichert
   - Überlebt Neustarts

Warum ist das wichtig?
=====================

Ohne Gedächtnis würde der Bot:
- Immer wieder die gleichen Fehler machen
- Vergessen wo er Ressourcen gefunden hat
- Seine eigenen Fabriken nicht wiederfinden
- In Endlosschleifen geraten
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional
import json


@dataclass
class MemoryEntry:
    """
    Ein einzelner Gedächtnis-Eintrag.

    Attribute:
        timestamp: Wann der Eintrag erstellt wurde
        type: Art des Eintrags (action, observation, discovery, etc.)
        content: Der eigentliche Inhalt
        metadata: Zusätzliche Informationen
    """
    timestamp: datetime
    type: str
    content: str
    metadata: dict = field(default_factory=dict)

    def to_text(self) -> str:
        """Formatiert den Eintrag für das LLM."""
        time_str = self.timestamp.strftime("%H:%M:%S")
        return f"[{time_str}] {self.type.upper()}: {self.content}"

    def to_dict(self) -> dict:
        """Konvertiert zu Dictionary (für JSON-Speicherung)."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "type": self.type,
            "content": self.content,
            "metadata": self.metadata
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MemoryEntry":
        """Erstellt einen Eintrag aus einem Dictionary."""
        return cls(
            timestamp=datetime.fromisoformat(data["timestamp"]),
            type=data["type"],
            content=data["content"],
            metadata=data.get("metadata", {})
        )


class ShortTermMemory:
    """
    Kurzzeitgedächtnis für aktuelle Session.

    Speichert die letzten N Aktionen und Beobachtungen.
    Wird bei jedem LLM-Aufruf als Kontext mitgegeben.
    """

    def __init__(self, max_entries: int = 20):
        """
        Args:
            max_entries: Maximale Anzahl gespeicherter Einträge.
                        Ältere werden automatisch gelöscht.
        """
        self.max_entries = max_entries
        self.entries: list[MemoryEntry] = []

    def add(self, entry_type: str, content: str, metadata: dict = None):
        """
        Fügt einen neuen Eintrag hinzu.

        Args:
            entry_type: "action", "observation", "error", etc.
            content: Beschreibung was passiert ist
            metadata: Optionale Zusatzinfos
        """
        entry = MemoryEntry(
            timestamp=datetime.now(),
            type=entry_type,
            content=content,
            metadata=metadata or {}
        )
        self.entries.append(entry)

        # Alte Einträge entfernen wenn zu viele
        while len(self.entries) > self.max_entries:
            self.entries.pop(0)

    def add_action(self, action: str, result: str = "success"):
        """Shortcut für Aktionen."""
        self.add("action", f"{action} -> {result}")

    def add_observation(self, observation: str):
        """Shortcut für Beobachtungen."""
        self.add("observation", observation)

    def add_error(self, error: str):
        """Shortcut für Fehler."""
        self.add("error", error)

    def get_recent(self, n: int = 10) -> list[MemoryEntry]:
        """Gibt die letzten N Einträge zurück."""
        return self.entries[-n:]

    def to_text(self, n: int = 10) -> str:
        """
        Formatiert die letzten N Einträge als Text für das LLM.

        Das Format ist chronologisch (älteste zuerst).
        """
        recent = self.get_recent(n)
        if not recent:
            return "Keine vorherigen Aktionen."

        lines = ["LETZTE AKTIONEN:"]
        for i, entry in enumerate(recent, 1):
            lines.append(f"{i}. {entry.to_text()}")

        return "\n".join(lines)

    def detect_loop(self, threshold: int = 3) -> bool:
        """
        Erkennt ob der Bot in einer Schleife steckt.

        Prüft ob die gleiche Aktion N-mal hintereinander
        durchgeführt wurde ohne Fortschritt.
        """
        if len(self.entries) < threshold:
            return False

        # Letzte N Aktionen holen
        recent_actions = [
            e.content for e in self.entries[-threshold:]
            if e.type == "action"
        ]

        # Prüfen ob alle gleich sind
        if len(recent_actions) >= threshold:
            return len(set(recent_actions)) == 1

        return False

    def clear(self):
        """Löscht alle Einträge."""
        self.entries.clear()


@dataclass
class DiscoveredResource:
    """Eine entdeckte Ressource in der Spielwelt."""
    type: str                    # "iron_ore", "copper_ore", etc.
    approximate_location: str    # "north of spawn", "near first factory"
    discovered_at: datetime
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "location": self.approximate_location,
            "discovered": self.discovered_at.isoformat(),
            "notes": self.notes
        }

    @classmethod
    def from_dict(cls, data: dict) -> "DiscoveredResource":
        return cls(
            type=data["type"],
            approximate_location=data["location"],
            discovered_at=datetime.fromisoformat(data["discovered"]),
            notes=data.get("notes", "")
        )


@dataclass
class BuiltStructure:
    """Eine gebaute Struktur/Fabrik."""
    name: str                    # "Iron Smelter Array", "First Factory"
    type: str                    # "production", "power", "logistics"
    approximate_location: str
    produces: list[str] = field(default_factory=list)  # Was wird produziert
    built_at: datetime = field(default_factory=datetime.now)
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "type": self.type,
            "location": self.approximate_location,
            "produces": self.produces,
            "built": self.built_at.isoformat(),
            "notes": self.notes
        }

    @classmethod
    def from_dict(cls, data: dict) -> "BuiltStructure":
        return cls(
            name=data["name"],
            type=data["type"],
            approximate_location=data["location"],
            produces=data.get("produces", []),
            built_at=datetime.fromisoformat(data["built"]),
            notes=data.get("notes", "")
        )


class LongTermMemory:
    """
    Langzeitgedächtnis das auf Festplatte gespeichert wird.

    Enthält:
    - Entdeckte Ressourcen
    - Gebaute Strukturen
    - Allgemeine Notizen und Erkenntnisse
    """

    def __init__(self, save_path: Path):
        """
        Args:
            save_path: Pfad zur JSON-Datei für Speicherung
        """
        self.save_path = save_path
        self.resources: list[DiscoveredResource] = []
        self.structures: list[BuiltStructure] = []
        self.notes: list[str] = []
        self.statistics: dict = {
            "total_actions": 0,
            "items_collected": {},
            "structures_built": 0,
            "play_time_seconds": 0
        }

        # Laden wenn Datei existiert
        if save_path.exists():
            self.load()

    def add_resource(self, resource: DiscoveredResource):
        """Fügt eine entdeckte Ressource hinzu."""
        # Duplikate vermeiden
        for r in self.resources:
            if r.type == resource.type and r.approximate_location == resource.approximate_location:
                return  # Bereits bekannt

        self.resources.append(resource)
        self.save()

    def add_structure(self, structure: BuiltStructure):
        """Fügt eine gebaute Struktur hinzu."""
        self.structures.append(structure)
        self.statistics["structures_built"] += 1
        self.save()

    def add_note(self, note: str):
        """Fügt eine allgemeine Notiz hinzu."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.notes.append(f"[{timestamp}] {note}")
        self.save()

    def record_item_collected(self, item: str, quantity: int = 1):
        """Zählt gesammelte Items."""
        if item in self.statistics["items_collected"]:
            self.statistics["items_collected"][item] += quantity
        else:
            self.statistics["items_collected"][item] = quantity

    def increment_actions(self):
        """Zählt durchgeführte Aktionen."""
        self.statistics["total_actions"] += 1

    def get_resources_by_type(self, resource_type: str) -> list[DiscoveredResource]:
        """Findet alle bekannten Vorkommen einer Ressource."""
        return [r for r in self.resources if r.type == resource_type]

    def to_text(self) -> str:
        """
        Formatiert das Langzeitgedächtnis für das LLM.

        Gibt eine Zusammenfassung zurück, nicht alle Details.
        """
        lines = ["=== LANGZEITGEDÄCHTNIS ==="]

        # Ressourcen-Übersicht
        if self.resources:
            lines.append("\nBekannte Ressourcen:")
            resource_types = {}
            for r in self.resources:
                if r.type not in resource_types:
                    resource_types[r.type] = []
                resource_types[r.type].append(r.approximate_location)

            for rtype, locations in resource_types.items():
                lines.append(f"  {rtype}: {len(locations)} Vorkommen")
                for loc in locations[:3]:  # Max 3 pro Typ anzeigen
                    lines.append(f"    - {loc}")

        # Strukturen
        if self.structures:
            lines.append("\nGebaute Strukturen:")
            for s in self.structures[-5:]:  # Letzte 5
                produces = ", ".join(s.produces) if s.produces else "nichts"
                lines.append(f"  - {s.name} ({s.type}) bei {s.approximate_location}")
                lines.append(f"    Produziert: {produces}")

        # Statistiken
        lines.append(f"\nStatistiken:")
        lines.append(f"  Aktionen: {self.statistics['total_actions']}")
        lines.append(f"  Strukturen gebaut: {self.statistics['structures_built']}")

        if self.statistics["items_collected"]:
            lines.append("  Gesammelte Items:")
            for item, qty in list(self.statistics["items_collected"].items())[:5]:
                lines.append(f"    - {item}: {qty}")

        return "\n".join(lines)

    def save(self):
        """Speichert das Gedächtnis auf Festplatte."""
        data = {
            "resources": [r.to_dict() for r in self.resources],
            "structures": [s.to_dict() for s in self.structures],
            "notes": self.notes,
            "statistics": self.statistics
        }

        # Ordner erstellen wenn nötig
        self.save_path.parent.mkdir(parents=True, exist_ok=True)

        with open(self.save_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def load(self):
        """Lädt das Gedächtnis von Festplatte."""
        try:
            with open(self.save_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            self.resources = [
                DiscoveredResource.from_dict(r)
                for r in data.get("resources", [])
            ]
            self.structures = [
                BuiltStructure.from_dict(s)
                for s in data.get("structures", [])
            ]
            self.notes = data.get("notes", [])
            self.statistics = data.get("statistics", self.statistics)

        except (json.JSONDecodeError, KeyError) as e:
            print(f"Warnung: Konnte Gedächtnis nicht laden: {e}")


class Memory:
    """
    Kombiniert Kurz- und Langzeitgedächtnis.

    Hauptklasse die vom Bot verwendet wird.
    """

    def __init__(self, save_dir: Path, max_short_term: int = 20):
        """
        Args:
            save_dir: Ordner für Langzeitgedächtnis-Dateien
            max_short_term: Max Einträge im Kurzzeitgedächtnis
        """
        self.short_term = ShortTermMemory(max_entries=max_short_term)
        self.long_term = LongTermMemory(save_dir / "memory.json")

    def record_action(self, action: str, result: str = "success"):
        """Zeichnet eine Aktion auf."""
        self.short_term.add_action(action, result)
        self.long_term.increment_actions()

    def record_observation(self, observation: str):
        """Zeichnet eine Beobachtung auf."""
        self.short_term.add_observation(observation)

    def record_error(self, error: str):
        """Zeichnet einen Fehler auf."""
        self.short_term.add_error(error)

    def record_discovery(self, resource_type: str, location: str):
        """Zeichnet eine Ressourcen-Entdeckung auf."""
        resource = DiscoveredResource(
            type=resource_type,
            approximate_location=location,
            discovered_at=datetime.now()
        )
        self.long_term.add_resource(resource)
        self.short_term.add_observation(f"Neue Ressource entdeckt: {resource_type} bei {location}")

    def is_stuck(self) -> bool:
        """Prüft ob der Bot feststeckt."""
        return self.short_term.detect_loop()

    def to_text(self) -> str:
        """Formatiert beide Gedächtnisse für das LLM."""
        return f"{self.short_term.to_text()}\n\n{self.long_term.to_text()}"

    def save(self):
        """Speichert das Langzeitgedächtnis."""
        self.long_term.save()
