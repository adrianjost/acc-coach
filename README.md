<p align="center"><img src="assets/logo.png" alt="ACC Coach logo: a racing line through a corner" width="160"></p>

<h1 align="center">ACC Coach</h1>

<p align="center"><b>A race engineer in your ear for Assetto Corsa Competizione.</b><br>
Hear when to brake, how hard, and when to get back on the throttle. Keep your eyes on the track.</p>

<p align="center"><a href="../../releases/latest"><b>Download for Windows</b></a> · <a href="#install">Install</a> · <a href="#learning-a-track">Learn a track</a> · <a href="#tips">Tips</a></p>

![A corner seen from above and the tones you hear: two beeps, a high steady tone for full braking, a falling tone for releasing the brake, silence while rolling, and a low rising hum for the throttle](assets/corner.svg)

![Examples of the spoken feedback: Braked 9 early, Closer to apex, Great corner](assets/feedback.svg)

> **Early version (0.1.3).** Developed and tested on one PC with one car and track (McLaren 720S GT3, Misano). Learning a new track from AI cars has only been tested with simulated opponents so far. On a new track, trust your eyes first and the tones second.

## Install

1. Download `ACC-Coach.exe` from the [latest release](../../releases/latest).
2. Put it anywhere, for example on your desktop. There is no installer.
3. Double-click it. The exe is not code-signed, so Windows SmartScreen may warn you. If you trust the download, choose **More info**, then **Run anyway**. You can also [run it from source](#run-from-source).

You hear a short demo of the tones and "Coach ready". It does not matter whether you start it before or after ACC. Close the window to stop everything.

## What you hear

| Sound | What to do |
|---|---|
| Two short beeps | Get ready, a braking zone is coming |
| High steady tone | Brake at full pressure |
| Falling tone | Release the brake at the same rate |
| Silence | Off the brake, let the car roll |
| Low rising hum | Get on the throttle; higher means more |
| Hum stops | You should be at full throttle |

The timing follows your current speed and, if you are well inside your usual line, a tighter corner.

After the corner, the voice names the one or two things that matter most, such as "Turn in later", "More apex speed" or "Front sliding, softer throttle". It stays quiet if there is no time before the next braking zone.

In close fights the voice only comments on your braking. The tones do not know about cars ahead of you: **brake earlier when you follow someone closely.**

## Learning a track

![Three steps: the first laps are silent while AI cars are recorded, then the tones follow the AI laps, then your own fastest laps take over](assets/learning.svg)

**With AI cars:** start a race against strong AI, ideally in the same car. The tones start after two or three laps.

**Alone:** drive three valid laps.

Your own laps take over after three valid laps if your best is within 3 % of the best AI lap, and after ten valid laps in any case.

The reference works corner by corner: for each corner it uses your best passes from your 15 fastest valid laps. After a new best lap you hear "New best lap, reference updated".

## Tips

- **Tones too quiet?** Turn ACC down in the Windows volume mixer.
- **No tones?** The window shows `not learned yet` until there are enough laps. Laps with track limit violations and pit laps do not count.
- **Voice:** it uses the first English Windows voice, otherwise your default voice.
- **Changing cars:** the program detects your car. "Front sliding" advice starts after three valid laps in a new car, on any track. For the McLaren 720S GT3 it works right away.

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
pyinstaller --onefile --console --name ACC-Coach --icon assets/logo.ico --hidden-import logger --hidden-import ai --hidden-import tones --hidden-import coach --hidden-import model start.py
```

## Notes

Unofficial fan project, not affiliated with Kunos Simulazioni or 505 Games. Written with the help of Claude Code. [MIT licence](LICENSE).
