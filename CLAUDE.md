# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Projekt-Übersicht

Ein LLM-gesteuerter Bot der das Spiel Satisfactory autonom spielt. Der Bot verwendet Computer Vision (Bildschirmaufnahme + Objekterkennung) und Claude/GPT für Entscheidungen.

## Setup (Bazzite / Immutable Fedora)

Bazzite ist ein immutable System - Entwicklung läuft in Distrobox:

```bash
# 1. Entwicklungs-Container erstellen
distrobox create --name dev --image fedora:41

# 2. Container betreten
distrobox enter dev

# 3. System-Abhängigkeiten installieren
sudo dnf install gcc gcc-c++ python3-devel python3-pip mesa-libGL mesa-libGL-devel

# 4. Zum Projekt wechseln
cd /home/bazzite/claude/satisfactory

# 5. Virtual Environment erstellen
python3 -m venv venv
source venv/bin/activate

# 6. Python-Pakete installieren
pip install -r requirements.txt

# 7. API-Key einrichten
cp .env.example .env
nano .env  # ANTHROPIC_API_KEY eintragen
```

**Bei jedem Start:**
```bash
distrobox enter dev
cd /home/bazzite/claude/satisfactory
source venv/bin/activate
```

## Architektur

```
main.py                 # Einstiegspunkt, orchestriert alle Module
    │
    ├── vision/         # "Augen" - Bildschirmaufnahme & Erkennung
    │   ├── capture.py      # Screenshot via mss
    │   ├── detector.py     # Template-Matching, Farberkennung (OpenCV)
    │   └── ocr.py          # Texterkennung (EasyOCR)
    │
    ├── state/          # "Verständnis" - Rohdaten → Spielkontext
    │   ├── game_state.py   # GameState, WorldObject, PlayerState
    │   └── memory.py       # Kurz/Langzeitgedächtnis
    │
    ├── brain/          # "Gehirn" - LLM-basierte Entscheidungen
    │   ├── actions.py      # Aktions-Definitionen (ActionType enum)
    │   ├── prompts.py      # System/User Prompts für LLM
    │   └── reasoner.py     # Claude API Integration
    │
    ├── executor/       # "Hände" - Maus/Tastatur-Steuerung
    │   ├── keyboard.py     # Tastatureingaben (pynput)
    │   ├── mouse.py        # Mauseingaben
    │   ├── safety.py       # Notfall-Stop, Sicherheitslimits
    │   └── executor.py     # Action → Eingaben Übersetzung
    │
    └── config/         # Einstellungen
        └── settings.py     # Zentrale Konfiguration
```

## Datenfluss

```
Screenshot → Detections → GameState (Text) → LLM Prompt → Action (JSON) → Eingaben
```

Jeder Zyklus:
1. `ScreenCapture.grab()` - Screenshot aufnehmen
2. `ObjectDetector.find_all()` - Objekte erkennen
3. `GameStateBuilder.build()` - Strukturierten Spielzustand erstellen
4. `Reasoner.decide()` - LLM fragt was zu tun ist
5. `ActionExecutor.execute()` - Aktion ausführen

## Befehle

```bash
# Abhängigkeiten installieren
pip install -r requirements.txt

# Bot starten (VORHER Spiel starten!)
python main.py

# Test-Modus (keine echten Eingaben/API)
python main.py --mock

# Mit spezifischem Ziel
python main.py --goal "Baue 5 Eisenschmelzer"

# Einzelne Module testen
python -m vision.capture      # Screenshot-Test
python -m vision.detector     # Erkennungs-Test
python -m executor.safety     # Sicherheits-Test
```

## Setup

1. `.env` Datei erstellen mit `ANTHROPIC_API_KEY`
2. Template-Bilder in `assets/templates/` für UI-Erkennung
3. Satisfactory starten
4. `python main.py` ausführen
5. **F12 zum Stoppen!**

## Wichtige Klassen

- `GameState` (state/game_state.py): Kompletter Spielzustand als strukturiertes Objekt
- `Action` (brain/actions.py): LLM-Entscheidung mit type, parameters, reasoning
- `SafetyController` (executor/safety.py): Notfall-Stop und Limits
- `Memory` (state/memory.py): Kurz/Langzeitgedächtnis für LLM-Kontext

## Konventionen

- Deutsche Kommentare im Code (Lernprojekt)
- Jedes Modul hat `if __name__ == "__main__":` Test-Code
- Mock-Klassen für Tests ohne echte API/Eingaben: `MockReasoner`, `MockExecutor`
- Alle Einstellungen zentral in `config/settings.py`

## Erweiterung

Neue Aktion hinzufügen:
1. `ActionType` in `brain/actions.py` erweitern
2. `AVAILABLE_ACTIONS` String aktualisieren
3. Handler in `executor/executor.py._execute_action()` hinzufügen

Neue Objekterkennung:
1. Template-Bild in `assets/templates/` speichern (Name = Objekttyp)
2. Oder Farbbereich in `config/settings.py.VisionSettings.color_ranges` definieren
3. `ObjectType` Enum in `state/game_state.py` erweitern
