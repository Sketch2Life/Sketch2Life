# Drawn part words: proposal and bounded enumeration

Status: **DRAFT, awaiting owner approval.** This is a proposal, not an approved list and not permission to use it. The owner approved S1 and S2 subject to review of the list. No product code is changed here.

## Proposed closed list

Exact strings; no prefix matching, case folding, or whitespace normalization is implied at the check. These are candidates taken from the writer's part-name vocabulary, the rig's concept names and its body-name set. A source names a string as a part or body name, not necessarily as an approved educational label. In particular the owner should review plant terms, `váy`, and anatomical variants.

| String | Source, line |
|---|---|
| `bánh xe` | `deployment/modal/srs_v23/story_writer/checks.py:81` |
| `bụng` | `backend/src/sketch2life/domain/layer_rig.py:27` |
| `chân` | `deployment/modal/srs_v23/story_writer/checks.py:82` |
| `cành` | `deployment/modal/srs_v23/story_writer/checks.py:83` |
| `cánh` | `deployment/modal/srs_v23/story_writer/checks.py:82` |
| `cổ` | `deployment/modal/srs_v23/story_writer/checks.py:83` |
| `hoa` | `deployment/modal/srs_v23/story_writer/checks.py:83` |
| `lá` | `deployment/modal/srs_v23/story_writer/checks.py:83` |
| `lông` | `deployment/modal/srs_v23/story_writer/checks.py:83` |
| `lưng` | `backend/src/sketch2life/domain/layer_rig.py:27` |
| `mai` | `deployment/modal/srs_v23/story_writer/checks.py:83` |
| `mang` | `deployment/modal/srs_v23/story_writer/checks.py:83` |
| `miệng` | `deployment/modal/srs_v23/story_writer/checks.py:82` |
| `mũi` | `deployment/modal/srs_v23/story_writer/checks.py:82` |
| `mắt` | `deployment/modal/srs_v23/story_writer/checks.py:82` |
| `mỏ` | `deployment/modal/srs_v23/story_writer/checks.py:82` |
| `ngực` | `backend/src/sketch2life/domain/layer_rig.py:27` |
| `râu` | `deployment/modal/srs_v23/story_writer/checks.py:82` |
| `rễ` | `deployment/modal/srs_v23/story_writer/checks.py:83` |
| `tai` | `deployment/modal/srs_v23/story_writer/checks.py:82` |
| `tay` | `backend/src/sketch2life/domain/layer_rig.py:57` |
| `thân` | `deployment/modal/srs_v23/story_writer/checks.py:82` |
| `thân hình` | `deployment/modal/srs_v23/story_writer/checks.py:81` |
| `thân xe` | `backend/src/sketch2life/domain/layer_rig.py:27` |
| `váy` | `backend/src/sketch2life/domain/layer_rig.py:27` |
| `vây` | `deployment/modal/srs_v23/story_writer/checks.py:82` |
| `vây bụng` | `deployment/modal/srs_v23/story_writer/checks.py:81` |
| `vây lưng` | `deployment/modal/srs_v23/story_writer/checks.py:81` |
| `vây ngực` | `deployment/modal/srs_v23/story_writer/checks.py:81` |
| `vây đuôi` | `deployment/modal/srs_v23/story_writer/checks.py:81` |
| `vảy` | `deployment/modal/srs_v23/story_writer/checks.py:83` |
| `đuôi` | `deployment/modal/srs_v23/story_writer/checks.py:82` |
| `đầu` | `deployment/modal/srs_v23/story_writer/checks.py:82` |

## Source path

The eleven template sections are in `deployment/modal/srs_v23/story_writer/fallback_templates.md:7`, `:18`, `:29`, `:40`, `:51`, `:62`, `:74`, `:86`, `:98`, `:110`, and `:122`. Their part cells and marked sentences can be removed when not visible or to fit a scene (`fallback.py:400`, `:410`, `:455`); fact wording comes from `_approved_fact_line` (`fallback.py:141`). `lexicon.py` supplies scene and place wording, not a closed fact-label vocabulary. `part_request.py:19` and `:39` restrict vision concepts in English; `layer_rig.py:47` maps them to Vietnamese. `concept_of_part` accepts prefixes (`layer_rig.py:67`), so it cannot implement this equality check.

