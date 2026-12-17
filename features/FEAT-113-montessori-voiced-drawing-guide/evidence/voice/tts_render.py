import json, pathlib, time, wave
import numpy as np
from vieneu import Vieneu

root = pathlib.Path(__file__).parent
m = str(root / "tts_models" / "vieneu")
c = str(root / "tts_models" / "codec")
data = json.loads((root / "clips.json").read_text("utf-8"))
out = root / "clips_wav"
out.mkdir(exist_ok=True)
engine = Vieneu(mode="v3turbo", backbone_repo=m, device="cpu", backend="onnx", precision="fp32",
                onnx_repo=m, onnx_dir=m + "/onnx_update", codec_repo=c, codec_dir=c, threads=4)
t0 = time.time()
bad = []
for n, (cid, item) in enumerate(data["clips"].items(), 1):
    target = out / f"{cid}.wav"
    if target.exists():
        continue
    parts, rate = [], None
    for clause in item["clauses"]:
        engine.save(engine.infer(clause, voice="Hải Đăng", max_new_frames=240, max_chars=100), str(out / "_t.wav"))
        with wave.open(str(out / "_t.wav")) as w:
            rate = w.getframerate()
            assert w.getnchannels() == 1 and w.getsampwidth() == 2
            parts.append(np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16))
        parts.append(np.zeros(int(rate * 0.25), dtype=np.int16))
    pcm = np.concatenate(parts[:-1])
    with wave.open(str(target), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm.tobytes())
    if len(pcm) / rate < 0.8:
        bad.append(cid)
    if n % 20 == 0:
        print(n, round(time.time() - t0), flush=True)
(out / "_t.wav").unlink(missing_ok=True)
print("done", len(list(out.glob("*.wav"))), "short:", bad)
