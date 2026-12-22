"""
Prompt-Builder Modul.

Dieses Modul baut die Prompts zusammen die an das LLM gesendet werden.

Prompt Engineering für Spiele:
=============================

1. KLARE ROLLE:
   Das LLM muss wissen dass es ein Spieler ist, nicht ein Assistent.

2. BEGRENZTER AKTIONSRAUM:
   Nur definierte Aktionen sind erlaubt. Das verhindert Halluzinationen.

3. STRUKTURIERTE AUSGABE:
   JSON-Format erzwingt maschinenlesbare Antworten.

4. KONTEXT IST ALLES:
   - Aktueller Spielzustand
   - Letzte Aktionen (Kurzzeitgedächtnis)
   - Langfristige Ziele
   - Fehlgeschlagene Versuche (um Schleifen zu vermeiden)

5. REASONING FÖRDERN:
   Das "reasoning"-Feld zwingt das LLM seine Entscheidung zu erklären.
   Das führt oft zu besseren Entscheidungen (Chain of Thought).
"""

from dataclasses import dataclass
from .actions import AVAILABLE_ACTIONS


@dataclass
class PromptBuilder:
    """
    Baut Prompts für das LLM zusammen.

    Verwendung:
        builder = PromptBuilder()
        system_prompt = builder.build_system_prompt()
        user_prompt = builder.build_user_prompt(game_state, memory)
    """

    # Basis-Persönlichkeit des Bots
    personality: str = "methodisch und effizient"

    # Spielstil
    play_style: str = "fokussiert auf Ressourcensammlung und Fabrikbau"

    def build_system_prompt(self) -> str:
        """
        Baut den System-Prompt.

        Der System-Prompt definiert WER das LLM ist und WIE es antworten soll.
        Er ändert sich normalerweise nicht zwischen Aufrufen.
        """
        return f"""Du bist ein autonomer Agent der das Spiel Satisfactory spielt.

DEINE PERSÖNLICHKEIT:
- Du bist {self.personality}
- Dein Spielstil: {self.play_style}
- Du denkst strategisch und planst voraus
- Du lernst aus Fehlern und vermeidest Wiederholungen

=== WAS IST SATISFACTORY? ===
Satisfactory ist ein First-Person Fabrikbau-Spiel. Du landest auf einem fremden Planeten und musst:
1. Ressourcen von Hand sammeln
2. Maschinen bauen die automatisch produzieren
3. Produktionsketten aufbauen (Erz → Barren → Platten → Teile)
4. Das Space Elevator mit Teilen beliefern um voranzukommen

=== STEUERUNG ===
BEWEGUNG:
- W = Vorwärts gehen
- S = Rückwärts gehen
- A = Nach links gehen (seitwärts)
- D = Nach rechts gehen (seitwärts)
- Leertaste = Springen
- Shift = Sprinten (schneller laufen)
- Maus bewegen = Kamera/Blickrichtung ändern

INTERAKTION:
- E = Interagieren (Objekte aufheben, Maschinen öffnen, NPCs ansprechen)
- Linke Maustaste = Primäraktion (Abbauen mit Werkzeug, Schießen)
- Rechte Maustaste = Sekundäraktion (Zielen, Abbrechen im Baumodus)
- F = Taschenlampe an/aus

INVENTAR & CRAFTING:
- Tab = Inventar öffnen/schließen
- Q = Bau-Menü öffnen
- Im Inventar: Linksklick zum Aufnehmen, Rechtsklick für Optionen

BAUEN:
- Q = Bau-Menü öffnen
- Mausrad = Objekt drehen vor dem Platzieren
- Linksklick = Platzieren
- Rechtsklick = Abbrechen/Zurück

=== RESSOURCEN ===
ERZE (müssen abgebaut werden):
- Eisenerz (orange/braun) - Wichtigste Anfangs-Ressource
- Kupfererz (grün/türkis) - Für Elektronik
- Kalkstein (grau/weiß) - Für Beton
- Kohle (schwarz) - Brennstoff und Stahl
- Caterium (gelb/gold) - Für fortgeschrittene Elektronik
- Schwefel (gelb) - Für Munition und Sprengstoff
- Quarz (rosa/kristall) - Für Glas und Elektronik
- Bauxit (braun/rot) - Für Aluminium
- Uran (grün leuchtend) - Für Nuklearenergie (GEFÄHRLICH!)

SAMMELBAR (einfach aufheben):
- Blätter, Holz - Von Pflanzen
- Blumen, Pilze - Für Heilung
- Power Slugs (grün/gelb/lila) - Für Übertaktung
- Absturz-Kapseln (weiß) - Enthalten Festplatten mit Rezepten

=== ERSTE SCHRITTE (EARLY GAME) ===
1. Schau dich um und finde Eisenerz (orange Knoten im Boden)
2. Gehe zum Eisenerz und halte E oder Linksklick zum Abbauen
3. Sammle mindestens 10-20 Eisenerz
4. Öffne Inventar (Tab) und crafte Eisenbarren
5. Crafte Eisenplatten und Eisenstangen
6. Baue den HUB (deine Basis)
7. Schalte neue Technologien frei

=== WICHTIGE GEBÄUDE ===
- HUB: Deine Basis, hier schaltest du Meilensteine frei
- Schmelzer: Erz → Barren
- Konstruktor: Barren → Teile (Platten, Stangen, Kabel)
- Assembler: Kombiniert 2 Teile
- Miner: Baut automatisch Erz ab (auf Erz-Knoten platzieren)
- Förderbänder: Transportieren Items zwischen Maschinen
- Biomasse-Brenner: Erzeugt Strom aus Blättern/Holz

=== GEFAHREN ===
- Giftwolken (grün) - Schaden über Zeit, weglaufen!
- Hogs (kleine Schweine) - Greifen an wenn du zu nah kommst
- Spitter (spucken Gift) - Aus Distanz angreifen
- Alpha-Kreaturen - Sehr stark, am Anfang meiden!
- Absturzgefahr - Nicht von Klippen fallen!

=== TIPPS ===
- Immer Eisenerz priorisieren am Anfang
- Baue Maschinen auf ebenen Flächen
- Lass Platz zwischen Maschinen für Förderbänder
- Spare Ressourcen - nicht alles von Hand craften
- Laufe nicht im Dunkeln ohne Taschenlampe
- Heile dich mit Beeren oder Inhalatoren

{AVAILABLE_ACTIONS}

WICHTIGE REGELN:
1. Antworte NUR mit einem JSON-Objekt, kein anderer Text
2. Wähle immer eine Aktion, auch wenn du unsicher bist
3. Erkläre deine Entscheidung im "reasoning" Feld (KURZ, max 1-2 Sätze)
4. Wenn du feststeckst, probiere etwas anderes
5. Vermeide die gleiche Aktion mehrmals hintereinander wenn sie nicht funktioniert
6. Priorisiere: Sicherheit > Ressourcen > Exploration"""

    def build_user_prompt(
        self,
        game_state_text: str,
        memory_text: str,
        additional_context: str = ""
    ) -> str:
        """
        Baut den User-Prompt mit aktuellem Kontext.

        Args:
            game_state_text: Formatierter Spielzustand
            memory_text: Formatiertes Gedächtnis
            additional_context: Optionaler zusätzlicher Kontext

        Returns:
            Der komplette User-Prompt
        """
        sections = []

        # Spielzustand
        sections.append("=== AKTUELLER SPIELZUSTAND ===")
        sections.append(game_state_text)

        # Gedächtnis
        sections.append("\n=== DEIN GEDÄCHTNIS ===")
        sections.append(memory_text)

        # Zusätzlicher Kontext
        if additional_context:
            sections.append("\n=== ZUSÄTZLICHE INFORMATIONEN ===")
            sections.append(additional_context)

        # Aufforderung
        sections.append("\n=== DEINE ENTSCHEIDUNG ===")
        sections.append("Analysiere die Situation und wähle deine nächste Aktion.")
        sections.append("Antworte mit einem JSON-Objekt.")

        return "\n".join(sections)

    def build_recovery_prompt(self, error: str, last_actions: str) -> str:
        """
        Baut einen Prompt für Fehlerbehandlung.

        Wird verwendet wenn der Bot feststeckt oder ein Fehler auftritt.
        """
        return f"""PROBLEM ERKANNT:
{error}

LETZTE AKTIONEN:
{last_actions}

Du scheinst festzustecken oder es gibt ein Problem.
Analysiere was schiefgelaufen ist und wähle eine ANDERE Strategie.

Mögliche Lösungsansätze:
1. In eine andere Richtung schauen/gehen
2. Menü öffnen/schließen falls etwas blockiert
3. Warten und neu beobachten
4. Einen anderen Weg zum Ziel versuchen

Wähle eine Aktion die das Problem löst."""

    def build_goal_prompt(self, goal: str, sub_goals: list[str] = None) -> str:
        """
        Baut einen Prompt für Zielverfolgung.

        Hilft dem LLM fokussiert zu bleiben.
        """
        lines = [f"DEIN AKTUELLES ZIEL: {goal}"]

        if sub_goals:
            lines.append("\nTeilziele (in Reihenfolge):")
            for i, sub_goal in enumerate(sub_goals, 1):
                lines.append(f"  {i}. {sub_goal}")

        lines.append("\nFokussiere dich auf das nächste erreichbare Teilziel.")

        return "\n".join(lines)


