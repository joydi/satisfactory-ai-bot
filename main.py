#!/usr/bin/env python3
"""
Satisfactory AI Bot - Hauptprogramm

Ein LLM-gesteuerter Bot der Satisfactory spielt.

Verwendung:
    python main.py              # Startet den Bot
    python main.py --mock       # Test-Modus ohne echte Eingaben
    python main.py --help       # Zeigt Hilfe

WICHTIG:
    - Starte das Spiel BEVOR du den Bot startest
    - Drücke F12 zum Stoppen!
    - Der Bot braucht 3 Sekunden zum Starten (Zeit zum Wechseln ins Spiel)
"""

import argparse
import time
import sys
from pathlib import Path

# Projekt-Module importieren
from config.settings import Settings
from vision.capture import ScreenCapture
from vision.detector import ObjectDetector
from vision.ocr import GameTextReader
from state.game_state import GameState, GameStateBuilder
from state.memory import Memory
from state.inventory_reader import InventoryReader
from brain.reasoner import Reasoner, MockReasoner, HybridReasoner, OllamaReasoner
from brain.actions import ActionType
# Mock-Klassen (brauchen kein X11)
from executor.mock import MockExecutor, MockSafetyController

# Echte Executor imports - können fehlschlagen ohne X11
try:
    from executor.executor import ActionExecutor
    from executor.safety import SafetyController, EmergencyStop, SafetyLimits
    EXECUTOR_AVAILABLE = True
except ImportError as e:
    print(f"WARNUNG: Executor nicht verfügbar (kein X11?): {e}")
    print("Nur Mock-Modus möglich.\n")
    EXECUTOR_AVAILABLE = False

    # Dummy-Klassen
    SafetyController = MockSafetyController
    class SafetyLimits:
        def __init__(self, **kwargs): pass
    class EmergencyStop(Exception):
        pass


