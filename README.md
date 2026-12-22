# Satisfactory AI Bot

Ein LLM-gesteuerter Bot der Satisfactory autonom spielt.

Der Bot:
- Nimmt Screenshots auf und erkennt Objekte (OpenCV)
- Baut einen strukturierten Spielzustand auf
- Fragt Claude was zu tun ist
- Führt Maus/Tastatur-Eingaben aus
- Lernt durch Kurz- und Langzeitgedächtnis

## Voraussetzungen

- Satisfactory (Steam/Epic)
- Anthropic API Key ([console.anthropic.com](https://console.anthropic.com/settings/keys))
- Linux (getestet auf Bazzite/Fedora)

## Installation

### Auf Bazzite / Immutable Fedora

Bazzite ist ein immutable System. Entwicklung läuft in einem Distrobox-Container:

```bash
# 1. Container erstellen
distrobox create --name dev --image fedora:41

# 2. Container betreten
distrobox enter dev

# 3. System-Abhängigkeiten installieren
sudo dnf install gcc gcc-c++ python3-devel python3-pip mesa-libGL mesa-libGL-devel

# 4. Zum Projekt wechseln
cd /pfad/zu/satisfactory

# 5. Virtual Environment erstellen
python3 -m venv venv
source venv/bin/activate

# 6. Python-Pakete installieren
pip install -r requirements.txt

# 7. API-Key einrichten
cp .env.example .env
nano .env  # ANTHROPIC_API_KEY=sk-ant-... eintragen
```

### Auf normalem Fedora/Ubuntu

```bash
# Fedora
sudo dnf install gcc gcc-c++ python3-devel python3-pip mesa-libGL

# Ubuntu/Debian
sudo apt install gcc g++ python3-dev python3-pip libgl1-mesa-glx

# Dann:
cd /pfad/zu/satisfactory
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# .env bearbeiten
```

## Verwendung

**WICHTIG: F12 stoppt den Bot sofort!**

```bash
# Bei jedem Start (Bazzite):
distrobox enter dev
cd /pfad/zu/satisfactory
source venv/bin/activate

# Test-Modus (keine echten Eingaben, kein API-Call)
python main.py --mock

# Echter Start (Satisfactory VORHER starten!)
python main.py

# Mit spezifischem Ziel
python main.py --goal "Sammle 100 Eisenerz"
```

### Ablauf

1. Bot startet mit 3-Sekunden-Countdown
2. **Wechsle in dieser Zeit zum Satisfactory-Fenster!**
3. Bot beginnt zu spielen
4. **F12 drücken zum Stoppen**

## Projektstruktur

```
satisfactory/
├── main.py              # Einstiegspunkt
├── requirements.txt     # Python-Abhängigkeiten
├── .env                 # API-Key (nicht committen!)
│
├── vision/              # Bildschirmaufnahme & Erkennung
│   ├── capture.py       # Screenshots (mss)
│   ├── detector.py      # Objekterkennung (OpenCV)
│   └── ocr.py           # Texterkennung (EasyOCR)
│
├── state/               # Spielzustand
│   ├── game_state.py    # GameState, WorldObject
│   └── memory.py        # Kurz/Langzeitgedächtnis
│
├── brain/               # LLM-Entscheidungen
│   ├── actions.py       # Aktions-Definitionen
│   ├── prompts.py       # Prompt-Templates
│   └── reasoner.py      # Claude API
│
├── executor/            # Eingabe-Steuerung
│   ├── keyboard.py      # Tastatur (pynput)
│   ├── mouse.py         # Maus
│   ├── safety.py        # Notfall-Stop!
│   └── executor.py      # Action → Eingaben
│
└── config/
    └── settings.py      # Einstellungen
```

## Kosten

Claude API Kosten pro Bot-Zyklus: ~$0.005-0.02

Für günstigere Tests: In `config/settings.py` das Modell auf Haiku ändern.

## Lizenz

MIT
