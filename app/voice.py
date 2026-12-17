import numpy as np, json, threading, queue
from pathlib import Path
import sys
from collections import deque

BASE = Path(__file__).resolve().parents[1] / "work" / "asr"


if getattr(sys, "frozen", False):
    BASE = Path(sys._MEIPASS) / "asr"


class Whisper:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.token = Tokenizer.from_file(str(BASE / "tokenizer.json"))
        cfg = json.loads((BASE / "generation_config.json").read_text())
        self.ignore = [i for i in cfg["suppress_tokens"] if i < 50256]
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = 5
        opt.log_severity_level = 3
        opt.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.enc, self.dec = [
            ort.InferenceSession(
                str(
                    BASE
                    / (
                        "short.onnx"
                        if key == "encoder_model"
                        else key + "_quantized.onnx"
                    )
                ),
                opt,
                providers=["CPUExecutionProvider"],
            )
            for key in ("encoder_model", "decoder_model_merged")
        ]
        mel = np.linspace(0, 15 + np.log(8) * 27 / np.log(6.4), 82)
        edges = np.where(
            mel < 15, mel * 200 / 3, 1000 * np.exp((mel - 15) * np.log(6.4) / 27)
        )
        ramps = edges[:, None] - np.arange(201)[None, :] * 40
        d = np.diff(edges)[:, None]
        self.bank = (
            np.maximum(0, np.minimum(-ramps[:-2] / d[:-1], ramps[2:] / d[1:]))
            * 2
            / (edges[2:] - edges[:-2])[:, None]
        ).astype("f")

    def hear(self, x, rate):
        x = np.interp(np.arange(0, len(x), rate / 16000), np.arange(len(x)), x).astype(
            "f"
        )[:464000]
        total = min(480000, max(64000, ((len(x) + 24000) // 320 + 1) * 320))
        x = np.pad(np.pad(x, (0, total - len(x))), (200, 200), mode="reflect")
        frames = np.lib.stride_tricks.sliding_window_view(x, 400)[::160][:-1]
        power = np.abs(np.fft.rfft(frames * np.hanning(401)[:-1], axis=1)) ** 2
        f = np.log10(np.maximum(self.bank @ power.T.astype("f"), 1e-10))
        f = ((np.maximum(f, f.max() - 8) + 4) / 4).astype("f")
        hidden = self.enc.run(None, {"input_features": f[None]})[0]
        cache = {
            i.name: np.zeros((1, 12, 0, 64), "f")
            for i in self.dec.get_inputs()
            if i.name.startswith("past")
        }
        ids = [50257, 50362]
        out = []
        for i in range(min(108, 12 + len(x) // 8000)):
            scores, *kv = self.dec.run(
                None,
                dict(
                    input_ids=np.array([ids], dtype="int64"),
                    encoder_hidden_states=hidden,
                    use_cache_branch=np.array([bool(i)]),
                    **cache,
                ),
            )
            v = scores[0, -1, :50257]
            v[self.ignore] = -np.inf
            if not i:
                v[220] = -np.inf
            k = int(v.argmax())
            if k == 50256:
                break
            ids = [k]
            out.append(k)
            for name, val in zip(cache, kv):
                if i == 0 or "decoder" in name:
                    cache[name] = val
        return self.token.decode(out).strip()


def listen(model, stop, event, *, sensitive=False):
    import sounddevice as sd

    rate = int(sd.query_devices(kind="input")["default_samplerate"])
    q = queue.Queue(maxsize=500)

    def callback(a, *args):
        if not stop.is_set() and not q.full():
            q.put_nowait(a[:, 0].copy())

    with sd.InputStream(
        samplerate=rate,
        channels=1,
        blocksize=rate // 50,
        callback=callback,
        dtype="float32",
    ):
        event("ready", None)
        pre = deque(maxlen=14)
        buf = []
        silence = hit = 0
        noise = 0.0002 if sensitive else 0.001
        while not stop.is_set():
            try:
                a = q.get(timeout=0.2)
            except queue.Empty:
                continue
            rms = float(np.sqrt(np.mean(a * a)))
            event("level", min(1, rms * 26))
            if not buf:
                pre.append(a)
                hit = hit + 1 if rms > max(0.0007 if sensitive else 0.0035, noise * 2.8) else 0
                if hit == 0:
                    noise = 0.96 * noise + 0.04 * min(rms, 0.009)
                if hit >= 3:
                    buf = list(pre)
                    pre.clear()
                    silence = 0
                    event("talk", None)
            else:
                buf.append(a)
                silence = silence + 1 if rms < max(0.00045 if sensitive else 0.002, noise * 1.9) else 0
                if silence >= 19 or len(buf) >= 1100:
                    if len(buf) - silence >= 15:
                        event("decode", None)
                        audio = np.concatenate(buf)
                        if sensitive:
                            audio *= min(20, 0.8 / max(0.001, np.max(np.abs(audio))))
                        s = model.hear(audio, rate)
                        if s and not stop.is_set():
                            event("words", s)
                    buf = []
                    hit = 0
                    event("ready", None)
