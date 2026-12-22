"""
Sicherheits-Controller Modul.

SEHR WICHTIG für Bot-Entwicklung!

Warum Sicherheit kritisch ist:
=============================

1. TASTATUR-HIJACKING:
   - Der Bot kontrolliert Maus und Tastatur
   - Wenn etwas schiefgeht, verlierst du die Kontrolle
   - Ohne Notfall-Stop musst du den Computer neustarten!

2. ENDLOSSCHLEIFEN:
   - Ein Bug kann den Bot in einer Schleife gefangen halten
   - Er drückt dann endlos Tasten
   - Kann Schaden anrichten (Dateien löschen wenn er Tab wechselt!)

3. UNBEABSICHTIGTE AKTIONEN:
   - Bot denkt er ist im Spiel, ist aber im Browser
   - Tippt in Suchleiste, öffnet Links, etc.

Dieses Modul implementiert:
- Notfall-Stop Taste (F12 Standard)
- Maximale Aktionen pro Session
- Stuck-Detection
- Fokus-Überprüfung
"""

import threading
import time
from pynput import keyboard
from dataclasses import dataclass, field
from typing import Callable, Optional


class EmergencyStop(Exception):
    """
    Exception die geworfen wird wenn Notfall-Stop aktiviert.

    Sollte die Hauptschleife sofort beenden.
    """
    pass


@dataclass
class SafetyLimits:
    """Sicherheitslimits für den Bot."""

    # Maximale Aktionen bevor automatischer Stop
    max_actions: int = 1000

    # Maximale Zeit in Sekunden
    max_runtime_seconds: float = 3600  # 1 Stunde

    # Stuck-Detection: Max gleiche Aktionen hintereinander
    max_repeated_actions: int = 10

    # Pause zwischen Aktionen (verhindert zu schnelle Eingaben)
    min_action_delay: float = 0.1


class SafetyController:
    """
    Controller für Sicherheitsfunktionen.

    Verwendung:
        safety = SafetyController(emergency_key="f12")
        safety.start()  # Startet Listener

        # In der Hauptschleife:
        while safety.is_safe():
            # Bot-Code
            safety.record_action("move_forward")

        safety.stop()  # Am Ende
    """

    def __init__(
        self,
        emergency_key: str = "f12",
        limits: SafetyLimits = None,
        on_emergency: Optional[Callable] = None
    ):
        """
        Args:
            emergency_key: Taste für Notfall-Stop
            limits: Sicherheitslimits
            on_emergency: Callback-Funktion bei Notfall
        """
        self.emergency_key = emergency_key.lower()
        self.limits = limits or SafetyLimits()
        self.on_emergency = on_emergency

        # Status
        self._emergency_triggered = False
        self._running = False
        self._start_time: Optional[float] = None

        # Zähler
        self._action_count = 0
        self._recent_actions: list[str] = []

        # Keyboard Listener
        self._listener: Optional[keyboard.Listener] = None
        self._lock = threading.Lock()

    def start(self):
        """
        Startet die Sicherheitsüberwachung.

        Muss aufgerufen werden bevor der Bot startet!
        """
        self._running = True
        self._emergency_triggered = False
        self._start_time = time.time()
        self._action_count = 0
        self._recent_actions = []

        # Keyboard Listener starten
        self._listener = keyboard.Listener(on_press=self._on_key_press)
        self._listener.start()

        print(f"Sicherheitsüberwachung gestartet.")
        print(f"Drücke {self.emergency_key.upper()} zum Stoppen!")

    def stop(self):
        """Stoppt die Sicherheitsüberwachung."""
        self._running = False

        if self._listener:
            self._listener.stop()
            self._listener = None

        print("Sicherheitsüberwachung gestoppt.")

    def is_safe(self) -> bool:
        """
        Prüft ob der Bot weiterlaufen darf.

        Returns:
            True wenn alles OK, False wenn Stop erforderlich

        Prüft:
        - Notfall-Stop nicht ausgelöst
        - Aktionslimit nicht erreicht
        - Zeitlimit nicht erreicht
        """
        if self._emergency_triggered:
            return False

        if not self._running:
            return False

        # Aktionslimit
        if self._action_count >= self.limits.max_actions:
            print(f"Aktionslimit erreicht: {self._action_count}")
            return False

        # Zeitlimit
        if self._start_time:
            elapsed = time.time() - self._start_time
            if elapsed >= self.limits.max_runtime_seconds:
                print(f"Zeitlimit erreicht: {elapsed:.0f}s")
                return False

        return True

    def record_action(self, action_name: str):
        """
        Zeichnet eine Aktion auf.

        Sollte nach jeder Bot-Aktion aufgerufen werden.
        """
        with self._lock:
            self._action_count += 1
            self._recent_actions.append(action_name)

            # Nur letzte N behalten
            if len(self._recent_actions) > self.limits.max_repeated_actions:
                self._recent_actions.pop(0)

    def is_stuck(self) -> bool:
        """
        Prüft ob der Bot feststeckt.

        Erkennt wenn die gleiche Aktion zu oft wiederholt wird.
        """
        if len(self._recent_actions) < self.limits.max_repeated_actions:
            return False

        # Alle gleich?
        return len(set(self._recent_actions)) == 1

    def check_and_raise(self):
        """
        Prüft Sicherheit und wirft Exception wenn unsicher.

        Alternative zu is_safe() für einfachere Fehlerbehandlung.
        """
        if not self.is_safe():
            raise EmergencyStop("Sicherheitslimit erreicht oder Notfall-Stop aktiviert")

    def trigger_emergency(self, reason: str = "Manueller Stop"):
        """Löst den Notfall-Stop manuell aus."""
        self._emergency_triggered = True
        print(f"\n!!! NOTFALL-STOP: {reason} !!!\n")

        if self.on_emergency:
            self.on_emergency()

    def _on_key_press(self, key):
        """Callback für Tastendruck."""
        try:
            # Prüfe ob es die Notfall-Taste ist
            key_name = None

            if hasattr(key, 'char'):
                key_name = key.char
            elif hasattr(key, 'name'):
                key_name = key.name

            if key_name and key_name.lower() == self.emergency_key:
                self.trigger_emergency("Notfall-Taste gedrückt")

        except AttributeError:
            pass

    def get_stats(self) -> dict:
        """Gibt Statistiken zurück."""
        elapsed = time.time() - self._start_time if self._start_time else 0
        return {
            "actions": self._action_count,
            "runtime_seconds": elapsed,
            "emergency_triggered": self._emergency_triggered,
            "is_safe": self.is_safe()
        }


