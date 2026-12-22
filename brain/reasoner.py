"""
Reasoner-Modul - Das Gehirn des Bots.

Dieses Modul kommuniziert mit dem LLM (Claude oder Ollama) und
konvertiert Spielzustände in Entscheidungen.

Unterstützte Backends:
- Claude (Anthropic API) - Standard, beste Qualität
- Ollama (lokal) - Fallback, kostenlos, offline

Wie funktioniert die LLM-Kommunikation?
======================================

1. PROMPT BAUEN:
   - System-Prompt: Wer ist das LLM, wie soll es antworten
   - User-Prompt: Aktueller Kontext, Spielzustand, Gedächtnis

2. API-AUFRUF:
   - Versuche Claude API
   - Bei Fehler: Fallback auf Ollama (falls verfügbar)

3. ANTWORT PARSEN:
   - Extrahiere JSON aus der Antwort
   - Validiere die Aktion
   - Erstelle Action-Objekt

4. FEHLERBEHANDLUNG:
   - Bei Parse-Fehlern: Fallback auf "wait"
   - Bei ungültigen Aktionen: Warnung + Fallback
"""

import json
import re
import requests
from anthropic import Anthropic

from brain.prompts import PromptBuilder, PromptTemplates
from brain.actions import Action, ActionType, validate_action
from state.game_state import GameState
from state.memory import Memory
from config.settings import LLMSettings