class SatisfactoryBot:
    """
    Hauptklasse des Bots.

    Orchestriert alle Module:
    Vision → State → Brain → Executor

    Die Hauptschleife:
    1. Screenshot aufnehmen
    2. Objekte erkennen
    3. Spielzustand aufbauen
    4. LLM fragen was zu tun ist
    5. Aktion ausführen
    6. Wiederholen
    """

    def __init__(self, settings: Settings, mock_mode: bool = False):
        """
        Initialisiert den Bot.

        Args:
            settings: Einstellungen
            mock_mode: Wenn True, keine echten Eingaben/API-Calls
        """
        self.settings = settings
        self.mock_mode = mock_mode

        # Sicherheit
        if mock_mode or not EXECUTOR_AVAILABLE:
            self.safety = MockSafetyController(
                max_actions=settings.safety.max_actions_per_session
            )
        else:
            self.safety = SafetyController(
                emergency_key=settings.safety.emergency_stop_key,
                limits=SafetyLimits(
                    max_actions=settings.safety.max_actions_per_session,
                    max_runtime_seconds=3600
                ),
                on_emergency=self._on_emergency
            )

        # Vision (braucht X11)
        if mock_mode:
            self.capture = None
            self.detector = None
            self.text_reader = None
            self.inventory_reader = None
        else:
            self.capture = ScreenCapture(settings.vision.monitor_index)
            self.detector = ObjectDetector(
                templates_dir=settings.templates_dir,
                color_ranges=settings.vision.color_ranges
            )
            self.text_reader = GameTextReader()

        # Inventar-Reader (wird später initialisiert wenn Keyboard da ist)
        self._inventory_reader_pending = not mock_mode

        # State
        if mock_mode:
            self.state_builder = GameStateBuilder(
                screen_width=1920,
                screen_height=1080
            )
        else:
            self.state_builder = GameStateBuilder(
                screen_width=self.capture.width,
                screen_height=self.capture.height
            )
        self.memory = Memory(
            save_dir=settings.project_root / "data",
            max_short_term=20
        )

        # Brain - Ollama (lokal, kostenlos)
        if mock_mode:
            self.reasoner = MockReasoner()
        else:
            self.reasoner = OllamaReasoner(model="qwen2.5:7b")

        # Executor
        if mock_mode or not EXECUTOR_AVAILABLE:
            self.executor = MockExecutor()
            self.inventory_reader = None
        else:
            self.executor = ActionExecutor(
                timing=settings.timing,
                controls=settings.controls,
                safety=self.safety
            )
            # Jetzt Inventar-Reader mit Keyboard vom Executor
            self.inventory_reader = InventoryReader(
                capture=self.capture,
                keyboard=self.executor.keyboard,
                text_reader=self.text_reader
            )

        # Status
        self.running = False
        self.current_state: GameState = None

    def start(self, initial_goal: str = None):
        """
        Startet den Bot.

        Args:
            initial_goal: Optionales Anfangsziel
        """
        print("=" * 50)
        print("SATISFACTORY AI BOT")
        print("=" * 50)

        # Einstellungen validieren
        errors = self.settings.validate()
        if errors and not self.mock_mode:
            print("\nFEHLER in den Einstellungen:")
            for error in errors:
                print(f"  - {error}")
            return

        if self.mock_mode:
            print("MOCK-MODUS: Keine echten Eingaben oder API-Calls")

        # Countdown zum Wechseln ins Spiel
        print("\nStarte in 3 Sekunden...")
        print("Wechsle jetzt zum Spiel-Fenster!")
        print(f"Drücke {self.settings.safety.emergency_stop_key.upper()} zum Stoppen.\n")

        for i in range(3, 0, -1):
            print(f"  {i}...")
            time.sleep(1)

        print("\nBOT GESTARTET!\n")

        # Sicherheit starten
        self.safety.start()
        self.running = True

        # Anfangsziel setzen
        if initial_goal:
            self.current_state = GameState()
            self.current_state.current_goal = initial_goal
            print(f"Ziel: {initial_goal}\n")

        try:
            self._main_loop()
        except EmergencyStop:
            print("\n!!! NOTFALL-STOP !!!")
        except KeyboardInterrupt:
            print("\nBeendet durch Benutzer (Ctrl+C)")
        finally:
            self._shutdown()

    def _main_loop(self):
        """
        Die Hauptschleife des Bots.

        Läuft bis:
        - Notfall-Stop
        - Sicherheitslimit erreicht
        - Fehler
        """
        cycle = 0

        while self.safety.is_safe():
            cycle += 1
            print(f"\n--- Zyklus {cycle} ---")

            if self.mock_mode:
                # Mock-Modus: Simulierter Spielzustand
                print("[MOCK] Simuliere Screenshot und Erkennung...")
                detections = {}
                self.current_state = self.state_builder.build(
                    detections=detections,
                    previous_state=self.current_state
                )
            else:
                # 1. Screenshot aufnehmen
                screenshot = self.capture.grab()
                print(f"Screenshot: {screenshot.width}x{screenshot.height}")

                # 2. Objekte erkennen
                detections = self.detector.find_all(screenshot)
                detection_count = sum(len(d) for d in detections.values())
                print(f"Erkennungen: {detection_count} Objekte")

                # 3. Text lesen (optional, langsam)
                # texts = self.text_reader.read(screenshot.image)

                # 4. Spielzustand aufbauen
                self.current_state = self.state_builder.build(
                    detections=detections,
                    previous_state=self.current_state
                )

            # Debug-Ausgabe
            interactable = self.current_state.get_interactable_objects()
            if interactable:
                print(f"Interagierbar: {[o.type.value for o in interactable]}")

            # 5. LLM fragen
            # Inventar prüfen alle 5 Zyklen oder nach mine_resource
            should_check_inventory = (
                self.inventory_reader and
                (cycle % 5 == 0 or
                 (self.memory.short_term and "mine" in self.memory.short_term[-1].lower()))
            )

            inventory_context = ""
            if should_check_inventory:
                try:
                    inventory = self.inventory_reader.check_inventory()
                    print(f"=== INVENTAR: {inventory} ===")

                    # Kontext für LLM erstellen
                    if inventory:
                        inventory_context = "\n=== DEIN INVENTAR (per OCR gelesen) ===\n"
                        for item, count in inventory.items():
                            inventory_context += f"- {item}: {count}\n"

                        # Prüfe ob genug für HUB
                        iron = inventory.get("iron_ore", 0)
                        if iron >= 10:
                            inventory_context += f"\n!!! Du hast {iron} Eisenerz - GENUG für den HUB! Öffne JETZT das Baumenü mit Q !!!\n"
                except Exception as e:
                    print(f"Inventar-Check Fehler: {e}")

            # Zeige letzte Aktionen
            if self.memory.short_term:
                recent = self.memory.short_term[-3:]  # Letzte 3
                print(f"Letzte Aktionen: {recent}")

            print("Frage LLM...")
            action = self.reasoner.decide(
                game_state=self.current_state,
                memory=self.memory,
                additional_context=inventory_context
            )
            print(f">>> Aktion: {action.type.value}")
            print(f">>> Grund: {action.reasoning}")

            # 6. Aktion ausführen
            result = self.executor.execute(action)

            if result.success:
                self.memory.record_action(action.type.value, "success")
            else:
                self.memory.record_action(action.type.value, f"failed: {result.error}")
                print(f"FEHLER: {result.error}")

            # 7. Pause vor nächstem Zyklus
            time.sleep(self.settings.timing.cycle_delay)

            # Stuck-Detection
            if self.memory.is_stuck():
                print("WARNUNG: Bot scheint festzustecken!")
                self.memory.record_error("Stuck detected")

    def _on_emergency(self):
        """Callback bei Notfall-Stop."""
        self.running = False
        # Alle Eingaben stoppen
        if hasattr(self.executor, 'keyboard'):
            self.executor._release_all()

    def _shutdown(self):
        """Fährt den Bot sauber herunter."""
        print("\nFahre herunter...")

        # Sicherheit stoppen
        self.safety.stop()

        # Gedächtnis speichern
        self.memory.save()

        # Statistiken ausgeben
        print("\n=== STATISTIKEN ===")
        print(f"Safety: {self.safety.get_stats()}")

        if hasattr(self.reasoner, 'get_stats'):
            print(f"Reasoner: {self.reasoner.get_stats()}")

        if hasattr(self.executor, 'get_stats'):
            print(f"Executor: {self.executor.get_stats()}")

        print("\nBot beendet.")