class FocusChecker:
    """
    Überprüft ob das richtige Fenster fokussiert ist.

    Verhindert dass der Bot in andere Anwendungen tippt.

    HINWEIS: Diese Implementierung ist ein Platzhalter.
    Die tatsächliche Implementierung hängt vom Window-Manager ab
    (X11, Wayland, etc.)
    """

    def __init__(self, target_window_name: str = "Satisfactory"):
        """
        Args:
            target_window_name: Name des Spielfensters
        """
        self.target_window_name = target_window_name

    def is_game_focused(self) -> bool:
        """
        Prüft ob das Spiel-Fenster fokussiert ist.

        Returns:
            True wenn Satisfactory im Fokus
        """
        # TODO: Implementierung für X11/Wayland
        # Für X11: xdotool getactivewindow getwindowname
        # Für Wayland: Komplizierter, compositor-abhängig

        # Placeholder: Immer True (unsicher!)
        # In einer echten Implementierung würde man das aktive
        # Fenster abfragen.
        return True

    def wait_for_focus(self, timeout: float = 30.0) -> bool:
        """
        Wartet bis das Spiel fokussiert ist.

        Args:
            timeout: Maximale Wartezeit in Sekunden

        Returns:
            True wenn Fokus erhalten, False bei Timeout
        """
        start = time.time()
        while time.time() - start < timeout:
            if self.is_game_focused():
                return True
            time.sleep(0.5)
        return False


# Beispiel zur Verwendung
if __name__ == "__main__":
    print("Teste Sicherheits-Controller...")
    print("Drücke F12 um den Test zu stoppen.")

    def on_stop():
        print("Callback: Notfall-Stop wurde ausgelöst!")

    safety = SafetyController(
        emergency_key="f12",
        on_emergency=on_stop
    )

    safety.start()

    count = 0
    try:
        while safety.is_safe():
            count += 1
            safety.record_action("test_action")
            print(f"Aktion {count}...")
            time.sleep(0.5)

            if count >= 20:  # Max 10 Sekunden für den Test
                break

    except EmergencyStop as e:
        print(f"Gestoppt: {e}")

    finally:
        safety.stop()
        print(f"\nStatistiken: {safety.get_stats()}")