class Reasoner:
    """
    Hauptklasse für LLM-basierte Entscheidungsfindung.

    Verwendung:
        reasoner = Reasoner(llm_settings)
        action = reasoner.decide(game_state, memory)
        # action ist ein Action-Objekt
    """

    def __init__(self, settings: LLMSettings):
        """
        Initialisiert den Reasoner.

        Args:
            settings: LLM-Einstellungen (API-Key, Model, etc.)
        """
        self.settings = settings
        self.client = Anthropic(api_key=settings.api_key)
        self.prompt_builder = PromptBuilder()

        # Zähler für Debugging
        self.total_calls = 0
        self.failed_calls = 0

    def decide(
        self,
        game_state: GameState,
        memory: Memory,
        additional_context: str = ""
    ) -> Action:
        """
        Trifft eine Entscheidung basierend auf dem Spielzustand.

        Args:
            game_state: Aktueller Spielzustand
            memory: Gedächtnis mit Historie
            additional_context: Optionaler zusätzlicher Kontext

        Returns:
            Die gewählte Aktion

        Wie es funktioniert:
        1. Kontext zu Text formatieren
        2. Prüfen ob Bot feststeckt → Recovery-Prompt
        3. Prompts bauen
        4. LLM aufrufen
        5. Antwort parsen
        6. Aktion validieren
        """
        self.total_calls += 1

        # Spielzustand und Gedächtnis zu Text
        state_text = game_state.to_text()
        memory_text = memory.to_text()

        # Prüfen ob feststecken
        if memory.is_stuck():
            additional_context += "\n\n" + PromptTemplates.STUCK_RECOVERY

        # Situation-spezifischen Kontext hinzufügen
        situation_context = self._get_situation_context(game_state)
        if situation_context:
            additional_context += "\n\n" + situation_context

        # Prompts bauen
        system_prompt = self.prompt_builder.build_system_prompt()
        user_prompt = self.prompt_builder.build_user_prompt(
            state_text,
            memory_text,
            additional_context
        )

        # LLM aufrufen
        try:
            response = self._call_llm(system_prompt, user_prompt)
            action = self._parse_response(response)

            # Validieren
            is_valid, error = validate_action(action)
            if not is_valid:
                print(f"Warnung: Ungültige Aktion: {error}")
                memory.record_error(f"Ungültige Aktion: {error}")
                return Action(type=ActionType.WAIT, reasoning="Aktion war ungültig")

            return action

        except Exception as e:
            self.failed_calls += 1
            print(f"Fehler beim LLM-Aufruf: {e}")
            memory.record_error(f"LLM-Fehler: {str(e)}")
            return Action(
                type=ActionType.WAIT,
                reasoning=f"Fehler: {str(e)}"
            )

    def _call_llm(self, system_prompt: str, user_prompt: str) -> str:
        """
        Ruft das LLM auf und gibt die Antwort zurück.

        Die eigentliche API-Kommunikation passiert hier.
        """
        message = self.client.messages.create(
            model=self.settings.model,
            max_tokens=self.settings.max_tokens,
            temperature=self.settings.temperature,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_prompt}
            ]
        )

        # Antwort-Text extrahieren
        return message.content[0].text

    def _parse_response(self, response: str) -> Action:
        """
        Parsed die LLM-Antwort zu einer Action.

        Das LLM antwortet manchmal mit zusätzlichem Text vor/nach dem JSON.
        Diese Methode versucht das JSON zu extrahieren.
        """
        # Versuche direktes JSON-Parsing
        try:
            data = json.loads(response)
            return Action.from_dict(data)
        except json.JSONDecodeError:
            pass

        # Versuche JSON aus dem Text zu extrahieren
        # Suche nach {...} Pattern
        json_match = re.search(r'\{[^{}]*\}', response, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group())
                return Action.from_dict(data)
            except json.JSONDecodeError:
                pass

        # Versuche mehrzeiliges JSON zu finden
        json_match = re.search(r'\{[\s\S]*?\}', response)
        if json_match:
            try:
                # Bereinige mögliche Zeilenumbrüche in Strings
                json_str = json_match.group()
                json_str = re.sub(r'"\s*\n\s*', '" ', json_str)
                data = json.loads(json_str)
                return Action.from_dict(data)
            except json.JSONDecodeError:
                pass

        # Fallback: Versuche Aktion aus Text zu erkennen
        response_lower = response.lower()
        if "move_forward" in response_lower or "vorwärts" in response_lower:
            return Action(type=ActionType.MOVE_FORWARD, reasoning="Aus Text erkannt")
        elif "interact" in response_lower or "interagieren" in response_lower:
            return Action(type=ActionType.INTERACT, reasoning="Aus Text erkannt")
        elif "look" in response_lower or "schauen" in response_lower:
            if "left" in response_lower or "links" in response_lower:
                return Action(type=ActionType.LOOK_LEFT, reasoning="Aus Text erkannt")
            elif "right" in response_lower or "rechts" in response_lower:
                return Action(type=ActionType.LOOK_RIGHT, reasoning="Aus Text erkannt")

        # Nichts gefunden → Warten
        print(f"Konnte Antwort nicht parsen: {response[:100]}...")
        return Action(
            type=ActionType.WAIT,
            reasoning="Konnte LLM-Antwort nicht verstehen"
        )

    def _get_situation_context(self, game_state: GameState) -> str:
        """
        Gibt situationsabhängigen Kontext zurück.

        Erkennt die aktuelle Spielsituation und gibt passende Tips.
        """
        # Früher Spielstand (leeres Inventar)
        if game_state.player.used_inventory_slots == 0:
            return PromptTemplates.EARLY_GAME

        # Ressourcen sichtbar aber nicht nah genug
        nearby_resources = game_state.get_nearby_resources()
        if nearby_resources and not game_state.get_interactable_objects():
            return PromptTemplates.RESOURCE_HUNTING

        # Im Baumodus
        if game_state.player.is_building:
            return PromptTemplates.FACTORY_BUILDING

        return ""

    def get_stats(self) -> dict:
        """Gibt Statistiken zurück."""
        return {
            "total_calls": self.total_calls,
            "failed_calls": self.failed_calls,
            "success_rate": (
                (self.total_calls - self.failed_calls) / self.total_calls
                if self.total_calls > 0 else 0
            )
        }


