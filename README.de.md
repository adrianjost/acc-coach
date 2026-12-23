# ACC Coach

Audio-Coaching live beim Fahren in **Assetto Corsa Competizione** unter Windows. Töne sagen dir, wann und wie stark du bremsen und Gas geben solltest. Eine Stimme sagt dir nach jeder Kurve auf Englisch, was du verbessern kannst.

[English guide](README.md)

> **Frühe Version (0.1.0).** Entwickelt und getestet auf einem PC mit einem Auto und einer Strecke (McLaren 720S GT3, Misano). Das Lernen neuer Strecken von der KI ist bisher nur mit simulierten Gegnern getestet. Verlass dich auf einer neuen Strecke zuerst auf deine Augen und dann auf die Töne.

## Installation

1. Lade `ACC-Coach.exe` aus dem [neuesten Release](../../releases/latest) herunter.
2. Leg die Datei an einen beliebigen Ort, zum Beispiel auf den Desktop. Einen Installer gibt es nicht.
3. Starte sie per Doppelklick. Die exe ist nicht signiert, deshalb kann Windows SmartScreen warnen. Wenn du dem Download vertraust, wähle **Weitere Informationen** und dann **Trotzdem ausführen**. Du kannst das Programm auch [aus dem Quellcode starten](README.md#run-from-source).

Du hörst eine kurze Hörprobe und „Coach ready“. Ob du das Programm vor oder nach ACC startest, ist egal. Zum Beenden schließt du das Fenster.

## Was du hörst

| Ton | Bedeutung |
|---|---|
| Zwei kurze Pieptöne | Gleich kommt eine Bremszone |
| Hoher Dauerton | Voll bremsen |
| Sinkender Ton | Bremse im gleichen Maß lösen |
| Stille | Bremse los, rollen lassen |
| Tiefes, ansteigendes Brummen | Gas geben; höher heißt mehr |
| Brummen hört auf | Du solltest auf Vollgas sein |

Die Töne richten sich nach deinem Tempo. Fährst du deutlich weiter innen als sonst, berücksichtigen sie auch die engere Kurve.

Die Stimme bewertet jede Kurve, zum Beispiel:

- „Braked 9 early“: Du hast 9 Meter vor dem Referenzpunkt gebremst.
- „Closer to apex“, „Turn in later“, „More apex speed“: näher an den Scheitel, später einlenken, mehr Tempo am Scheitel.
- „Front sliding, softer throttle“: Die Vorderräder rutschen, geh sanfter ans Gas.

Im engen Zweikampf bewertet die Stimme nur das Bremsen. Autos vor dir kennen die Töne nicht: **Brems früher, wenn du dicht hinter jemandem fährst.**

## Eine Strecke lernen

**Mit KI:** Starte ein Rennen gegen starke KI, am besten im gleichen Auto. Die ersten zwei bis drei Runden bleiben still, währenddessen zeichnet das Programm die Gegner auf. Bei „Learning from the AI“ beginnen die Töne. Die Bremspunkte liegen anfangs absichtlich etwa 10 m früher.

**Allein:** Fahr drei gültige Runden.

Bei „Now using your own laps“ gelten deine eigenen schnellsten Runden. Das passiert nach drei gültigen Runden, wenn deine beste höchstens 3 % langsamer ist als die beste KI-Runde, spätestens aber nach zehn. Wirst du schneller, passen sich die Vorgaben an.

## Tipps

- **Töne zu leise?** Stell ACC im Windows-Lautstärkemixer leiser.
- **Keine Töne?** Solange Runden fehlen, steht im Fenster `not learned yet`. Runden mit Track-Limit-Verstoß und Boxenrunden zählen nicht.
- **Stimme:** Das Programm nutzt die erste englische Windows-Stimme, sonst deine Standardstimme.
- **Lenkhinweise** gibt es nur im McLaren 720S GT3.

## Deine Daten

Das Programm liest nur die Daten, die ACC im gemeinsamen Speicher bereitstellt. Es verändert das Spiel nicht und sendet nichts ins Internet. Runden und Log liegen in `%LOCALAPPDATA%\ACC-Coach`. Zum Deinstallieren löschst du diesen Ordner und die exe.

## Hinweis

Inoffizielles Fanprojekt ohne Verbindung zu Kunos Simulazioni oder 505 Games. Mit Hilfe von Claude Code entstanden. [MIT-Lizenz](LICENSE).
