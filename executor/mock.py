"""
Mock-Klassen für Tests ohne X11/Display.

Diese Klassen simulieren Eingaben ohne echte Maus/Tastatur.
Nützlich für:
- Tests im Container ohne X11
- Entwicklung ohne API-Kosten
- Debugging
"""

from dataclasses import dataclass
from typing import Optional
import time


@dataclass
class ExecutionResult:
    """Ergebnis einer Aktions-Ausführung."""
    success: bool
    action: object
    duration: float
    error: Optional[str] = None


class MockExecutor:
    """
    Mock-Executor für Tests ohne echte Eingaben.
    Loggt Aktionen statt sie auszuführen.
    """

    def __init__(self):
        self.executed_actions = []
        self.total_executed = 0

    def execute(self, action) -> ExecutionResult:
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

    def get_history(self):
        """Gibt alle ausgeführten Aktionen zurück."""
        return [a.type.value for a in self.executed_actions]

    def get_stats(self):
        return {"total_executed": self.total_executed}


class MockSafetyController:
    """Mock Safety Controller ohne X11-Abhängigkeit."""

    def __init__(self, **kwargs):
        self._running = False
        self._action_count = 0
        self._max_actions = kwargs.get('max_actions', 1000)

    def start(self):
        self._running = True
        print("Mock-Sicherheitsüberwachung gestartet.")

    def stop(self):
        self._running = False
        print("Mock-Sicherheitsüberwachung gestoppt.")

    def is_safe(self) -> bool:
        return self._running and self._action_count < self._max_actions

    def record_action(self, action_name: str):
        self._action_count += 1

    def check_and_raise(self):
        if not self.is_safe():
            raise Exception("Safety limit reached")

    def is_stuck(self) -> bool:
        return False

    def get_stats(self):
        return {
            "actions": self._action_count,
            "is_safe": self.is_safe()
        }
