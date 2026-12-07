# FEAT-101 speed research (2026-11-28)

Basis for section 7 of `../plan/PLAN_REV2.md`. Three kinds of figure, always marked: **measured** here or in an earlier
feature, **published** by a vendor or author for their own setup, **estimate** from the two.

## 1. Where the time goes after "approve"

| Part | Figure | Source |
|---|---|---|
| Voice | about 15 clauses, one call every 6 s, 1.5 s of work each; the first render waited until the voice ended, 126 s after the request | measured, FEAT-098 evidence (one app run) |
| Pictures | 12 pictures in 73 s of function time | measured, FEAT-099 |
| Scene preparation | 1.4 to 6.1 s a scene | measured, FEAT-099 |
| Drawing 6 scenes (42 s video) | 39.1 s one after another | measured, `../evidence/offline_speed.json` |
| Assembly | about 5.3 s: every scene encoded a second time (about 3.8 s), join 0.2 s, sound 0.93 s | measured, same file |

Machine of the offline figures: a PC with 32 logical processors. No model, GPU or network call.

## 2. Why the voice is slow (read in code)

- `orchestrator.py::_narrate_all` asks for one clause, waits, then asks for the next.
- `modal_narration.py` uploads two files to a Modal Volume per clause, starts a call, then looks for the answer once a
  second.
- The worker `synthesize-narration-clause` reloads the Volume before every clause.
- So about 4.5 of every 6 s are not speech work (6 minus 1.5; the split between upload, start, reload and waiting was
  not measured).

## 3. Drawing and encoding (measured here)

| Test | Result |
|---|---|
| Scenes in 1, 3 and 6 warm processes | 39.1 s, 17.6 s, 12.4 s for the six scenes |
| Slowest scene, share of own time | bending of moving parts (many small mesh cells) about half; resizing 15% |
| Bending cell 8 (today), 16, 24 pixels, slowest scene | 10.33 s, 6.52 s, 5.75 s (`../evidence/offline_warp.json`) |
| Picture change against today | cell 16: no pixel differs by 24 grey levels or more in any frame; cell 24: at most 0.001% of pixels |

The cell test used one drawing (a bee: wings). Legs and wheels were not compared.

| Encoder, one 163 to 181 frame scene | Seconds | KB | SSIM to the frames |
|---|---|---|---|
| medium, CRF 18 (today) | 0.47 | 1096 | 0.995 |
| faster, CRF 19 | 0.36 | 943 | 0.990 |
| veryfast, CRF 19 | 0.28 | 839 | 0.984 |
| veryfast, CRF 21, animation tune | 0.28 | 765 | 0.979 |
| ultrafast, CRF 21 | 0.25 | 2399 | 0.995 |

Encoding is a small share, so a hardware encoder on a GPU would save at most a few seconds and add a GPU container.
Not proposed.

## 4. Writing model (vLLM)

Today (`qwen_vllm.py`): one request at a time (`max_num_seqs` 1), MTP speculative decoding with 3 tokens (an earlier
measurement found it doubles single-request speed), xgrammar without free whitespace, context 32,768. Pinned vLLM
0.34.0. Cold load about 192 s (measured earlier).

| Item | What was found |
|---|---|
| Several prompts in one call | the offline engine batches a list of prompts; today one prompt is sent, and one request is allowed. Gain on this model not measured |
| Prefix caching on hybrid models | vLLM developer-preview docs (26 November 2026) describe it with MTP through ReplaySSM and extra flags; whether pinned 0.34.0 supports it is not known. The model has hybrid layers (an earlier run crashed with an FP8 KV cache) |
| Open reports | issues describe prefix cache and MTP faults on hybrid Qwen models, including silent loss of cache hits and wrong output |
| Speculative decoding | Red Hat measured gains at every load level, for another model and method |

Order of worth: batch the calls; try 2 and 4 draft tokens; prefix caching last, only with an output comparison.

## 5. Cold starts

| Item | What was found |
|---|---|
| Modal memory snapshot | `enable_memory_snapshot=True`; the GPU form adds `experimental_options={"enable_gpu_snapshot": True}` and is labelled alpha. Modal states 3 to 10 times faster starts for initialisation-heavy functions |
| Limits stated by Modal | deployed apps only; single GPU; can interact poorly with `torch.compile`; stale after redeploy; does not speed up reading weights; the first few starts create it |
| vLLM sleep mode | level 1 moves weights to CPU memory and drops the cache, so it can be snapshotted; enabled with `enable_sleep_mode=True`; CPU memory must hold the weights |

Whether this model restores correctly is not known. It needs a GPU trial.

## 6. Painting, cutting, voice models

| Item | Published figure |
|---|---|
| FLUX 3 klein | 16 steps, about 31 GB BF16 or 26 GB FP8; no speed figure |
| FLUX.2 klein 4B | Apache 2.0, 4 steps, about 13 GB, "under a second"; one guide reports about 0.3 s on GB200, 1.2 s on RTX 5090 |
| `torch.compile` on FLUX.1-dev, H100 | 6.7 s to 4.5 s; compile 67.4 s, or 9.6 s regional (2.4 s with a warm cache) |
| PyTorch "flux fast", FLUX.1, H100 | about 2.5 times in total, including lossy FP8; shares per step are only in charts |
| SAM 3 | about 30 ms an image on H200 (best case), about 1.1 s on P100; one image can take several text prompts |
| VieNeu v3 Turbo, CPU | int8 about 1.6 times faster than fp32 (real-time factor 0.37 against 0.62 on the package page) |
| VieNeu v3 Turbo, GPU | `infer_batch` runs many texts at once (batch up to 32); 16 streams on an RTX 3060 at 0.5 to 0.6 each |

None of these was measured on this project's models, images or Modal machines, except SAM 3 memory (3.95 GB peak on
L4, FEAT-099).

## Sources

- https://docs.vllm.ai/en/latest/features/automatic_prefix_caching/
- https://docs.vllm.ai/en/latest/features/sleep_mode/
- https://docs.vllm.ai/en/latest/features/structured_outputs.html
- https://github.com/vllm-project/vllm/issues/54360
- https://github.com/vllm-project/vllm/issues/47194
- https://developers.redhat.com/articles/2026/04/16/performance-improvements-speculative-decoding-vllm-gpt-oss
- https://blog.vllm.ai/2025/10/26/sleep-mode.html
- https://modal.com/docs/guide/memory-snapshots
- https://modal.com/docs/examples/gpu_snapshot
- https://huggingface.co/black-forest-labs/flux-3-image-klein
- https://huggingface.co/black-forest-labs/FLUX.2-klein-4B
- https://docs.jarvislabs.ai/tutorials/running-flux2-klein
- https://docs.pytorch.org/devlogs/inductor/2026-05-11-torch-compile-and-diffusers/
- https://pytorch.org/blog/presenting-flux-fast-making-flux-go-brrr-on-h100s/
- https://developer.nvidia.com/blog/double-pytorch-inference-speed-for-diffusion-models-using-torch-tensorrt/
- https://docs.ultralytics.com/models/sam-3
- https://pypi.org/project/vieneu/
- https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo
