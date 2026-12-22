"""
Einstellungen für den Satisfactory Bot.

Hier werden alle konfigurierbaren Werte zentral verwaltet:
- API-Schlüssel
- Tastenbelegung
- Timing-Werte
- Bildschirm-Einstellungen
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

# .env Datei laden (falls vorhanden)
load_dotenv()


@dataclass
class VisionSettings:
    """Einstellungen für das Vision-Modul."""

    # Bildschirmaufnahme
    monitor_index: int = 1  # Welcher Monitor (1 = Hauptmonitor)
    capture_fps: int = 2    # Screenshots pro Sekunde (niedrig = weniger CPU)

    # Objekterkennung
    template_threshold: float = 0.8  # Wie sicher muss ein Match sein (0-1)

    # Farbbereiche für Ressourcen (HSV-Format)
    # HSV = Hue (Farbton), Saturation (Sättigung), Value (Helligkeit)
    color_ranges: dict = field(default_factory=lambda: {
        "iron_ore": {
            "lower": (5, 100, 100),    # Untere Grenze (Orange-Braun)
            "upper": (20, 255, 255)    # Obere Grenze
        },
        "copper_ore": {
            "lower": (10, 100, 100),   # Kupfer ist etwas heller
            "upper": (25, 255, 255)
        },
        "limestone": {
            "lower": (20, 20, 180),    # Grau-Weiß
            "upper": (40, 80, 255)
        }
    })


@dataclass
class GameControls:
    """Tastenbelegung für Satisfactory (Standard-Belegung)."""

    # Bewegung
    move_forward: str = "w"
    move_back: str = "s"
    move_left: str = "a"
    move_right: str = "d"
    jump: str = "space"
    sprint: str = "shift"
    crouch: str = "ctrl"

    # Interaktion
    interact: str = "e"
    primary_fire: str = "mouse_left"    # Linke Maustaste
    secondary_fire: str = "mouse_right"  # Rechte Maustaste

    # Menüs
    inventory: str = "tab"
    build_menu: str = "q"
    escape: str = "escape"

    # Hotbar (Schnellzugriff)
    hotbar_1: str = "1"
    hotbar_2: str = "2"
    hotbar_3: str = "3"
    hotbar_4: str = "4"
    hotbar_5: str = "5"


@dataclass
class TimingSettings:
    """Timing-Einstellungen für Aktionen."""

    # Wie lange Tasten gehalten werden (in Sekunden)
    key_hold_duration: float = 0.3      # Kurzer Tastendruck
    move_duration: float = 0.5          # Bewegung pro Schritt

    # Pausen zwischen Aktionen
    action_delay: float = 0.2           # Pause nach jeder Aktion
    cycle_delay: float = 1.0            # Pause zwischen Bot-Zyklen

    # Mausbewegung
    mouse_move_pixels: int = 200        # Pixel pro "look" Aktion
    mouse_move_duration: float = 0.1    # Wie schnell die Maus bewegt wird


@dataclass
class LLMSettings:
    """Einstellungen für das LLM (Claude)."""

    # API-Konfiguration
    api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    model: str = "claude-sonnet-4-20250514"

    # Token-Limits
    max_tokens: int = 1024              # Maximale Antwortlänge

    # Temperatur: 0 = deterministisch, 1 = kreativ
    # Für Spiele wollen wir konsistente Entscheidungen
    temperature: float = 0.3


@dataclass
class SafetySettings:
    """Sicherheitseinstellungen."""

    # Notfall-Taste zum Stoppen des Bots
    emergency_stop_key: str = "f12"

    # Maximale Aktionen bevor automatischer Stop
    max_actions_per_session: int = 1000

    # Timeout wenn keine Änderung im Spiel erkannt wird
    stuck_timeout_seconds: float = 30.0


@dataclass
class Settings:
    """Hauptklasse die alle Einstellungen zusammenfasst."""

    vision: VisionSettings = field(default_factory=VisionSettings)
    controls: GameControls = field(default_factory=GameControls)
    timing: TimingSettings = field(default_factory=TimingSettings)
    llm: LLMSettings = field(default_factory=LLMSettings)
    safety: SafetySettings = field(default_factory=SafetySettings)

    # Projektpfade
    project_root: Path = field(default_factory=lambda: Path(__file__).parent.parent)
    assets_dir: Path = field(default_factory=lambda: Path(__file__).parent.parent / "assets")
    templates_dir: Path = field(default_factory=lambda: Path(__file__).parent.parent / "assets" / "templates")

    def validate(self) -> list[str]:
        """Prüft ob alle notwendigen Einstellungen vorhanden sind."""
        errors = []

        if not self.llm.api_key:
            errors.append("ANTHROPIC_API_KEY nicht gesetzt. Erstelle eine .env Datei.")

        if not self.templates_dir.exists():
            errors.append(f"Templates-Ordner nicht gefunden: {self.templates_dir}")

        return errors


# Globale Instanz für einfachen Zugriff
settings = Settings()
