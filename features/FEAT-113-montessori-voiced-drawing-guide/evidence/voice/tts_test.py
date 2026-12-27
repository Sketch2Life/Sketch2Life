import time, pathlib
from vieneu import Vieneu
root = pathlib.Path(__file__).parent
m = str(root / "tts_models" / "vieneu")
c = str(root / "tts_models" / "codec")
t0 = time.time()
engine = Vieneu(mode="v3turbo", backbone_repo=m, device="cpu", backend="onnx", precision="fp32",
                onnx_repo=m, onnx_dir=m + "/onnx_update", codec_repo=c, codec_dir=c, threads=4)
print("load", round(time.time() - t0, 1))
tests = {
    "intro": "Hôm nay mình cùng vẽ chú mèo.",
    "step": "Tai mèo nghe được tiếng động rất nhỏ ở xa.",
    "safety": "Hỏi chủ trước khi vuốt mèo lạ nhé.",
}
out = root / "tts_out"
out.mkdir(exist_ok=True)
for name, text in tests.items():
    t = time.time()
    audio = engine.infer(text, voice="Hải Đăng", max_new_frames=240, max_chars=100)
    engine.save(audio, str(out / f"{name}.wav"))
    print(name, round(time.time() - t, 1), (out / f"{name}.wav").stat().st_size)
