# Read Aloud: design decisions

Read Aloud is an offline Windows app that reads selected text aloud in a natural, human-like voice.
It does not depend on any cloud AI service. Decisions recorded on 2026-12-20.

## Product

| Topic | Decision |
|---|---|
| Purpose | Text-to-speech: read the selected text aloud with natural pauses at commas, full stops and paragraphs |
| Platform | Windows 10 and 11, 64-bit |
| Language (v1) | English only |
| Name | **Read Aloud** (chosen 2026-12-24; before that ALISHA Read-a-Loud, then Alisha Read Aloud) |
| Distribution | Free and open source on GitHub |
| Default voice | **af_heart** (American female), chosen on 2026-12-20 after comparing 17 sample clips |
| Mood presets (later) | Calm: af_heart + bf_emma, slower. Soothing: af_heart + af_nova, slower. Energetic: af_sarah, slightly faster |

## Voice engine

- Model: **Kokoro-82M** (`hexgrad/Kokoro-82M`, Apache-2.0), ONNX build.
- Runtime: ONNX Runtime on the CPU (about 7× faster than real time on an i9-14900KF; the first sentence is ready in about 0.4 s).
- GPU, changed from the original plan (2026-12-20): DirectML can't run Kokoro (it fails on ConvTranspose), and the CUDA build adds about 2 GB plus an uncertain RTX 50-series compatibility. The engine uses CUDA automatically when `onnxruntime-gpu` is installed, tests it, and falls back to the CPU if it fails. The installer ships the CPU build.
- The model is downloaded on first run and checked against a SHA-256 checksum. After that the app works fully offline.

## Smart punctuation (optional, uses Ollama)

- **Off by default.** Turned on with the "Smart punctuation (uses Ollama)" setting.
- Model choice: **auto-pick**. The app uses a suitable model that is already installed (on the dev PC: `qwen3.5:9b-q4_K_M`). If there is none, it offers to download `qwen2.5:3b` (~2 GB) through Ollama.
- The model may only fix punctuation, capitals and layout. If it changes any words, the app uses the original text instead.
- If Ollama is not running, the app skips this step and uses the built-in text-cleanup rules only.

## Ways to start reading

| Where | How |
|---|---|
| Any app | A floating "Read Aloud" button appears beside selected text, plus a global hotkey and the tray-icon menu |
| Chrome, Edge, Brave | Right-click menu entry "Read Aloud", from one Chromium extension |
| Firefox | Right-click menu entry, from a separate Firefox build of the extension (signed by Mozilla) |
| File Explorer | Right-click menu entry "Read Aloud" on .txt, .md, .docx and .pdf files (Windows 11: under "Show more options") |
| Word and classic Outlook (desktop) | COM add-in in C# (built with the compiler included in Windows). Word: right-click entry on text menus and a ribbon group. Outlook: right-click entry on the message list and ribbon buttons |
| Word on the web and new Outlook | Office web add-in (Word: right-click entry; Outlook: ribbon button only) |

## Tech stack

- Python 3.12 and PySide6 for the tray app and its windows.
- kokoro-onnx for speech, and sounddevice for audio playback.
- Reading the selection: the app sends Ctrl+C, reads the copy and restores the user's clipboard. The floating button appears after a drag or double-click inside a window; the pointer shape isn't used, because Chrome and PDF viewers use their own text cursors.
- Local bridge on 127.0.0.1:47821, with no token. Requests with a web-page Origin are refused. Browser-extension origins, local programs (no Origin) and the configured Office add-in host are allowed. The Host header is checked against DNS rebinding.
- Packaging: PyInstaller (one .exe) and an Inno Setup installer.

## Open items

- License: the .exe bundles espeak-ng (GPL-3.0), so GPL-3.0 for the whole project is the simplest compliant choice.
- Code signing: Smart App Control on the dev PC blocks the unsigned Read_Aloud.exe. Options include SignPath Foundation (free for open-source projects) and Azure Trusted Signing (paid).
- Office web add-in: needs HTTPS hosting (planned: GitHub Pages), then sideloading.
- Install Firefox on the dev PC to test the Firefox extension.
- Install Inno Setup 6 to build the installer.
