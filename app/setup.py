"""Bootstrap a private environment and verify each speech asset before use."""

import hashlib
import os
from pathlib import Path
import subprocess
import venv
import sys

app = Path(__file__).resolve().parent
os.chdir(app.parent)
assets = Path("work/asr")
assets.mkdir(parents=True, exist_ok=True)
mac = sys.platform == "darwin"
if mac:
    python = Path(sys.executable)
else:
    python = Path("work/desk2/Scripts/python.exe").resolve()
    if not python.exists():
        venv.create("work/desk2", with_pip=True)
    subprocess.check_call([python, "-m", "pip", "install", "-r", app / "requirements.txt"])
base = "https://huggingface.co/onnx-community/whisper-small.en/resolve/482fb8ba081b6e906f92efe103622316b2a0cc69/"


def valid(path, expected):
    if not path.exists():
        return False
    with path.open("rb") as reader:
        return hashlib.file_digest(reader, "sha256").hexdigest().upper() == expected


for line in (app / "models.txt").read_text("utf-8-sig").splitlines():
    if not line.strip():
        continue
    name, expected = line.split()
    dest = assets / name
    if valid(dest, expected):
        continue
    url = base + ("onnx/" if name.endswith(".onnx") else "") + name
    temp = dest.with_suffix(".part")
    subprocess.check_call(["curl" if mac else "curl.exe", "-fL", "--retry", "2", url, "-o", temp])
    if not valid(temp, expected):
        raise ValueError(f"Failed checksum for {name}")
    temp.replace(dest)
subprocess.check_call([python, app / "shorten.py"])
if mac:
    subprocess.check_call([python, "-c", "import mac, voice; voice.Whisper()"], cwd=app)
    sys.exit(0)
subprocess.check_call([python, "-c", "import pilot, voice; voice.Whisper()"], cwd=app)
subprocess.Popen([python.with_name("pythonw.exe"), app / "pilot.py"])