def main():
    """Einstiegspunkt."""
    parser = argparse.ArgumentParser(
        description="Satisfactory AI Bot - Ein LLM-gesteuerter Spieler",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Beispiele:
  python main.py                      # Normaler Start
  python main.py --mock               # Test ohne echte Eingaben
  python main.py --goal "Sammle Eisen"  # Mit Startziel

WICHTIG: Drücke F12 zum Stoppen!
        """
    )

    parser.add_argument(
        "--mock",
        action="store_true",
        help="Mock-Modus: Keine echten Eingaben oder API-Calls"
    )

    parser.add_argument(
        "--goal",
        type=str,
        default="""Errichte den HUB.

PHASE 1 - EISENERZ SAMMELN:
- Finde oranges Eisenerz im Boden
- Benutze 'mine_resource' (E halten) um 10 Eisenerz abzubauen
- STOPPE nach 10 Eisenerz! Nicht mehr abbauen!

PHASE 2 - HUB BAUEN:
- Drücke Q (open_build_menu) um das Baumenü zu öffnen
- WICHTIG: Nach dem Abbauen SOFORT Q drücken!
- Wähle den HUB aus und platziere ihn

AKTUELLER STATUS: Du bist in PHASE 1. Nach 3-4x mine_resource wechsle zu PHASE 2!""",
        help="Anfangsziel für den Bot"
    )

    args = parser.parse_args()

    # Einstellungen laden
    settings = Settings()

    # Bot erstellen und starten
    bot = SatisfactoryBot(
        settings=settings,
        mock_mode=args.mock
    )

    bot.start(initial_goal=args.goal)


if __name__ == "__main__":
    main()