`learning_story.py:831` assembles the facts and scene references; the backend `layer_beats.py:20` and `:30` attach each fact's `part` to a matching spoken clause. `learning_script.py:264` and `:393` accept bounded free text rather than a closed vocabulary. `layer_scene.py:154` may take a supplied fact part or find one in `subject.parts`, then creates part/count events; `:270` also requires the event label to be spoken. The renderer's count label returns the event part unchanged (`renderer.py:120`), while `_draw_pill` is also called for leg count labels (`:1449`), landmark labels (`:2255`), part pills (`:2306`), and generic pills (`:2469`). Generic pills include name/move and other event text; they cannot all be treated as part words. Renderer placement and visibility can prevent a candidate from appearing.

## Bounded run, not complete coverage

Script: `tmp/day44/o3/enumerate.py`, SHA-256 `280D931F7419472F28E91A2BDD0ADC65097EE25ACBC6C9EE96C3674EDE33B824`. Output: `tmp/day44/o3/results.json`. Run from repository root with `PYTHONDONTWRITEBYTECODE=1`. **210 combinations attempted and completed; 205 candidate part/count event labels checked; 150 candidate labels fail exact membership.** A count is one candidate event per combination, not a rendered frame or production frequency.

The matrix reproduces the 18 observation wrappers and six plain-fact examples in `tests/test_story_pacing.py:35–45`, five assigned scene positions, and, for observations, both that fixture's first-token `part` and the whole feature as `part`. It uses actual `approved_rows`, `learning_story.assemble`, `scene_facts`, `scene_beats`, `plan_scene`, and the renderer's `_count_label`. It synthesizes sentence timing, `visible_parts=True`, and two boxes under the input part; it does **not** run the renderer or verify a pill was drawn. It does not cover all eleven template sections, all approved subject values, combinations of multiple facts, all alternate and no-part template branches, or count-label paths. The fixtures are examples of wrapper forms, not a closed enumeration of approved facts: facts and their part fields are free text. The simulated `đáng yêu` PART is deliberately the existing test fixture's construction, not evidence that it is an approved anatomical part. Thus the requested exhaustive real-drawing count is **not established**.

| Dropped exact candidate | Template / subject | Count | Proposal for owner |
|---|---|---:|---|
| `bánh` | vehicle / `ô tô` | 5 | Draw `bánh xe` only when that full word is spoken; otherwise drop. |
| `bánh xe tròn` | vehicle / `ô tô` | 4 | Draw `bánh xe` only. |
| `bụng tròn` | walker4 / `chó` | 5 | Draw `bụng` only. |
| `chân ngắn` | walker4 / `chó` | 4 | Draw `chân` only. |
| `cánh rộng` | flyer / `chim` | 4 | Draw `cánh` only. |
| `lá xanh` | static / `cây` | 5 | Draw `lá` only. |
| `mũi đen` | walker4 / `chó` | 5 | Draw `mũi` only. |
| `mỏ vàng` | flyer / `chim` | 5 | Draw `mỏ` only. |
| `tai cụp` | walker4 / `chó` | 5 | Draw `tai` only. |
| `tay nhỏ` | walker2 / `bé gái` | 4 | Draw `tay` only. |
| `vây dài` | swimmer / `cá` | 5 | Draw `vây` only. |
| `đuôi cong` | swimmer / `cá` | 5 | Draw `đuôi` only. |
| `đuôi cong` | walker4 / `chó` | 4 | Draw `đuôi` only. |
| `màu` | walker4 / `chó`; walker2 / `bé gái`; flyer / `chim`; swimmer / `cá`; vehicle / `ô tô`; static / `cây` | 5 each | No part word is established; add the phrase only if the owner decides color labels belong in scope. Otherwise drop. |
| `màu nâu` | walker4 / `chó` | 5 | Add the phrase only if the owner approves color labels; otherwise drop. |
| `màu hồng` | walker2 / `bé gái` | 5 | Add the phrase only if the owner approves color labels; otherwise drop. |
| `màu xanh` | flyer / `chim`; static / `cây` | 5 each | Add the phrase only if the owner approves color labels; otherwise drop. |
| `màu cam` | swimmer / `cá` | 5 | Add the phrase only if the owner approves color labels; otherwise drop. |
| `màu đỏ` | vehicle / `ô tô` | 5 | Add the phrase only if the owner approves color labels; otherwise drop. |
| `đáng yêu` | walker4 / `chó`; walker2 / `bé gái`; flyer / `chim`; swimmer / `cá`; vehicle / `ô tô`; static / `cây` | 5 each | No part word is established. Adding this phrase is a possible choice, but is not recommended for a part list; drop pending owner decision. |