class OllamaReasoner:
    """
    Reasoner der Ollama (lokales LLM) verwendet.

    Vorteile:
    - Kostenlos
    - Offline nutzbar
    - Keine API-Limits

    Nachteile:
    - Braucht gute Hardware (RAM/GPU)
    - Qualität variiert je nach Modell
    """

    OLLAMA_URL = "http://127.0.0.1:11434/api/generate"

    def __init__(self, model: str = "qwen2.5:7b"):
        """
        Initialisiert den Ollama-Reasoner.

        Args:
            model: Ollama-Modellname (default: qwen2.5:7b)
        """
        self.model = model
        self.prompt_builder = PromptBuilder()
        self.total_calls = 0
        self.failed_calls = 0

        # Prüfe ob Ollama verfügbar ist
        self._available = self._check_ollama()
        if self._available:
            print(f"Ollama verfügbar mit Modell: {model}")
        else:
            print("Ollama nicht verfügbar")

    def _check_ollama(self) -> bool:
        """Prüft ob Ollama läuft und das Modell verfügbar ist."""
        try:
            response = requests.get(
                "http://127.0.0.1:11434/api/tags",
                timeout=5
            )
            if response.status_code == 200:
                models = response.json().get("models", [])
                model_names = [m.get("name", "") for m in models]
                return any(self.model in name for name in model_names)
            return False
        except Exception:
            return False

    @property
    def is_available(self) -> bool:
        return self._available

    def decide(
        self,
        game_state: GameState,
        memory: Memory,
        additional_context: str = ""
    ) -> Action:
        """Trifft eine Entscheidung mit Ollama."""
        if not self._available:
            return Action(
                type=ActionType.WAIT,
                reasoning="Ollama nicht verfügbar"
            )

        self.total_calls += 1

        # Zähle wie oft schon abgebaut wurde
        mine_count = sum(1 for a in memory.short_term if "mine" in a.lower())

        # Füge Phasen-Hinweis hinzu
        phase_hint = ""
        if mine_count >= 3:
            phase_hint = """
!!! WICHTIGER HINWEIS !!!
Du hast schon genug Eisenerz abgebaut (3+ mal mine_resource).
JETZT ist es Zeit für PHASE 2:
-> Benutze 'open_build_menu' (Q drücken) um den HUB zu bauen!
-> NICHT mehr abbauen! Baumenü öffnen!
"""
            additional_context = phase_hint + additional_context

        # Prompts bauen (gleich wie bei Claude)
        state_text = game_state.to_text()
        memory_text = memory.to_text()

        system_prompt = self.prompt_builder.build_system_prompt()
        user_prompt = self.prompt_builder.build_user_prompt(
            state_text,
            memory_text,
            additional_context
        )

        # Kombinierter Prompt für Ollama (hat kein separates System-Feld)
        full_prompt = f"{system_prompt}\n\n{user_prompt}"

        try:
            response = self._call_ollama(full_prompt)
            return self._parse_response(response)
        except Exception as e:
            self.failed_calls += 1
            print(f"Ollama-Fehler: {e}")
            return Action(
                type=ActionType.WAIT,
                reasoning=f"Ollama-Fehler: {str(e)}"
            )

    def _call_ollama(self, prompt: str) -> str:
        """Ruft Ollama auf."""
        response = requests.post(
            self.OLLAMA_URL,
            json={
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 150  # Kurze Antworten
                }
            },
            timeout=90  # Mehr Zeit für große Prompts
        )
        response.raise_for_status()
        return response.json().get("response", "")

    def _parse_response(self, response: str) -> Action:
        """Parsed die Ollama-Antwort (gleiche Logik wie Reasoner)."""
        # Versuche direktes JSON-Parsing
        try:
            data = json.loads(response)
            return Action.from_dict(data)
        except json.JSONDecodeError:
            pass

        # Versuche JSON aus dem Text zu extrahieren
        json_match = re.search(r'\{[^{}]*\}', response, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group())
                return Action.from_dict(data)
            except json.JSONDecodeError:
                pass

        # Fallback: Aktion aus Text erkennen
        response_lower = response.lower()
        if "move_forward" in response_lower or "vorwärts" in response_lower:
            return Action(type=ActionType.MOVE_FORWARD, reasoning="Aus Text erkannt")
        elif "interact" in response_lower or "interagieren" in response_lower:
            return Action(type=ActionType.INTERACT, reasoning="Aus Text erkannt")
        elif "look" in response_lower or "schauen" in response_lower:
            if "left" in response_lower or "links" in response_lower:
                return Action(type=ActionType.LOOK_LEFT, reasoning="Aus Text erkannt")
            elif "right" in response_lower or "rechts" in response_lower:
                return Action(type=ActionType.LOOK_RIGHT, reasoning="Aus Text erkannt")

        return Action(
            type=ActionType.WAIT,
            reasoning="Konnte Ollama-Antwort nicht verstehen"
        )

    def get_stats(self) -> dict:
        return {
            "backend": "ollama",
            "model": self.model,
            "total_calls": self.total_calls,
            "failed_calls": self.failed_calls,
        }


