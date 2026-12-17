# PetalPilot | Windows

Open **Start.cmd**. Click the pink flower at the top of the screen. Choose **Live desktop** for the display you want to use, keep **Listen on start** selected, then click **Start session**. Wait for Listening. Use short spoken instructions or type and press Enter. The app does not require a wake word.

## Chrome walkthrough

1. Say “Open Chrome.” Use Live desktop so PetalPilot follows the new window. The individual-window mode stays scoped to one window and ends when that window closes.
2. With the profile picker visible, say “Choose the fourth profile.” The app reads Chrome's accessible profile cards left to right, row by row. It excludes Add and Guest. It checks the resulting Chrome profile button before reporting success. If the picker isn't visible, use Chrome’s profile menu to display the picker first. The app will not guess a profile or read stored Chrome profile files.
3. Say “Open a new tab.” It checks that another tab appeared. Say “Read the new tab.” The flower expands to show text from the page and a list of accessible controls. This is an on-screen answer. Long pages are summarized by their first visible labels.
4. Try “Zoom in”, “A little more”, “Zoom out”, “Reset zoom”, “Switch to the second tab”, “Go back”, “Switch to the Excalidraw tab” or “Reopen the last tab”. “Close this tab” will not close a last visible tab. Keep the intended Chrome window in front.
5. “Open Excalidraw”, “Open Google Flights”, “Open YouTube”, “Open TradingView” and “Search YouTube for guitar lessons” use Chrome navigation. Search terms are sent to the named site. “Open VS Code” followed by “Put VS Code on the left and Chrome on the right” arranges both windows on the selected display. Standard desktop installs are expected.

## Projects and drawing with ChatGPT

Say “Draw a labeled diagram of photosynthesis” or “Build an HTML tic-tac-toe game with confetti when someone wins.” PetalPilot runs a separate ChatGPT task while keeping local controls available. Wait for the local preview, then say “Edit the project to add a score counter” or “Revise the diagram to add a legend”. Each revision creates a new file. Say “Cancel project” to abandon an unfinished request.

Previews open in your default browser in a sandboxed frame. The source is saved as plain text alongside each preview under Projects. App requests also try to open the source in VS Code. These are standalone projects, not changes to an existing repository or a live Excalidraw canvas. Inspect generated code before running it elsewhere. Project requests use words and the previous project source, without a desktop image.

## Control and stopping

Local desktop commands act directly. These include visible Chrome profile selection, tabs, searches, named sites, opening applications, zoom, window layout, scroll, pointer movement and Start or taskbar shortcuts. “Stop recording in OBS” targets the visible Stop Recording control and respects any confirmation from OBS. The first three Chrome steps were tested on four synthetic profiles. OBS, site-specific navigation, and split-screen behavior can vary by app version and were not all tested live.

Follow through is on by default. PetalPilot executes model-directed clicks, typing and keys immediately and checks progress for up to six steps per request. Turn Follow through off for one action at a time. Neither setting prompts for approval. If the target changes or your mouse moves during a glide, the task can stop. Keep the intended app visible. Use Stop or double Escape to end the session. Avoid background speech, sensitive data, untrusted sites and consequential tasks.

Move your mouse during a glide to take over. Say “Cancel” to drop the queue. Use the status square, Stop, double Escape or Ctrl + Alt + F9 to end a session. Use a physical stop for an immediate interruption. Mute around other speakers. Previously submitted requests cannot be recalled. The app does not control elevated windows or secure prompts.

## What runs where

Speech is transcribed locally with Whisper small.en on the CPU. Desktop mode uses a rolling Windows Graphics Capture video stream with a maximum of 15 frames per second and a GDI fallback. Window mode samples only one window. Local navigation uses Windows UI Automation. With Use ChatGPT enabled, complex visual requests send the current frame, instructions and conversation to the configured model through your signed-in Codex CLI. This is not a continuous cloud audio/video stream. Your account limits apply. Avoid sensitive displays.

Controls vary with Chrome versions, language and website accessibility. The English interface was tested on this PC. There is no promise of autonomous play on third-party games, gesture-by-gesture editing in every application, or automatic posting to social networks.


## Local mode

Use ChatGPT is off by default. Try “Type hello” in a focused field or “Press Home”. Type inserts the phrase after the prefix, including recognized punctuation. Give one command at a time. In Practice, click the notes area first. For visual instructions like “Click the blue button”, stop and enable Use ChatGPT before restarting the session.