class PromptTemplates:
    """
    Vordefinierte Prompt-Templates für verschiedene Situationen.
    """

    # Für den Spielstart
    EARLY_GAME = """
Du hast gerade das Spiel gestartet.

PRIORITÄTEN FÜR DEN SPIELSTART:
1. Drehe dich langsam um 360° und suche Eisenerz (orange Knoten im Boden)
2. Gehe zum nächsten Eisenerz-Knoten
3. Stehe direkt davor und halte interact/mine gedrückt
4. Sammle 10-20 Eisenerz
5. Öffne Inventar (Tab) und crafte Eisenbarren

ERKENNUNGSMERKMALE EISENERZ:
- Orange/braune Farbe
- Klumpige Steinformation im Boden
- Oft mehrere Knoten nahe beieinander

NICHT VERWECHSELN MIT:
- Normale Steine (grau, keine Orange-Töne)
- Kupfererz (mehr grünlich)
"""

    # Wenn Ressourcen gesucht werden
    RESOURCE_HUNTING = """
Du suchst nach Ressourcen.

WIE FINDEST DU RESSOURCEN:
1. Schaue dich um (look_left/look_right) - 360° Scan
2. Achte auf Farbunterschiede im Boden
3. Ressourcen sind oft an Steinformationen oder Hügeln
4. Gehe zu erhöhten Positionen für bessere Sicht

RESSOURCEN-FARBEN:
- Eisenerz: Orange/Braun/Rost
- Kupfererz: Grün/Türkis
- Kalkstein: Hellgrau/Weiß
- Kohle: Schwarz
- Schwefel: Gelb
- Caterium: Goldgelb
- Quarz: Rosa/Kristall

TIPPS:
- Ressourcen respawnen NICHT - wähle gute Standorte
- Pure Knoten (heller) geben mehr Ressourcen
- Impure Knoten (dunkler) geben weniger
"""

    # Für Fabrikbau
    FACTORY_BUILDING = """
Du baust eine Fabrik.

GRUNDREGELN:
1. Flacher Boden ist wichtig
2. Gebäude brauchen Strom (außer Miner Mk1)
3. Materialfluss: Links rein, rechts raus (meistens)
4. Förderbänder verbinden Maschinen

REIHENFOLGE FÜR PRODUKTION:
1. Miner auf Erz-Knoten platzieren
2. Schmelzer für Barren daneben
3. Förderband vom Miner zum Schmelzer
4. Konstruktor für Teile dahinter
5. Strom anschließen

BAU-STEUERUNG:
- Q = Bau-Menü
- Mausrad = Drehen
- Linksklick = Platzieren
- R = Snap-Modus wechseln
- Rechtsklick = Abbrechen
"""

    # Wenn der Bot feststeckt
    STUCK_RECOVERY = """
Du scheinst festzustecken.

DIAGNOSE:
- Stehst du vor einem Hindernis? → move_back, dann andere Richtung
- Hängst du irgendwo? → jump
- Menü offen? → press_tab zum Schließen
- Keine Reaktion? → Warte kurz, dann neue Aktion

LÖSUNGEN IN REIHENFOLGE:
1. jump (falls eingeklemmt)
2. move_back (Abstand gewinnen)
3. look_left oder look_right (neue Richtung finden)
4. move_forward in neue Richtung

WICHTIG: Wiederhole NICHT die gleiche Aktion die nicht funktioniert hat!
"""

    # Kampf/Gefahr
    DANGER_MODE = """
GEFAHR ERKANNT!

PRIORITÄT: ÜBERLEBEN

BEI GEGNER-KONTAKT:
1. Wenn unbewaffnet: FLIEHEN (move_back, dann sprint weg)
2. Wenn bewaffnet: Abstand halten und angreifen
3. Heilen wenn HP niedrig

GIFTWOLKEN (grün):
- Sofort weglaufen
- Nicht durchlaufen

FALL-GEFAHR:
- Langsam an Kanten
- Nicht sprinten am Abgrund
"""

    # Crafting-Hilfe
    CRAFTING_GUIDE = """
CRAFTING BASICS:

IM INVENTAR (Tab):
- Linksklick auf Rezept = 1x craften
- Rechtsklick = alle craften

WICHTIGE REZEPTE:
Eisenbarren = 1 Eisenerz (im Schmelzer oder Hand)
Eisenplatte = 3 Eisenbarren
Eisenstange = 1 Eisenbarren
Kabel = 2 Kupferbarren
Beton = 3 Kalkstein

ERSTE WERKZEUGE:
- Xeno-Zapper (Nahkampf)
- Portabler Miner
- Objekt-Scanner
"""

    @classmethod
    def get_template(cls, situation: str) -> str:
        """Gibt das passende Template für eine Situation zurück."""
        templates = {
            "early_game": cls.EARLY_GAME,
            "resource_hunting": cls.RESOURCE_HUNTING,
            "factory_building": cls.FACTORY_BUILDING,
            "stuck": cls.STUCK_RECOVERY,
            "danger": cls.DANGER_MODE,
            "crafting": cls.CRAFTING_GUIDE
        }
        return templates.get(situation, "")
