"""
Aktions-Ausführer Modul.

Dieses Modul übersetzt LLM-Entscheidungen (Action-Objekte)
in echte Eingaben (Maus/Tastatur).

Es ist die Brücke zwischen:
  Brain (entscheidet) → Executor (führt aus) → Spiel (reagiert)

WICHTIG: Eingaben werden NUR gemacht wenn das Satisfactory-Fenster
aktiv ist! Das verhindert versehentliche Eingaben auf dem Desktop.

Wie es funktioniert:
===================

1. Action-Objekt empfangen
2. Prüfen ob Satisfactory-Fenster aktiv ist
3. Sicherheitscheck durchführen
4. Aktion zu Eingaben übersetzen
5. Eingaben ausführen
6. Auf Spielreaktion warten
7. Ergebnis zurückgeben
"""

import time
import subprocess
import os
from dataclasses import dataclass
from typing import Optional

# Für xdotool
os.environ.setdefault('DISPLAY', ':0')

from executor.keyboard import GameKeyboard
from executor.mouse import GameMouse
from executor.safety import SafetyController, EmergencyStop
from brain.actions import Action, ActionType
from config.settings import TimingSettings, GameControls


@dataclass
class ExecutionResult:
    """
    Ergebnis einer Aktions-Ausführung.

    Attribute:
        success: Ob die Aktion erfolgreich war
        action: Die ausgeführte Aktion
        duration: Wie lange die Ausführung dauerte
        error: Fehlermeldung falls nicht erfolgreich
    """
    success: bool
    action: Action
    duration: float
    error: Optional[str] = None


