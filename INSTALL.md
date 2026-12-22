# Satisfactory AI Bot - Installationsanleitung

Diese Anleitung beschreibt die komplette Installation auf **Bazzite** (immutable Fedora mit Wayland).

## Systemvoraussetzungen

- Bazzite / Fedora Kinoite / Fedora Silverblue
- Mindestens 16GB RAM (für Ollama LLM)
- Satisfactory installiert (Steam)

---

## 1. Distrobox einrichten

Bazzite ist immutable - wir entwickeln in einem Distrobox-Container:

```bash
# Container erstellen
distrobox create --name dev --image fedora:41

# Container betreten
distrobox enter dev

# System-Abhängigkeiten im Container installieren
sudo dnf install -y gcc gcc-c++ python3-devel python3-pip mesa-libGL mesa-libGL-devel xrandr xdotool
```

---

## 2. Projekt einrichten

```bash
# Im Container:
cd /home/bazzite/claude/satisfactory

# Virtual Environment erstellen
python3 -m venv venv
source venv/bin/activate

# Python-Pakete installieren
pip install --upgrade pip
pip install -r requirements.txt
pip install pynput requests
```

---

## 3. Ollama installieren (auf dem Host)

Ollama läuft auf dem Host-System, nicht im Container:

```bash
# NICHT im Container, sondern auf dem Host!
# Neues Terminal öffnen (ohne distrobox)

# Ollama installieren
curl -fsSL https://ollama.com/install.sh | sh

# Ollama Server starten
ollama serve &

# Warte ein paar Sekunden, dann Modell laden
ollama pull qwen2.5:7b
```

### Ollama testen:
```bash
ollama run qwen2.5:7b "Hallo, wie geht es dir?"
```

---

## 4. X11/Wayland Konfiguration

Auf Wayland brauchen wir spezielle Konfiguration:

### xhost für Container-Zugriff:
```bash
# Auf dem Host (nicht im Container):
xhost +local:
```

Dieser Befehl muss nach jedem Neustart ausgeführt werden, oder in `~/.bashrc` hinzufügen.

### xdotool im Container:
```bash
# Im Container:
distrobox enter dev
sudo dnf install -y xdotool
```

---

## 5. API-Key einrichten (optional, für Claude)

Wenn du auch Claude (Anthropic API) nutzen willst:

```bash
cd /home/bazzite/claude/satisfactory
cp .env.example .env
nano .env
# ANTHROPIC_API_KEY=sk-ant-... eintragen
```

Der Bot verwendet automatisch Ollama als Fallback wenn Claude nicht verfügbar ist.

---

## 6. Bot starten

```bash
# 1. Ollama muss laufen (auf dem Host)
pgrep ollama || ollama serve &

# 2. xhost aktivieren (auf dem Host)
xhost +local:

# 3. Satisfactory starten

# 4. Container betreten und Bot starten
distrobox enter dev
cd /home/bazzite/claude/satisfactory
source venv/bin/activate
export DISPLAY=:0
python main.py
```

### Wichtig:
- **F12** zum Stoppen des Bots!
- Der Bot macht nur Eingaben wenn das Satisfactory-Fenster aktiv ist
- Wechsle nach dem Start schnell zum Spiel (3 Sekunden Countdown)

---

## 7. Fehlerbehebung

### "Ollama nicht verfügbar"
```bash
# Prüfe ob Ollama läuft
curl http://127.0.0.1:11434/api/tags

# Falls nicht, starte es:
ollama serve &
```

### "Screenshot fehlgeschlagen"
```bash
# xhost aktivieren
xhost +local:

# spectacle muss auf dem Host installiert sein (ist bei Bazzite dabei)
```

### "Mausbewegung funktioniert nicht"
```bash
# xdotool im Container installieren
distrobox enter dev
sudo dnf install -y xdotool
```

### "pynput Import-Fehler"
```bash
# Im Container:
distrobox enter dev
source venv/bin/activate
pip install pynput
```

---

## Architektur-Übersicht

```
Host (Bazzite)
├── Ollama Server (localhost:11434)
├── Satisfactory (Steam/Proton)
├── spectacle (Screenshots)
└── xdotool (Mausbewegung)

Distrobox Container (Fedora 41)
├── Python 3.13 + venv
├── Bot-Code (/home/bazzite/claude/satisfactory)
├── pynput (Tastatur)
├── xdotool (Maus)
└── EasyOCR (Texterkennung)
```

### Warum diese Architektur?

1. **Ollama auf Host**: Braucht direkten Hardware-Zugriff (RAM/GPU)
2. **Bot im Container**: Saubere Python-Umgebung, einfache Abhängigkeiten
3. **spectacle via distrobox-host-exec**: Wayland-kompatible Screenshots
4. **xdotool**: Funktioniert unter XWayland für Mausbewegung

---

## Komponenten

| Komponente | Zweck | Installation |
|------------|-------|--------------|
| Ollama | Lokales LLM | `curl -fsSL https://ollama.com/install.sh \| sh` |
| qwen2.5:7b | KI-Modell | `ollama pull qwen2.5:7b` |
| pynput | Tastatureingaben | `pip install pynput` |
| xdotool | Mausbewegung | `sudo dnf install xdotool` |
| EasyOCR | Texterkennung | `pip install easyocr` |
| mss | Screenshots (X11) | `pip install mss` |
| spectacle | Screenshots (Wayland) | Bereits auf Bazzite installiert |
| OpenCV | Bildverarbeitung | `pip install opencv-python` |

---

## Modell-Alternativen

Falls qwen2.5:7b zu langsam ist oder bessere Qualität gewünscht:

```bash
# Schneller, weniger Qualität:
ollama pull qwen2.5:3b

# Langsamer, bessere Qualität:
ollama pull llama3:8b
ollama pull mistral:7b

# Modell im Bot ändern:
# In main.py: OllamaReasoner(model="llama3:8b")
```

---

## Tipps

1. **Erster Start dauert lange**: EasyOCR lädt beim ersten Aufruf Modelle
2. **RAM-Verbrauch**: Ollama + Bot + Satisfactory brauchen ~12-16GB RAM
3. **GPU optional**: Ollama läuft auch auf CPU, aber langsamer
4. **Inventar-Check**: Bot öffnet regelmäßig Tab um Inventar zu lesen
