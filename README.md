# PetalPilot — Free Skydive alternative for Windows and macOS

[Website](https://govindusasanka.github.io/petalpilot/) · [Download for Windows](https://github.com/GovinduSasanka/petalpilot/releases/latest/download/PetalPilot-Windows.zip) · [Mac preview and installation](app/Mac.md) · [Windows commands](app/Guide.md) · [Report a bug](https://github.com/GovinduSasanka/petalpilot/issues)

![PetalPilot, a pink flower with a pointer, responding to Open Chrome](docs/social.png)

PetalPilot is an open-source voice assistant with local English speech recognition. On Windows, choose a window or display, speak in English, and watch the cursor move. A small animated flower at the top of the screen responds to the microphone. Click it for settings, typed requests and results.

**Independent beta.** Local commands and speech recognition are free. Optional visual control uses your ChatGPT sign-in through Codex CLI. Account access, model availability and usage limits apply. This project is unaffiliated with OpenAI.

## Install on Mac · Apple Silicon preview

On macOS 14 or later, install Python 3.11, extract the [Mac source ZIP](https://github.com/GovinduSasanka/petalpilot/archive/refs/heads/main.zip) and run `bash Setup.command` in that folder. Reopen with `bash Start.command`. Click the flower below the notch and say “Open Safari”. Click again or say “stop listening” to end the session.

The Mac flower animates with your voice. Move the pointer, scroll, click, select numbered grid cells, launch apps and dictate locally. Commands act immediately while listening. Allow Microphone and Accessibility in System Settings. Windows screen capture and ChatGPT are separate. [Mac commands, permissions and troubleshooting](app/Mac.md)

## Install on Windows

1. Install [Python 3.11 x64](https://www.python.org/downloads/windows/) with the Windows py launcher. For Live desktop, install [FFmpeg](https://www.gyan.dev/ffmpeg/builds/) with gfxcapture and gdigrab on PATH. Development used FFmpeg 8.1.2.
2. Extract the [release ZIP](https://github.com/GovinduSasanka/petalpilot/releases/latest/download/PetalPilot-Windows.zip) into a writable folder. Run **Setup.cmd**. It creates a virtual environment, installs packages and checks each downloaded Whisper asset against [SHA-256 hashes](app/models.txt). Allow time for several hundred MB of downloads. Reopen with **Start.cmd**.
3. Click the flower, select **Practice**, then **Start session**. Click the notes field and say “Type hello”. Double-tap Esc to stop.
4. For visual commands, install [Codex CLI](https://github.com/openai/codex), sign in with ChatGPT and enable **Use ChatGPT** before starting. Try “Click the blue button” in Practice. No API key field is needed.

## What can I say on Windows?

| Example | How it works |
| --- | --- |
| Open Chrome | Launches the installed browser directly |
| Choose the fourth profile | Reads the visible profile cards with Windows UI Automation |
| Open a new tab | Checks for an additional Chrome tab |
| Read the new tab | Displays accessible labels and controls in the menu |
| Zoom in, then “A little more” | Uses the previous zoom direction |
| Type hello | Inserts literal text in local mode |
| Click the blue button | Uses the selected frame and ChatGPT |
| Draw a diagram of a water cycle | Generates a local HTML preview with ChatGPT |

For the Chrome sequence use **Live desktop**, keep the picker visible and give one command at a time. The app cannot select a hidden profile or reliably interpret every website. Local response times depend on hardware. Visual reasoning makes a remote request per step.

## Windows control and privacy

- **Actions run immediately.** There is no wake word or review prompt. Other voices and recognition errors can trigger input. Start with Practice. Avoid sensitive screens, privileged apps and consequential tasks.
- Move the mouse during a glide to interrupt. Click the stop square, press **Esc twice** or use **Ctrl + Alt + F9** to end a session. Stopping cannot undo actions or retract submitted requests.
- Speech runs locally with Whisper small.en. Live desktop uses a rolling in-memory capture up to 15 fps. A selected window limits capture. Commands such as launching apps and arranging windows can still affect other windows.
- ChatGPT is off by default. When enabled, visual reasoning sends selected frames, requests and conversation context through Codex. Project revisions can send previous generated source. No continuous microphone feed is sent to ChatGPT. Websites receive normal network requests. Treat model decisions as fallible.
- English Chrome labels, app versions, permissions and scaling affect results. No elevated or secure desktop support.

## Development

On Mac after setup, run `work/mac/bin/python -m unittest discover -s tests -p test_mac.py`. On Windows run `py -3.11 app/setup.py` from a checkout. With dependencies installed, run `work\desk2\Scripts\python.exe -m unittest discover -s tests`. The static website lives in [docs](docs). Serve it with `py -m http.server 8000 -d docs`.

[Architecture and project comparison](DESIGN.md) · [MIT license](LICENSE) · [Third-party credits](NOTICE.md)

