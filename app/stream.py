import threading, os, subprocess, re, time, shutil
from pathlib import Path
from PIL import Image
from desktop import *


class Stream:
    def __init__(self, handle, rect):
        self.handle, self.rect = handle, rect
        self.done = threading.Event()
        self.proc = None
        self.frames = 0
        self.current = None
        self.fail = ""
        self.backend = ""
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def close(self):
        self.done.set()
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        self.current = None

    def loop(self):
        x, y, r, b = self.rect
        w = r - x
        h = b - y
        exe = shutil.which("ffmpeg") or next(
            Path(os.environ["LOCALAPPDATA"]).glob(
                "Microsoft/WinGet/Packages/Gyan.FFmpeg*/ffmpeg*/bin/ffmpeg.exe"
            ),
            None,
        )
        if not exe:
            self.fail = "FFmpeg missing"
            return
        width = min(1440, w)
        height = round(h * width / w / 2) * 2
        base = [
            str(exe),
            "-v",
            "error",
            "-nostdin",
            "-filter_threads",
            "2",
            "-filter_complex_threads",
            "2",
        ]
        modes = [
            (
                "Windows video",
                [
                    "-filter_complex",
                    f"gfxcapture=hmonitor={self.handle}:capture_cursor=0:display_border=1:max_framerate=15:width={width}:height={height}:resize_mode=scale,hwdownload,format=bgra",
                ],
            ),
            (
                "Desktop video",
                [
                    "-f",
                    "gdigrab",
                    "-draw_mouse",
                    "0",
                    "-framerate",
                    "12",
                    "-offset_x",
                    str(x),
                    "-offset_y",
                    str(y),
                    "-video_size",
                    f"{w}x{h}",
                    "-i",
                    "desktop",
                    "-vf",
                    f"scale={width}:{height}:flags=fast_bilinear,format=bgra",
                ],
            ),
        ]
        for mode, args in modes:
            if self.done.is_set():
                return
            try:
                self.backend = mode
                self.proc = p = subprocess.Popen(
                    base
                    + args
                    + [
                        "-threads",
                        "1",
                        "-fps_mode",
                        "passthrough",
                        "-pix_fmt",
                        "bgra",
                        "-f",
                        "rawvideo",
                        "pipe:1",
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )

                def watchdog(child):
                    if (
                        not self.done.wait(2.5)
                        and child.poll() is None
                        and self.frames == 0
                    ):
                        child.terminate()

                threading.Thread(target=watchdog, args=(p,), daemon=True).start()
                size = width * height * 4
                while not self.done.is_set():
                    buf = p.stdout.read(size)
                    if len(buf) != size or self.done.is_set():
                        break
                    self.current = (
                        self.frames + 1,
                        time.monotonic(),
                        width,
                        height,
                        buf,
                    )
                    self.frames += 1
            except OSError:
                pass
            finally:
                if self.proc and self.proc.poll() is None:
                    self.proc.terminate()
                if self.proc:
                    self.proc.wait()
                    self.proc.stdout.close()
        if not self.done.is_set():
            self.fail = "Stream stopped. Restart the session."

    def latest(self):
        f = self.current
        if f:
            return f[1], Image.frombytes("RGB", (f[2], f[3]), f[4], "raw", "BGRX")


def display_point(rect, s):
    x, y, r, b = rect
    return (
        x + min(r - x - 1, round(s["x"] * (r - x) / 1000)),
        y + min(b - y - 1, round(s["y"] * (b - y) / 1000)),
    )


def app_path(app):
    p = Path(os.environ["SystemRoot"]) / "System32"
    if app in ("notepad", "calculator", "file explorer", "paint"):
        return {
            "notepad": p / "notepad.exe",
            "calculator": p / "calc.exe",
            "file explorer": p.parent / "explorer.exe",
            "paint": p / "mspaint.exe",
        }[app]
    sub = {
        "chrome": "Google/Chrome/Application/chrome.exe",
        "edge": "Microsoft/Edge/Application/msedge.exe",
        "firefox": "Mozilla Firefox/firefox.exe",
    }[app]
    return next(
        (
            Path(os.environ[key]) / sub
            for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
            if key in os.environ and (Path(os.environ[key]) / sub).is_file()
        ),
        None,
    )


def local_app(text):
    m = re.fullmatch(
        r"(?:(?:hey |okay |ok |so |please |quickly |can you |could you |would you |just |like |go ahead and |pilot )*)(?:open|launch|start|bring up|switch to)(?: up)? (?:the )?(?:google |microsoft |windows )?(chrome|edge|firefox|notepad|file explorer|calculator|paint)(?: browser)?(?: for me| quickly| now| please| real quick| right now)*",
        text,
    )
    return m.group(1) if m else None


def launch(name):
    path = app_path(name)
    if not path or not path.is_file():
        raise ValueError("Application not found.")
    subprocess.Popen([str(path)], close_fds=True)