class HybridReasoner:
    """
    Kombinierter Reasoner: Claude mit Ollama-Fallback.

    Versucht zuerst Claude (beste Qualität).
    Bei Fehlern (API-Limit, Netzwerk, etc.) → Ollama.
    """

    def __init__(self, settings: LLMSettings, ollama_model: str = "qwen2.5:7b"):
        self.claude = Reasoner(settings)
        self.ollama = OllamaReasoner(ollama_model)
        self.current_backend = "claude"
        self.claude_failures = 0
        self.max_claude_failures = 3  # Nach 3 Fehlern dauerhaft Ollama

    def decide(
        self,
        game_state: GameState,
        memory: Memory,
        additional_context: str = ""
    ) -> Action:
        """Entscheidet mit Claude, bei Fehler mit Ollama."""

        # Wenn zu viele Claude-Fehler, direkt Ollama verwenden
        if self.claude_failures >= self.max_claude_failures and self.ollama.is_available:
            if self.current_backend != "ollama":
                print("Wechsle dauerhaft zu Ollama (zu viele Claude-Fehler)")
                self.current_backend = "ollama"
            return self.ollama.decide(game_state, memory, additional_context)

        # Versuche Claude
        action = self.claude.decide(game_state, memory, additional_context)

        # Prüfe ob Fehler aufgetreten ist
        if "Fehler:" in action.reasoning or "Error" in action.reasoning:
            self.claude_failures += 1

            # Fallback auf Ollama
            if self.ollama.is_available:
                print(f"Claude-Fehler, versuche Ollama... (Fehler #{self.claude_failures})")
                self.current_backend = "ollama"
                return self.ollama.decide(game_state, memory, additional_context)

        else:
            # Reset bei Erfolg
            self.claude_failures = 0
            self.current_backend = "claude"

        return action

    def get_stats(self) -> dict:
        return {
            "current_backend": self.current_backend,
            "claude_failures": self.claude_failures,
            "claude_stats": self.claude.get_stats(),
            "ollama_stats": self.ollama.get_stats() if self.ollama.is_available else None
        }


class MockReasoner:
    """
    Mock-Reasoner für Tests ohne echte API-Aufrufe.

    Nützlich für:
    - Testen der anderen Module
    - Entwicklung ohne API-Kosten
    - Offline-Tests
    """

    def __init__(self):
        self.action_sequence = [
            Action(type=ActionType.LOOK_LEFT, reasoning="Umgebung erkunden"),
            Action(type=ActionType.LOOK_RIGHT, reasoning="Umgebung erkunden"),
            Action(type=ActionType.MOVE_FORWARD, reasoning="Vorwärts gehen"),
            Action(type=ActionType.MOVE_FORWARD, reasoning="Weiter vorwärts"),
            Action(type=ActionType.INTERACT, reasoning="Versuche zu interagieren"),
        ]
        self.current_index = 0

    def decide(
        self,
        game_state: GameState,
        memory: Memory,
        additional_context: str = ""
    ) -> Action:
        """Gibt die nächste Aktion aus der Sequenz zurück."""
        action = self.action_sequence[self.current_index]
        self.current_index = (self.current_index + 1) % len(self.action_sequence)
        return action
