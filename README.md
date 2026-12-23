# ACC Coach

Live audio coaching for **Assetto Corsa Competizione** on Windows. Tones tell you when and how hard to brake and accelerate, and a voice tells you after each corner what to improve.

[Deutsche Anleitung](README.de.md)

> **Early version (0.1.0).** Developed and tested on one PC with one car and track (McLaren 720S GT3, Misano). Learning a new track from AI cars has only been tested with simulated opponents so far. On a new track, trust your eyes first and the tones second.

## Install

1. Download `ACC-Coach.exe` from the [latest release](../../releases/latest).
2. Put it anywhere, for example on your desktop. There is no installer.
3. Double-click it. The exe is not code-signed, so Windows SmartScreen may warn you. If you trust the download, choose **More info**, then **Run anyway**. You can also [run it from source](#run-from-source).

You hear a short demo of the tones and "Coach ready". It does not matter whether you start it before or after ACC. Close the window to stop everything.

## What you hear

| Sound | Meaning |
|---|---|
| Two short beeps | A braking zone is coming |
| High steady tone | Brake at full pressure |
| Falling tone | Release the brake at the same rate |
| Silence | Off the brake, let the car roll |
| Low rising hum | Get on the throttle; higher means more |
| Hum stops | You should be at full throttle |

The timing follows your current speed and, if you are well inside your usual line, a tighter corner.

The voice comments on each corner, for example:

- "Braked 9 early": you braked 9 metres before the reference point.
- "Closer to apex", "Turn in later", "More apex speed": what to change next time.
- "Front sliding, softer throttle": the front tyres are sliding, so ease off the throttle.

In close fights the voice only comments on your braking. The tones do not know about cars ahead of you: **brake earlier when you follow someone closely.**

## Learning a track

**With AI cars:** start a race against strong AI, ideally in the same car. The first two or three laps are silent while the program records them. At "Learning from the AI" the tones start. Brake points are deliberately about 10 m early at first.

**Alone:** drive three valid laps.

At "Now using your own laps" your own fastest laps take over. That happens after three valid laps if your best is within 3 % of the best AI lap, and after ten valid laps in any case. The references update as you get faster.

## Tips

- **Tones too quiet?** Turn ACC down in the Windows volume mixer.
- **No tones?** The window shows `not learned yet` until there are enough laps. Laps with track limit violations and pit laps do not count.
- **Voice:** it uses the first English Windows voice, otherwise your default voice.
- **Steering advice** is only available in the McLaren 720S GT3.

## Your data

The program only reads the shared memory that ACC provides. It does not change the game and sends nothing over the internet. Laps and the log are stored in `%LOCALAPPDATA%\ACC-Coach`. To uninstall, delete that folder and the exe.

## Run from source

Needs Python 3.11 on Windows.

```powershell
pip install -r requirements.txt
python start.py
```

Build the exe:

```powershell
pip install pyinstaller
pyinstaller --onefile --console --name ACC-Coach --hidden-import logger --hidden-import ki --hidden-import toene --hidden-import coach --hidden-import modell start.py
```

Code comments are in German.

## Notes

Unofficial fan project, not affiliated with Kunos Simulazioni or 505 Games. Written with the help of Claude Code. [MIT licence](LICENSE).
