# Why Windows native controls?

[OpenSkydive](https://github.com/UllrAI/OpenSkydive/blob/main/docs/architecture.md) combines macOS accessibility information with screen capture and interrupts work when the user takes over. A named control gives an agent a more stable target than a guessed pixel. PetalPilot uses Windows UI Automation for profile cards, tabs and readable labels. The visual path checks for stale images, changed focus and pointer movement before dispatch.

[MuseDive](https://github.com/notef-neighbor/musedive-iphone/blob/main/Sources/Core/ActionSettle.swift) waits for visible changes after input, with a time limit for animated screens. Its iPhone design relies on ReplayKit, AssistiveTouch and an external Bluetooth input device. Windows can issue native input directly. PetalPilot verifies specific Chrome outcomes, including the profile and tab count. The general visual loop uses a short delay and another frame, so slow pages can still be challenging.

Both projects were reviewed as references. PetalPilot has its own Windows implementation.

## From speech to action

1. voice.py processes English microphone audio locally. pilot.py also accepts typed requests.
2. navigator.py handles recognized commands. stream.py captures the selected display and launches known apps. desktop.py handles bounded mouse and keyboard operations.
3. With ChatGPT enabled, brain.py requests structured JSON over the local Codex app-server connection. The visual loop can take up to six actions. Each step uses a current frame. No model-generated shell commands are executed by this controller.
4. bloom.py animates a pre-rendered atlas from render.py. The website uses a separate WebGL mesh with a static poster for mobile and reduced motion.
5. studio.py saves generated projects under Projects. Review generated files before opening them outside the preview.

