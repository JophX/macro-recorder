# Macro Recorder

**A free Windows desktop app that records mouse and keyboard actions, lets you edit them as a readable script with logic and screen vision, and plays them back.**

Most capable macro tools are paywalled. I wanted one that is free, and that people other than me can understand without a manual. So I designed my own, with the work going into the interaction design as much as the engine. That meant deciding what belongs in the app at all, how each control should look and behave, and how a new user finds things.

![Main window with a script that finds a colour and clicks it](docs/screenshot-main.png)

| | |
|---|---|
| Stack | Python 3.11, PySide6 (Qt 6), pynput, keyboard, OpenCV, Tesseract OCR, pywin32, PyInstaller |
| Size | about 13,700 lines (engine about 3,600, UI about 10,000) |
| Built | May 2026, as an independent project. The status is "usable, not finished". |


## What it does

- **Record and play back.** Mouse and keyboard actions are captured with pynput and played back with adjustable speed and repetitions. Mouse paths can be replayed as recorded or as direct moves.
- **A script you can read and edit.** Every action is a row with a category, a label and a comment. Actions include click, move, scroll, key press, text, wait, focus window, beep, variables, if conditions, loops, groups, labels and goto. Actions are added from a keyboard-searchable command palette, and every edit can be undone and redone.
- **Screen vision.**
  - *Find image:* OpenCV template matching on a window capture. The capture uses GDI, or DXGI desktop duplication when available, which is faster.
  - *Find pixel:* looks for a colour in a cropped region.
  - *OCR:* Tesseract, with a preprocessing pipeline.

  Results go into variables that later actions use, such as "click where it was found".
- **Debugging.** You can run a script step by step, with a console log and a live variables view.
- **Optimiser.** It finds jitter, noise, redundant waits, duplicates and repeated patterns in a recording, and suggests fixes, including wrapping repeats in a loop. It simplifies recorded mouse paths with the Ramer-Douglas-Peucker algorithm. It can also export the script with a prompt for an AI assistant and read the suggested script back, without needing an API key.
- **Triggers and hotkeys.** A background trigger starts a macro when an image, a pixel colour or a piece of text appears in a window. Global hotkeys (Ctrl+Shift+R, S, P) control recording and playback while the window is hidden, and the app keeps running in the tray.

```mermaid
flowchart LR
  REC["Recorder (pynput hooks)"] --> M[("Macro: actions + metadata, JSON .mrj")]
  UI["Qt UI: ribbon, action list, command palette, dialogs"] <--> M
  M --> OPT["Optimiser: pattern detection, RDP path simplify"]
  M --> PLAY["Player: timing, control flow, variables"]
  PLAY --> VIS["Vision: OpenCV template match, pixel search, Tesseract OCR"]
  VIS --> CAP["Window capture: GDI or DXGI"]
  PLAY --> OUT["Input: mouse and keyboard events, window focus"]
  TRIG["Triggers and hotkeys"] --> PLAY
  DBG["Debugger: console, variables, step"] <--> PLAY
```

## Run it

Windows 10 or 11 and Python 3.11. OCR also needs [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki).

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
python tests_optimiser_smoke.py              # optimiser smoke test
pyinstaller Macro_Recorder_Onefile.spec      # optional: a single .exe
```

Example scripts are in [`examples/`](examples). Open them from File, then Open.

## Honest notes

- This is a personal project and still in progress. A known issue is that playback can run faster than the original timing on some machines.
- Global input hooks and synthetic input are Windows-specific. The app is meant for automating your own desktop work, not for games or for sites whose terms forbid automation.

## License

Copyright (c) 2026 Josephat Mugisha. All rights reserved. The source is public to read and evaluate; see [`LICENSE`](LICENSE).
