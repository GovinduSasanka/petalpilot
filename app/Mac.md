# PetalPilot for Mac

This source preview targets Apple Silicon running macOS 14 or later. Intel Macs are untested. It uses local English Whisper and a small floating panel. Screen capture, Chrome profile reading, cursor control and ChatGPT are Windows-only.

## First run

1. Install [Python 3.11 for macOS](https://www.python.org/downloads/release/python-3119/) using the universal2 installer. Open a fresh Terminal.
2. Download and unzip the [source ZIP](https://github.com/GovinduSasanka/petalpilot/archive/refs/heads/main.zip). In Terminal type `cd ` including the space, drag the extracted folder into Terminal and press Return.
3. Run `bash Setup.command`. Keep Terminal open. Setup installs packages in `work/mac`, downloads several hundred MB of model files, checks their hashes and opens the app. Rerun setup if interrupted. To reopen later run `bash Start.command` from the same folder.
4. Leave **Enable Mac control** unchecked. Enter “Type hello” and press Return. Try **Listen once**, allow microphone access when prompted and say “Type hello” when Listening appears. Each press accepts one utterance and times out after 30 seconds.

## Desktop commands

Enable **Enable Mac control** only when ready. Nearby speech and transcription mistakes can trigger actions. App launches happen immediately. For typing and shortcuts, switch to the intended app within three seconds. Click Cancel to stop a pending action. The frontmost app at delivery receives it. Avoid terminals, password fields and sensitive tasks.

| Say or enter | Result |
| --- | --- |
| Open Safari, Open Chrome, Open Finder, Open Notes | Launch the installed app |
| New tab, Open a new tab | Command-T |
| Zoom in, Zoom out, Reset zoom | Command with =, - or 0 |
| Undo | Command-Z |
| Type hello | Insert the words after Type, including any recognized punctuation |

In System Settings → Privacy & Security, check Microphone for speech and Accessibility for typing and shortcuts. Allow the app macOS identifies as the launcher, typically Terminal, only if you trust it. Quit and reopen the launcher after permission changes. Practice with typed commands needs neither permission. No screen recording access is needed.

## Build a standalone Apple Silicon app

After setup, run `work/mac/bin/python -m pip install pyinstaller==6.22.3` and `work/mac/bin/pyinstaller PetalPilot.spec` from the repository root. The local build in `dist/PetalPilot.app` includes the speech model and Python runtime. It is ad hoc signed for local use. Run `dist/PetalPilot.app/Contents/MacOS/PetalPilot --self-test` to check the bundled runtime without opening the microphone.

The microphone meter shows input while listening. The transcript shows what the model heard. Unrecognized speech stays in the notes in Practice and triggers no action in Mac control mode.