Shortening a phrase is only a proposal: a future implementation must independently establish the exact part word is spoken by that scene and may not derive it via unchecked prefix matching. `đôi tai` and other arbitrary fact phrases, model-written labels, subject-part names from actual drawing analysis, actual timing, and pixels remain unenumerated. In particular, a finite exhaustive list of free-form facts cannot be inferred from the test fixture. No changes to the proposed 33 entries or any replacement behavior are approved by this document.

## DAY44-PARTWORDS2: all-template source audit

**Result: the owner's full enabling condition is not yet established.** The finite template cells have been checked for all eleven sections; the finite probes below are not an exhaustive enumeration of all fact values or actual emitted labels. This remains DRAFT and does not authorize enabling.

### Template cells and expanded fixture probes

Reproduce from the repository root with `PYTHONDONTWRITEBYTECODE=1 python tmp/day44/o3/all_templates_audit.py`; results are `tmp/day44/o3/all_templates_results.json`. The script reads the 33 strings above and uses Python string equality for membership. Each template combination is one approved subject/call pair and one of five beats; it is not a full story, rendered label, or production frequency. All 53 pairs and 265 beat combinations are represented, including both documented walker4 calls and the three compatible static subject/call pairs. The runtime currently defaults the animal call to `chú`; the crawler section specifies only `chú`. The water subject `tàu` is routed using the drawn label `tàu thủy`; the same bare `tàu` routes to rail. Names, intros and drawing evidence are not finite. The template cells are counted with their marked sentence present; the no-part replacements and pacing removal create no corresponding cell label. Alternative sentences and optional sentence removal do not add a part cell. A cell label is a potential label, not proof that a renderer draws it.

The second probe crosses each pair and beat with each of the 33 candidate strings as an observation feature and part. It calls `_approved_fact_line` and checks whether the part occurs in its output, then tests exact list membership: 8,745 probes, 8,745 spoken labels and zero exact-membership drops. This is a synthetic coverage check, including biologically implausible combinations, not evidence that all these are approved facts or can render. The spoken check uses the existing `_says` behavior; it is distinct from exact equality for the label list. None of these probes calls `approved_rows` or the renderer, so it does not test the sentence-removal and gating paths.

The final two columns cross the same pairs and beats with the 16 distinct nonempty feature phrases from the earlier fixture output, testing both the first-token and full-phrase part fields. These 8,480 synthetic label checks yield 5,830 exact drops. They deliberately cross even mismatched subjects, and are neither approved fact counts nor actual event counts. Let **N** be the beat-combination count in that row. In every row each of the following exact labels drops **N** times: `bánh`, `bánh xe tròn`, `bụng tròn`, `chân ngắn`, `cánh rộng`, `lá xanh`, `màu cam`, `màu hồng`, `màu nâu`, `màu xanh`, `màu đỏ`, `mũi đen`, `mỏ vàng`, `tai cụp`, `tay nhỏ`, `vây dài`, `đuôi cong`; `màu` drops **5N** times. Thus the drop total is **22N**. The full per-section counters and input pairs are in the JSON; the existing 210-combination end-to-end fixture run above is a separate measurement and must not be added to these counts.

