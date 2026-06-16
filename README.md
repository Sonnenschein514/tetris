# Tetris in Python/Pygame

Ein Vollbild-Tetris-Spiel mit fünf Blockfarben, Musik, Zeilen-Geräusch und Spielstandsanzeige am Ende.

## Start

```bash
pip install -r requirements.txt
python tetris.py
```

## Steuerung

- `←` / `→`: Stein bewegen
- `↓`: schneller fallen lassen
- `↑` oder `X`: im Uhrzeigersinn drehen
- `Z`: gegen den Uhrzeigersinn drehen
- `Leertaste`: sofort fallen lassen
- `P`: Pause
- `R`: nach Spielende neu starten
- `Esc`: beenden

## Punkte

- Eine normale gelöschte Zeile: **1 Punkt**
- Eine gelöschte Zeile mit nur einer Farbe: **5 Punkte**
- Mehrere gleichzeitig gelöschte Zeilen: **2^n Punkte** für `n` Zeilen
- Einfarbige Zeilen in einem Mehrfach-Clear geben zusätzlich je **4 Bonuspunkte**, sodass eine einfarbige Einzelzeile weiterhin 5 Punkte wert ist.
