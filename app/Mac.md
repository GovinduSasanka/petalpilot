# PetalPilot for Mac

This source preview targets Apple Silicon running macOS 14 or later. Intel Macs are untested. The flower sits just below the notch on your main display. On displays without a notch it sits at the top center.

## First run

1. Install [Python 3.11 for macOS](https://www.python.org/downloads/release/python-3119/) using the universal2 installer. Open a fresh Terminal.
2. Unzip the [source ZIP](https://github.com/GovinduSasanka/petalpilot/archive/refs/heads/main.zip). In Terminal type `cd ` including the space, drag the extracted folder into Terminal and press Return.
3. Run `bash Setup.command`. Leave Terminal open while using the source build. Setup verifies several hundred MB of local Whisper assets. Reopen later with `bash Start.command`. If you already have a built PetalPilot.app, open it directly instead of running steps 1–3.
4. Click the flower and allow microphone access. Wait for the waveform. Say “Open Safari”. For input, enable Accessibility under System Settings → Privacy & Security for PetalPilot or the launcher shown by macOS. You may need to relaunch after granting access. Right-click the flower for permissions, examples and Quit.

**Commands run immediately.** Each session listens continuously until you click the flower again or say “stop listening”. Nearby voices and recognition errors can cause unintended input. Avoid sensitive tasks. Speech is processed locally. Named targets use Accessibility labels. No screen recording or ChatGPT is used on Mac.

## Control your Mac

| Say | Result |
| --- | --- |
| Open Safari, Open Chrome, Open Finder, Open Notes | Launch or switch to an installed app from the supported list |
| Move to center, Move right 200, Move down a little | Glide the pointer. Move the mouse manually to interrupt |
| Show grid, then five, then three | Move to a numbered cell, then narrow the target. Say up to three numbers, one at a time |
| Point to Search | Move to a unique matching accessible label in the focused window when available |
| Click, Double click, Right click | Click at the pointer. Check the position first |
| Hide grid | Dismiss the grid |
| Scroll down, Scroll up a little, Scroll right | Smoothly scroll under the pointer |
| New tab, Zoom in, Zoom out, Reset zoom, Go back | Send shortcuts to the frontmost app |
| Type hello | Insert the words after Type into the focused field |
| Stop listening | End the session |

Wait for movement to finish before speaking the next command. If a label is missing or ambiguous, use the grid. The Mac version supports specific English commands. Windows visual reasoning and Chrome profile reading remain separate.

## Build a standalone Apple Silicon app

After setup, run `work/mac/bin/python -m pip install pyinstaller==6.22.3` and `work/mac/bin/pyinstaller PetalPilot.spec` from the repository root. The local build in `dist/PetalPilot.app` includes the speech model and Python runtime. It is ad hoc signed for local use. Run `dist/PetalPilot.app/Contents/MacOS/PetalPilot --self-test` to check the bundled runtime without opening the microphone.