| Section | Subject/call pairs | Beat combinations N | Present part cells (potential labels) | Cell drops | Candidate probes / drops | Fixture checks / drops |
|---|---:|---:|---|---:|---:|---:|
| walker4 | 32 | 160 | `chân` 32 | 0 | 5,280 / 0 | 5,120 / 3,520 |
| walker2 | 1 | 5 | `chân` 1, `tay` 1 | 0 | 165 / 0 | 160 / 110 |
| flyer | 4 | 20 | `cánh` 4 | 0 | 660 / 0 | 640 / 440 |
| swimmer | 3 | 15 | none | 0 | 495 / 0 | 480 / 330 |
| vehicle | 1 | 5 | `bánh xe` 1 | 0 | 165 / 0 | 160 / 110 |
| static | 3 | 15 | none | 0 | 495 / 0 | 480 / 330 |
| air | 1 | 5 | `cánh` 1 | 0 | 165 / 0 | 160 / 110 |
| rail | 1 | 5 | `bánh xe` 1 | 0 | 165 / 0 | 160 / 110 |
| water | 2 | 10 | none | 0 | 330 / 0 | 320 / 220 |
| insect | 3 | 15 | `cánh` 3 | 0 | 495 / 0 | 480 / 330 |
| crawler | 2 | 10 | `chân` 2 | 0 | 330 / 0 | 320 / 220 |
| **Total** | **53** | **265** | **46** | **0** | **8,745 / 0** | **8,480 / 5,830** |

For each phrase with a part and modifier, propose drawing the exact part word only if that exact word is spoken in the same scene: `bánh xe`, `bụng`, `chân`, `cánh`, `lá`, `mũi`, `mỏ`, `tai`, `tay`, `vây`, or `đuôi`, as appropriate. In particular `bánh` alone does not establish that `bánh xe` was spoken. Otherwise omit the label; adding an entire modifier phrase should require an explicit owner choice. Color and `đáng yêu` are not part labels; omit them unless the owner explicitly expands the purpose of the list. These are proposals, not replacements performed by this audit.

### Fact forms and remaining coverage

`fallback.py:141–181` has these branches: original fact unchanged when it lacks ` có ` or is a non-observation without a recognized part start; walker4 ear, nose, tail and leg wrappers; swimmer fin wrapper; moving vehicle wheel wrapper; color wrapper; five position-specific light wrappers; and return of the original fact if the generated sentence is too long. Long observations may substitute a visible feature satisfying the key terms. Each wrapper accepts a feature value, and the original-fact branch accepts an unconstrained fact; these are forms, not a finite approved phrase inventory. The 33-candidate probe covers the finite candidate values, not all free-text inputs, the color or length fallback branches, or all combinations of facts. The earlier fixture run covers examples of color and unchanged facts, but not their entire domains. `_lesson_statements` in `story_writer/plan.py:246–287` also derives facts and parts from lesson notes. `learning_script.py` permits bounded free text; an upper length bound does not supply a verified list of approved phrases.

Source search included repository seed code, story fixtures, lesson parsing and `backend/src/sketch2life/resources/knowledge_cards/`. The 40 bundled knowledge cards contain 162 non-null part facts, but all 40 have `status: DRAFT` and null approval hashes. `domain/knowledge_card.py:186` requires APPROVED status and a matching content hash. They are not counted as approved facts; a draft catalog entry or a test fixture is not owner approval. Live lesson versions, dynamically generated or adult-confirmed facts, observation features, names and actual drawing part names are not available as a closed repository list. No database or network was consulted. The audit therefore cannot claim every approved fact wording has been located or counted; the owner must supply a frozen approved corpus and its exact subject/part associations, or accept a separately specified symbolic rule, before this condition can be signed off. Actual renderer events also depend on visibility, timing, speech alignment, masks and count paths and remain unenumerated.

### Candidate-list recommendation

Recommend removing `váy`: it is clothing, rather than a body or object component in this educational part list. `thân hình` denotes overall body shape rather than a distinct component; recommend removing it or replacing it with `thân` only when that exact word is spoken. Keep plant parts `cành`, `lá`, `rễ` and `hoa` if plant anatomy is in scope; `hoa` can also name the whole subject, so it needs subject/part context. Keep `lông`, `mai`, `mang`, `râu`, `vảy` and the fin variants as legitimate anatomy when applicable, subject to age and drawing evidence. Keep `bánh xe` and `thân xe` as object parts. These are owner-review recommendations; no candidate is removed by this draft.
