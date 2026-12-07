# DAY44-H1: offline cold-start report

## Finding

The shared `qwen_worker` in `deployment/modal/srs_v23/language_audio_app.py` routes drawing and story workloads to the same cached `_load_text_model` / `_load_vllm_text_model` and `qwen_vllm.VllmTextModel`. No reduction can be asserted offline: the dominant work occurs inside vLLM and no compatible persistent cache or GPU snapshot has been validated. The change only instruments imports and metadata; no pins, safety checks or engine settings changed.

## Phases

The image is built from pinned dependencies beforehand; provider provisioning and image startup occur before Python entry. Drawing requests reload/read scratch and verify input hashes; workload-specific marker/checkpoint checks are separate from the loader. Model files are on a read-only volume; metadata, processor and vLLM read from it. The loader imports libraries, reads quantization metadata, loads processor/config, builds `LLM`, and vLLM loads weights, profiles, initializes KV cache, compiles kernels and warms up/captures graphs. The special `{"warmup": true}` call invokes the loader only, not drawing input or its verification. It is not a synthetic inference or an integrity test.

| Phase | Seconds and provenance |
|---|---|
| Provider allocation, image pull/start and module-level imports | Unknown; outside application timers. |
| Scratch volume reload / input read and hash verification | Measured 1.227 / 1.791 s, drawing request; `tmp/day43/latency/applogs-v7-full.txt` lines 6-9. Not model-volume timing. |
| Checkpoint marker, pin and hash checks | Unknown as a separate startup total. The warmup route does not exercise drawing input verification; do not infer full hash verification from this call. |
| Loader imports / quantization metadata reads | Previously unknown; new `import_seconds` and `metadata_seconds` fields record these. They exclude module-level imports. |
| Processor/config | Measured 1.7 s, same v7 log line 187. |
| vLLM LLM construction | Measured 171.0 s, same line; includes following internal spans. |
| Model load including volume reads | Measured 22.141277 s, same log line 133; not pure volume I/O. |
| Engine profile, KV cache and warmup | Measured 102.33 s, same log line 181; nested in construction. |
| JIT kernel warmup | Measured 8.05 s, same log line 151, nested in engine initialization; complete compilation time unknown. Multimodal warmup measured 9.806 s, line 41; may overlap other spans. |
| Overall drawing model-load span | Measured 185.077 s, same log line 188; includes loader work outside the 172.7 s logged processor-plus-engine span. Do not add nested spans. |
| Warmup call end-to-end | Unknown; the above is a drawing call, not the special warmup route. |

Additional historical samples: `tmp/day44/s6/run.log` reports processor 1.5 s and engine 181.9 s; `tmp/day44/s6b/run.log` reports 1.1 and 177.6 s. These are individual observations, not guarantees.

## Ranked options

1. **Compatible startup artifact reuse**: potential saving unknown. The measured 8.05 s JIT warmup is an upper reference for that subphase, not proof a cache removes it; the historical vLLM configuration reports compilation mode NONE and an empty cache directory, so a generic compile cache is not established as useful. Validate exact runtime, GPU, model/config keys, persisted-cache integrity, concurrent writes and cold-cache versus reuse time; compare drawing/story and safety outputs. Cache poisoning or stale artifacts can break correctness. Read-only model volume cannot hold a writable cache without a separate design. One trial load costs as below; an A/B needs at least another load.
2. **Supported memory snapshot**: potential saving unknown, theoretically part of initialization only if GPU state is restorable. Measure snapshot creation, restore readiness, memory, actual cold latency and drawing/story safety parity; stale state or unsupported GPU restore can fail. Snapshot lifecycle/storage cost is unknown. Do not assume support or that verification survives restore.
3. **Parallel or skip repeated work**: savings unknown; small metadata reads have not been separately timed. Measure overlaps and total critical path; verify exceptions, pins and checks on each request. No hash or pin check may be skipped. Concurrent volume access and initialization ordering can cause races. No candidate is proven safe and worthwhile offline.
4. **Engine settings**: savings unknown. Measured 102.33 s initialization bounds neither impact nor correctness. Profile first inference and throughput, memory, graph capture and drawing/story safety/quality for each change. Settings can transfer latency to inference or degrade quality. No settings changed.

Each live trial incurs a cold worker, so the same price basis applies; paired comparisons, quality tests and snapshot/storage costs are additional and not quantified.

## Changes and checks

`language_audio_app.py` adds numeric import and metadata durations to the existing engine-loaded event. `tests/test_qwen_cold_observability.py` executes the actual loader with mocked dependencies and asserts timings, result and unchanged engine arguments. Existing vLLM logs report internal spans; application logging cannot split provider startup, every volume read, all compilation and all checks. More instrumentation or provider metrics is needed for a complete per-phase table.

Full requested pytest suite: 2161 passed, 5 skipped, 3 failed in 36.10 s. The three known `test_flux_lesson_visual_steps.py` cases fail because `_load_flux3_panel_runtime` is absent; the new timing test passed. Ruff: PASS with `--no-cache` (initial cached attempt could not write `.ruff_cache`).

## Proposed one live measurement (not authorized or run)

After separate approval to deploy the reviewed instrumentation, ensure the deployed worker has no running container and no competing traffic; otherwise the result is warm or inconclusive. From repository root, one call:

```powershell
backend/.venv/Scripts/python.exe -c "import modal,time; f=modal.Function.from_name('sketch2life-srs23-language-audio-dev','qwen-worker'); t=time.perf_counter(); print(f.remote({'warmup': True})); print('elapsed_seconds', round(time.perf_counter()-t,3))"
```

This reads the deployed app, image and read-only model volume and triggers one remote load; it does not deploy local edits, read scratch inputs, validate a drawing or generate text. Capture the provider logs for that invocation, the numeric loader event and vLLM internal timings, and the local elapsed time. Compare against historical measurements only as an indicative baseline, not a controlled A/B; provider image startup and individual volume/hash timings remain unknown. Confirm the deployed revision and cold-container state first. At the historical $0.000542 per L40S second (`tmp/day44/burn3/LATENCY_PROPOSAL_DRAFT.md`), 185-210 s costs about $0.10-0.11 for GPU load alone. If the configured 600 s scale-down interval remains billed after return, 785-810 GPU seconds are about $0.43-0.44; CPU, RAM, storage, image build/deploy and any other charges are excluded. Actual billing and current price are unverified. No live run, deployment or spend is approved here.

## Coordinator check

Offline stage done by Codex `gpt-6.1-terra` medium. Outcome: no start-up saving can be claimed offline; only two timing fields and one test were added. The proposed live measurement needs a deployment and a separate approval. Not done: H2 (not needed on the second S6 run; the walker4 silence gate is checked offline only).
