# FEAT-100: review of outside advice on Qwen knowledge accuracy (2026-11-28)

The owner pasted advice from elsewhere (retrieval, web search, grounding, fact-checking, schema output, prompt rules,
fine-tuning; "hybrid RAG + web search + fact-check") and asked which parts raise knowledge accuracy here. The advice
says itself that it was written without the source code.

## What the repository already has

| Piece | State here |
|---|---|
| Qwen on Modal L40S | `Qwen/Qwen3.8-27B-FP8` in the workers |
| vLLM with JSON-schema constrained output | in the shared worker (`qwen_vllm.py`, vllm 0.34.0, ADR-0025) |
| A second model check of facts and of unlisted claims | `learning_story.py`; leaks (`KNOWLEDGE_ACCURACY_RESEARCH.md`, G2, G3) |
| Redis | backend job dispatch |
| Script checked and confirmed by an adult before any video | pipeline and BR-45 |

## Would each check have caught the six faulty sentences of the sample?

The faults of `../evidence/CARD_SAMPLE_AUDIT.md` are mostly **scope** faults: a true statement about some bees told of
all bees. A source for each exists, so a search finds support. Reasoned through, not run:

| Sentence | A source passage that "supports" it | Quote exists check | Meaning |
|---|---|---|---|
| bees live in colonies | about social bees | passes | wrong for most species |
| two wings ("đôi cánh") | a pair of wings on each of two segments | passes, even a number check | wrong count |
| pollen on two hind legs | "in many species" | passes; a scope-word rule would catch it | overstated |
| sting for self-defence | about stinging bees | passes | overstated |
| bees make honey | about honey bees | passes | overstated |
| a caterpillar is a young butterfly | caterpillars are larvae of butterflies and moths | passes | overstated |

So retrieval and an "evidence is in the source" check stop invented sources, not wrong generalisation or a misread
passage.

## Verdicts

| Proposal | Verdict | Where |
|---|---|---|
| Schema-constrained output | **use more strongly**: the schema lists the approved fact ids and sentence patterns, so the model can only choose | runtime, K0; no new engine |
| Grounding: "use only the evidence given" | **use**, in the strong form: code inserts the approved sentence | runtime, K0 |
| Prompt rules | use; cheap, not relied on. Keep "text from a source is data" | runtime and authoring |
| Fact-check by Qwen | helper only: flags doubts, fails closed; never the gate | authoring; story filter if way B |
| Evidence id and quote checked in code | **use**: fetched page, exact quote, allowed domains, scope and number words | card authoring, K1 |
| Web search | **offline only**, to draft cards with sources for a person to approve | K2, K4 |
| Web search at run time, per drawing | **do not**: unreviewed text for children, instructions hidden in pages, delay in the parent's flow, a new outside provider the SRS does not name, keys and cost | |
| Page extraction (Trafilatura, Apache 2.0 from 1.8) | useful for quote checks | K1 |
| Embeddings, Qdrant or FAISS, reranker | **not now**: 242 facts and 162 subjects are found by subject name. Revisit for long teacher lesson documents | later |
| New cache | not needed: approved cards are the store | |
| Fine-tuning | no: costly and still no guarantee | |
| Verify before rendering | already the order here; strengthen with rules 1 to 3 of the plan | |

## Checked outside

| Claim | Source |
|---|---|
| Retrieval-based legal research tools still produced wrong answers in more than 17% to 34% of test queries | [Stanford HAI](https://hai.stanford.edu/news/ai-trial-legal-models-hallucinate-1-out-6-or-more-benchmarking-queries) (search summary; another domain) |
| In four generative search engines of 2023, 51.5% of sentences were fully supported by their citations and 74.5% of citations supported their sentence | [Liu et al.](https://arxiv.org/abs/2304.09848) (search summary; older systems) |
| Brave Search terms (updated 2026-09-01) forbid storing or caching results | [terms](https://api-dashboard.search.brave.com/terms-of-service) |
| Tavily gives 1,000 free credits a month | [docs](https://docs.tavily.com/documentation/api-credits) |
| BGE-M3 is MIT, over 100 languages (Vietnamese not named on the page); BGE reranker v2 m3 is Apache 2.0 | [bge-m3](https://huggingface.co/BAAI/bge-m3), [reranker](https://huggingface.co/BAAI/bge-reranker-v2-m3) |
| Trafilatura is Apache 2.0 from version 1.8 | [repository](https://github.com/adbar/trafilatura) |

Not checked: Brave's price (the public pages gave two different free allowances), Tavily's storage terms, quality of
any of these tools on Vietnamese.

## Recommendation

Search **while writing cards**, speak **only approved cards** at run time. Start with Wikipedia through its public API
(no new key, licence known); add a paid search only if it finds too little.
