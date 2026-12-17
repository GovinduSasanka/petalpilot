# Credits

PetalPilot code is MIT licensed. Dependencies retain their own licenses.

- Website motion direction uses [Opus Motion](https://github.com/GovinduSasanka/opus-motion-library/tree/main/.claude/skills/opus-motion) by Govindu Sasanka, MIT. The CSS adapts its looping gradient orb and title entrance patterns.
- [Three.js](https://threejs.org/) 0.187.0, [MIT](docs/three-license.txt). The bundled module exports WebGLRenderer, Scene, OrthographicCamera, SphereGeometry, ShaderMaterial and Mesh. It was bundled with esbuild using ESM and minification.
- Manrope via Fontsource, [OFL](docs/font-license.txt).
- [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/) and [other Python dependencies](app/requirements.txt) are installed separately. The [Whisper small.en ONNX assets](https://huggingface.co/onnx-community/whisper-small.en) are downloaded during setup.
- FFmpeg and Codex CLI are separate installations. No credentials, voice models or reference project sources are bundled.

