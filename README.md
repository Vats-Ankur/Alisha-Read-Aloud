<p align="center"><img src="assets/banner.png" alt="Read Aloud" width="100%"></p>

# Read Aloud

Select text anywhere in Windows and hear it read aloud in a natural, human-sounding voice.
Everything runs **offline on your PC**, using the open [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) voice model.
There is no cloud service, no account and no API key.

## Ways to use it

> [!IMPORTANT]
> **You need the Read Aloud app for everything below.** The browser extensions, the Word and Outlook add-ins
> and the File Explorer menu are **not standalone**. They only send text to the Read Aloud Windows app, which
> does the reading. The app must be **installed and running** on the same PC (look for its icon in the system tray).
>
> 1. Install the app from the [releases page](https://github.com/Vats-Ankur/Read-Aloud/releases).
> 2. Start it, and let it download its voice model the first time. To have it always ready, let it start when you sign in to Windows.
> 3. Then add the browser extension or Office add-in you want.

| Where (with the app running) | How |
|---|---|
| Any app | Select text, then click the purple **🔊 Read Aloud** button that appears, or press **Ctrl+Alt+A** |
| Chrome, Edge, Brave, Firefox | Right-click selected text and choose **Read Aloud**, or **Read Aloud: read this page** |
| File Explorer | Right-click a `.txt`, `.md`, `.docx` or `.pdf` file and choose **Read Aloud** (Windows 11: under *Show more options*) |
| Word and classic Outlook (desktop) | Right-click text and choose **Read Aloud**, or use the **Read Aloud** group on the ribbon |
| Word on the web and new Outlook | Office web add-in: a **Read aloud** button, plus **Read Aloud** on Word's right-click menu |
| Tray icon | Read the clipboard, read a file, pause, stop, settings |

The mini player shows the sentence being read, with pause, next sentence, stop and speed controls.

## PC requirements

**No graphics card (GPU) is needed.** Read Aloud runs on the processor.

| | Minimum | Recommended |
|---|---|---|
| Windows | Windows 10 (version 1809), 64-bit | Windows 11, 64-bit |
| Processor | 2 cores (expect pauses between sentences) | 4 or more cores |
| Memory | 4 GB (may be tight) | 8 GB or more |
| Free disk space | 1 GB | 2 GB |
| Internet | Once, to download the voice (about 330 MB) | Same |

The processor and memory figures are estimates from tests with limited cores, not from trials on old PCs. Windows 7, Windows 8 and 32-bit Windows are not supported.

## Features

- **Human-like reading.** Read Aloud pauses naturally at commas, full stops, questions, bullets, headings and paragraphs. It also repairs text copied from PDFs: lines broken mid-sentence and words split with a hyphen.
- **17 voices** (American, British and Hindi-accented English). The default is `af_heart`.
- **Smart punctuation (optional).** A local [Ollama](https://ollama.com) model adds missing punctuation to text that has none. If the model changes any word, the original text is read instead.
- **Privacy.** Text never leaves your PC. Read Aloud's logs record text lengths, never the text itself.

## How the pieces connect

<p align="center"><img src="assets/architecture.png" alt="Architecture: entry points send text over a local bridge to the Read Aloud app, which cleans it, optionally punctuates it with Ollama, voices it with Kokoro and plays it. The entry points are not standalone: the app must be installed and running" width="100%"></p>

<sub>Drawn by `tools/make_diagram.py`; edit that file and rerun it to update the picture.</sub>

The local bridge listens only on 127.0.0.1. It refuses requests that come from web pages, so a website you visit cannot make Read Aloud speak. It accepts requests from browser extensions, from local programs and from the Office add-in host you configure.

## Developer setup

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe tools\download_models.py        # Kokoro model + voices, checksum-verified
.venv\Scripts\pythonw.exe run_read_aloud.pyw             # start the tray app
.venv\Scripts\python.exe -m pytest -q tests              # run the tests
```

### Building the parts

| Part | Command | Output |
|---|---|---|
| Browser extension | `python tools\build_extension.py` | `dist\extension-chromium`, `dist\extension-firefox` (+ zip files for the stores) |
| Word/Outlook desktop add-in | `tools\build_office_desktop.ps1` | `dist\office-desktop\ReadAloudOfficeAddin.dll` (built with the C# compiler included in Windows) |
| Office web add-in | `python tools\build_office_web.py --base-url https://<host>/office-addin` | `dist\office-web` (host it over HTTPS, e.g. GitHub Pages) |
| Windows app | `tools\build_exe.ps1` | `dist\Read_Aloud\Read_Aloud.exe` with all of the above beside it |
| Installer | `ISCC.exe installer\read_aloud.iss` ([Inno Setup 6](https://jrsoftware.org/isinfo.php)) | `dist\Read-Aloud-Setup-<version>.exe` |

### Installing the parts on your PC (from source)

Each part below needs the Read Aloud app running on the same PC; none of them reads text by itself.

- **File Explorer menu and Word/Outlook add-in:** run `tools\register_windows.ps1`. Add `-Autostart` to start Read Aloud when you sign in, or `-Unregister` to remove everything. No administrator rights are needed. Close Word and Outlook first.
- **Chrome, Edge or Brave:** open `chrome://extensions` (or `edge://extensions`), turn on **Developer mode**, click **Load unpacked**, and choose `dist\extension-chromium`.
- **Firefox:** open `about:debugging#/runtime/this-firefox`, click **Load Temporary Add-on**, and choose `dist\extension-firefox\manifest.json`. For a permanent install, the extension must be signed through addons.mozilla.org.
- **Office web add-in:** host `dist\office-web` over HTTPS, then sideload `manifest.word.xml` (Word: *Insert > Add-ins > My Add-ins > Upload*) and `manifest.outlook.xml` (Outlook: *Get Add-ins > My add-ins > Add a custom add-in*). Enter the host's origin under Read Aloud **Settings > Office web add-in host**.

### Notes

- **GPU:** the app uses CUDA when `onnxruntime-gpu` is installed, and falls back to the CPU otherwise. DirectML can't run Kokoro's ConvTranspose layers, so it isn't used. The installer version always uses the CPU. A fast desktop CPU makes speech about 6× faster than real time; old or low-power PCs are much slower (see [PC requirements](#pc-requirements)).
- **Code signing:** Windows Smart App Control blocks unsigned programs, including the Office add-in inside Word. Current releases are not signed yet; see the [code signing policy](#code-signing-policy) and [docs/PUBLISHING_WINDOWS.md](docs/PUBLISHING_WINDOWS.md).

## Project layout

| Path | What it does |
|---|---|
| `read_aloud/text_prep.py` | Text cleanup and sentence splitting with natural pauses |
| `read_aloud/engine.py` | Kokoro engine (GPU when it works, CPU otherwise) |
| `read_aloud/reader.py` | Prepares speech ahead while playing; pause, skip, stop, speed |
| `read_aloud/app.py` | Tray app: reading flow, settings, first-run model download |
| `read_aloud/ui.py`, `read_aloud/settings_ui.py` | Floating button, mini player, selection watcher, settings window |
| `read_aloud/bridge.py`, `read_aloud/client.py` | Local bridge for the extension and add-ins, and its command-line client |
| `read_aloud/winapi.py` | Selection grab with clipboard restore, global hotkey, window and mouse helpers |
| `read_aloud/files.py` | Text from .txt, .md, .docx and .pdf files |
| `read_aloud/smart_punct.py` | Optional Ollama smart punctuation |
| `read_aloud/models.py` | Model download from a pinned Hugging Face revision with checksum checks |
| `browser-extension/` | Chromium and Firefox extension (Manifest V3) |
| `office-addin/desktop/` | Word/Outlook COM add-in (C#) |
| `office-addin/web/` | Office web add-in (Word and Outlook) |
| `installer/read_aloud.iss` | Inno Setup installer |
| `tools/` | Build, download, icon, sample and registration scripts |

## Code signing policy

**Status: releases are not code-signed yet.** The project plans to sign its Windows releases through
SignPath Foundation, subject to its approval, so that Windows (including Smart App Control) can verify
they come from this project and were not changed. The policy below applies to signed releases:

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).

- **Committers and reviewers:** [Ankur Vats](https://github.com/Vats-Ankur)
- **Approvers:** [Ankur Vats](https://github.com/Vats-Ankur)

Only files built from this repository by GitHub Actions will be signed (`Read_Aloud.exe`,
`ReadAloudOfficeAddin.dll` and the installer). Every signing request must be approved by hand. Third-party
libraries bundled with the app keep their own publishers' signatures, or none.
See [docs/PUBLISHING_WINDOWS.md](docs/PUBLISHING_WINDOWS.md) for how releases are built and signed.

## Privacy

This program will not transfer any information to other networked systems unless specifically
requested by the user or the person installing or operating it. See [PRIVACY.md](PRIVACY.md).

## License

Copyright (C) 2026 Ankur Vats. Read Aloud is free software under the
[GNU General Public License v3.0](LICENSE). The Kokoro-82M voice model is Apache-2.0.