class ActionExecutor:
    """
    Führt Aktionen aus.

    Verwendet:
        executor = ActionExecutor(settings)

        result = executor.execute(action)
        if result.success:
            print("Aktion erfolgreich!")
    """

    def __init__(
        self,
        timing: TimingSettings,
        controls: GameControls,
        safety: SafetyController
    ):
        """
        Args:
            timing: Timing-Einstellungen
            controls: Tastenbelegung
            safety: Sicherheits-Controller
        """
        self.timing = timing
        self.safety = safety

        # Satisfactory Fenster-ID finden
        self._game_window_id = self._find_game_window()
        if self._game_window_id:
            print(f"Satisfactory-Fenster gefunden (ID: {self._game_window_id})")
        else:
            print("WARNUNG: Satisfactory-Fenster nicht gefunden!")

        # Controller initialisieren
        self.keyboard = GameKeyboard(controls={
            "move_forward": controls.move_forward,
            "move_back": controls.move_back,
            "move_left": controls.move_left,
            "move_right": controls.move_right,
            "jump": controls.jump,
            "sprint": controls.sprint,
            "interact": controls.interact,
            "inventory": controls.inventory,
            "build_menu": controls.build_menu,
            "escape": controls.escape
        })
        self.mouse = GameMouse()

        # Statistiken
        self.total_executed = 0
        self.failed_executions = 0

    def execute(self, action: Action) -> ExecutionResult:
        """
        Führt eine Aktion aus.

        Args:
            action: Die auszuführende Aktion

        Returns:
            ExecutionResult mit Erfolg/Misserfolg
        """
        start_time = time.time()

        try:
            # Prüfen ob Satisfactory-Fenster aktiv ist
            if not self._is_game_focused():
                return ExecutionResult(
                    success=False,
                    action=action,
                    duration=0.0,
                    error="Satisfactory-Fenster nicht aktiv - überspringe Eingabe"
                )

            # Sicherheitscheck
            self.safety.check_and_raise()

            # Aktion ausführen
            self._execute_action(action)

            # Pause nach Aktion
            time.sleep(self.timing.action_delay)

            # Aktion aufzeichnen
            self.safety.record_action(action.type.value)
            self.total_executed += 1

            duration = time.time() - start_time
            return ExecutionResult(
                success=True,
                action=action,
                duration=duration
            )

        except EmergencyStop:
            # Bei Notfall: Alle Tasten loslassen!
            self._release_all()
            raise

        except Exception as e:
            self.failed_executions += 1
            duration = time.time() - start_time
            return ExecutionResult(
                success=False,
                action=action,
                duration=duration,
                error=str(e)
            )

    def _execute_action(self, action: Action):
        """
        Führt die eigentliche Aktion aus.

        Hier wird der ActionType in Eingaben übersetzt.
        """
        action_type = action.type
        params = action.parameters

        # === BEWEGUNG ===
        if action_type == ActionType.MOVE_FORWARD:
            self.keyboard.move_forward(self.timing.move_duration)

        elif action_type == ActionType.MOVE_BACKWARD:
            self.keyboard.move_backward(self.timing.move_duration)

        elif action_type == ActionType.MOVE_LEFT:
            self.keyboard.move_left(self.timing.move_duration)

        elif action_type == ActionType.MOVE_RIGHT:
            self.keyboard.move_right(self.timing.move_duration)

        elif action_type == ActionType.JUMP:
            self.keyboard.jump()

        elif action_type == ActionType.SPRINT_START:
            self.keyboard.sprint_forward(self.timing.move_duration)

        # === KAMERA ===
        elif action_type == ActionType.LOOK_LEFT:
            self.mouse.look_left()

        elif action_type == ActionType.LOOK_RIGHT:
            self.mouse.look_right()

        elif action_type == ActionType.LOOK_UP:
            self.mouse.look_up()

        elif action_type == ActionType.LOOK_DOWN:
            self.mouse.look_down()

        # === INTERAKTION ===
        elif action_type == ActionType.INTERACT:
            self.keyboard.interact()

        elif action_type == ActionType.MINE_RESOURCE:
            # E-Taste 2 Sekunden halten zum Erz abbauen
            self.keyboard.mine_resource(duration=2.0)

        elif action_type == ActionType.PRIMARY_ACTION:
            self.mouse.mine(duration=1.0)  # Linke Maustaste halten

        elif action_type == ActionType.SECONDARY_ACTION:
            self.mouse.click("right")

        # === MENÜS ===
        elif action_type == ActionType.OPEN_INVENTORY:
            self.keyboard.open_inventory()

        elif action_type == ActionType.CLOSE_MENU:
            self.keyboard.close_menu()

        elif action_type == ActionType.OPEN_BUILD_MENU:
            self.keyboard.open_build_menu()

        # === HOTBAR ===
        elif action_type == ActionType.SELECT_HOTBAR_1:
            self.keyboard.select_hotbar(1)

        elif action_type == ActionType.SELECT_HOTBAR_2:
            self.keyboard.select_hotbar(2)

        elif action_type == ActionType.SELECT_HOTBAR_3:
            self.keyboard.select_hotbar(3)

        elif action_type == ActionType.SELECT_HOTBAR_4:
            self.keyboard.select_hotbar(4)

        elif action_type == ActionType.SELECT_HOTBAR_5:
            self.keyboard.select_hotbar(5)

        # === MAUS-AKTIONEN MIT PARAMETERN ===
        elif action_type == ActionType.CLICK_AT:
            x = params.get("x", 0)
            y = params.get("y", 0)
            self.mouse.click_at(x, y)

        elif action_type == ActionType.MOVE_MOUSE_TO:
            x = params.get("x", 0)
            y = params.get("y", 0)
            self.mouse.move_to(x, y)

        # === META ===
        elif action_type == ActionType.WAIT:
            time.sleep(0.5)  # Kurz warten

        elif action_type == ActionType.THINK:
            pass  # Keine Aktion, nur Nachdenken

        else:
            print(f"Unbekannte Aktion: {action_type}")

    def _release_all(self):
        """Lässt alle Tasten und Maustasten los."""
        self.keyboard.release_all()
        self.mouse.release_all()

    def _find_game_window(self) -> Optional[str]:
        """Findet das Satisfactory-Fenster."""
        try:
            result = subprocess.run(
                ["xdotool", "search", "--name", "Satisfactory"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0 and result.stdout.strip():
                # Nimm das erste gefundene Fenster
                return result.stdout.strip().split('\n')[0]
        except Exception:
            pass
        return None

    def _is_game_focused(self) -> bool:
        """Prüft ob das Satisfactory-Fenster aktiv ist."""
        if not self._game_window_id:
            # Versuche erneut zu finden
            self._game_window_id = self._find_game_window()
            if not self._game_window_id:
                return False

        try:
            result = subprocess.run(
                ["xdotool", "getactivewindow"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                active_id = result.stdout.strip()
                return active_id == self._game_window_id
        except Exception:
            pass
        return False

    def get_stats(self) -> dict:
        """Gibt Statistiken zurück."""
        return {
            "total_executed": self.total_executed,
            "failed_executions": self.failed_executions,
            "success_rate": (
                (self.total_executed - self.failed_executions) / self.total_executed
                if self.total_executed > 0 else 0
            )
        }


class MockExecutor:
    """
    Mock-Executor für Tests ohne echte Eingaben.

    Loggt Aktionen statt sie auszuführen.
    """

    def __init__(self):
        self.executed_actions: list[Action] = []
        self.total_executed = 0

    def execute(self, action: Action) -> ExecutionResult:
        """Loggt die Aktion statt sie auszuführen."""
        self.executed_actions.append(action)
        self.total_executed += 1

        print(f"[MOCK] Aktion: {action.type.value}")
        if action.reasoning:
            print(f"       Grund: {action.reasoning}")

        return ExecutionResult(
            success=True,
            action=action,
            duration=0.0
        )

    def get_history(self) -> list[str]:
        """Gibt alle ausgeführten Aktionen zurück."""
        return [a.type.value for a in self.executed_actions]
