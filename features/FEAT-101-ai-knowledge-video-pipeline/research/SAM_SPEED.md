# Where the time of the SAM 3 cut goes, and how to shorten it (2026-11-29)

Research. A and C were then built (`../plan/SAM_IN_PAINTER.md`) and measured
(`../evidence/sam_in_painter/RESULTS.md`). Sources: Modal worker logs of `sketch2life-srs23-part-segment-dev` for the last 72 hours,
the trial reports in `../evidence/`, the FEAT-099 part benchmark, and the pages linked at the end.

## Measured

Waiting for a GPU (from the request to the container's first event):

| Request | Wait for an L4 |
|---|---|
| Second video, first warm-up | about 22 s |
| P0a, cutting 8 props (201 s step, 22 s of it work) | about 3 minutes |
| Second video, second warm-up | about 8 minutes |
| Second video, cut of the table | about 20 minutes |
| First video, cut calls | about 30 minutes |

Work once a container exists:

| Step | Time |
|---|---|
| Container start to model load | 7 to 10 s |
| SAM 3 load | 2 to 6 s |
| One prop, first in a container | 1.7 to 2.2 s |
| One prop afterwards | about 0.9 s |
| 8 props in one call (P0a) | 8 s |

SAM 3 holds 3.13 GB and peaks at 3.95 GB on an L4 (FEAT-099, cut by name).

**The time is spent waiting for an L4.** A cold cut with an L4 at hand takes about 15 to 20 s.

A call that the video gave up on stays queued and runs when a GPU appears: the calls above ran 20 and 30 minutes after
their videos, and then kept the container for its idle time. The second sitting's spend rose from the reported
USD 0.81 to USD 0.93 this way.

## Options

| # | Change | Removes the wait? | Cost and risk |
|---|---|---|---|
| A | Cut each prop inside the painting worker (L40S), right after painting | the second GPU request disappears; the cut waits only when the painter does | about 1 s of L40S per prop (estimate, not measured on L40S) and one model load; the painter's peak memory is not measured; both images pin `transformers` 5.22.1 but torch differs (2.7.1 and 2.8.0) |
| B | Fallback list on the cut worker: `gpu=["L4", "T4", "A10"]` | widens the pool, no promise | one line; T4 USD 0.59/h, L4 0.80/h, A10 1.10/h; SAM 3 on T4 or A10 not tried |
| C | Wait a bounded time for the cut, then cut by the paper, and cancel the queued call | bounds it to the chosen seconds | the paper cut found 8 of 8 props in P0a but leaves white gaps inside a fence; whether `FunctionCall.cancel` stops a queued input is not stated by Modal and must be tried |
| D | Keep one L4 running (`min_containers=1`) | yes, while it runs | about USD 19 a day; for a demonstration only |

## Not worth doing now

- FP16, `torch.compile` or TensorRT: the cut itself is about 1 s a prop. The picture's features are already computed once
  per picture (`sam3_parts.Sam3Concepts`). Figures found for these methods are from third parties on other hardware.
- Memory snapshots: they shorten what happens after a container has a GPU (about 15 s here), not the wait for one; GPU
  snapshots are alpha, and Modal says they do not speed up loading weights from storage.
- Choosing a region: none is set now. A broad region costs 1.15 times and a narrow one 1.75 times, and narrows the pool.

## Proposed order

A and C. B is cheap and also helps the part cut of the moving subject, which would stay on its own worker.
A first needs one short measurement: painter and SAM 3 together in one L40S, peak memory and seconds per prop.

## Pages

- <https://modal.com/docs/examples/gpu_fallbacks> and <https://modal.com/docs/guide/gpu>: fallback lists are tried in order.
- <https://modal.com/pricing>: GPU prices per second.
- <https://modal.com/docs/guide/region-selection>: region price multipliers; broader regions widen the pool.
- <https://modal.com/docs/reference/modal.FunctionCall>: `cancel(terminate_containers=False)`.
- <https://modal.com/docs/guide/memory-snapshots>: limits of memory snapshots.
- <https://huggingface.co/docs/transformers/model_doc/sam3>: reusing image and text embeddings.
