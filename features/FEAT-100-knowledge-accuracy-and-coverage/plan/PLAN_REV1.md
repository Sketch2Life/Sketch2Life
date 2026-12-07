# FEAT-100, plan Rev 1: only approved knowledge is spoken, and every drawing gets a video

- **Status:** `AWAITING_APPROVAL`. Nothing of the product is changed.
- **Basis:** `../research/KNOWLEDGE_ACCURACY_RESEARCH.md` (gaps G1 to G9).
- **Scope:** the knowledge in the Parent video, both video engines.

## 1. Three ways

| | A. Closed (recommended) | B. Closed facts, free story | C. Open with automatic checking |
|---|---|---|---|
| Fact sentences | approved text, word for word | the same | drafted by a model, checked by a model against pages |
| Story sentences | a reviewed set of sentence patterns; the model picks patterns and fills slots from closed lists | free model text, filtered, then checked by a second model | free |
| "No wrong fact" | holds as far as the reviewers are right | cannot be promised | cannot be promised |
| Story | plainer, repeats sooner | lively | lively |
| Review work | cards and patterns | cards | little |

A is the only one that meets the request as worded. B can be tried later, once its rate of unwanted claims is measured
against human review.

## 2. Where a video's knowledge comes from

| Level | Used when | Says |
|---|---|---|
| 1 Subject card | an approved card for the subject | its facts, by age |
| 2 Group card | no subject card; the subject belongs to an approved group (bird, insect, fish, road vehicle, fruit, tool ...) | facts true of **every** member, or worded "many ..." |
| 3 Observation | neither | the confirmed name, and what the adult confirms in the drawing: colours, parts, counts. Learning of counting, colour, shape, position |
| Story only | a made-up subject (dragon, unicorn) | it lives in stories, plus level 3 |

A model may draft a card for an uncovered subject. The draft is **never spoken**; it joins a review list, most asked
first. Counts from level 3 are spoken only after the adult confirms them, because the part reading can be wrong (G8).

This replaces the owner's earlier choice (FEAT-094 Q2, "AI adds knowledge where the store has none") and needs a yes.

## 3. Rules enforced by code

1. Every spoken sentence is an approved fact (id and card hash recorded) or a reviewed pattern filled from closed
   lists and confirmed data. Worker and backend both check it; anything else is refused.
2. No fallback past a failed check: the script is built from patterns, or the request fails.
3. Numbers about a subject come from a card's count field or a confirmed drawing count. When the two differ, one
   pattern says both: "Tranh của con vẽ hai cánh. Ong ngoài đời có bốn cánh." A drawing count is never told as a fact
   about the animal.
4. A fact has a scope: all, most or some. "Most" and "some" must carry their words ("nhiều loài", "có loài").
5. A fact cannot be approved without a quote from a source, its link, the date read, a scope and a reviewer.
6. A card version can be withdrawn; runs keep the hash, so videos that used it can be found.
7. Lesson notes: only sentences the teacher or reviewer approved are spoken, by the same rule.

## 4. Steps

| Step | Content | Needs |
|---|---|---|
| K0 | Close G2 to G5: verbatim facts, patterns, no unchecked last attempt, number rule, `AI_DRAFT` never spoken | code and tests; worker deploy later, asked first |
| K1 | Card version 2 (quote per fact, scope, counts) and a review page that shows quote beside sentence | code and tests |
| K2 | Read all 242 facts against sources, rewrite, then the reviewer approves | web reading; reviewer, about 8 hours (estimate, 2 minutes a fact) |
| K3 | Group cards (about 25) and observation patterns, so all 162 catalog subjects and unknown ones are served | writing; reviewer, about 4 hours (estimate) |
| K4 | Review list for missing cards, with the model's drafts and found sources | code |
| K5 | Read the official preschool and primary programme texts; map facts to aims by age; list what is missing | reading |

K0 comes first: until K2 gives approved cards, videos would speak level 3 only. That is less knowledge than today, and
none of it unchecked.

## 5. Acceptance

1. Over 500 scripts made with fake model answers that invent, deny and rephrase, no sentence outside the approved
   facts and patterns is accepted.
2. The case of `evidence/leaks.py` is refused.
3. No number about a subject is spoken from any other origin than rule 3; a differing pair uses the two-count pattern.
4. Approval without quote, link, date, scope or reviewer is refused.
5. All 162 catalog subjects and 30 invented labels give a script, each with its level recorded.
6. A person who did not write the cards reads 100 random scripts and finds no false statement. One found withdraws the
   card, and the sample is drawn again.
7. A report gives the share of videos at each level.

## 6. Open points for the owner

| # | Question | Proposal |
|---|---|---|
| 1 | Way A, B or C? | A |
| 2 | Drop unchecked AI facts from the voice (replaces FEAT-094 Q2)? | yes |
| 3 | Who approves facts? The SRS gives content review to a Platform Admin permission | the owner, or a teacher the owner names |
| 4 | Do sentence patterns filled by the model satisfy "structured LLM story" (BR-45)? | yes; record it in an ADR |
| 5 | Add a requirement on factual correctness and coverage to the SRS? | draft it with K0, unsigned |

## 6a. Added after the review of outside advice (`../research/RAG_OPTIONS_REVIEW.md`)

| Step | Addition |
|---|---|
| K0 | The vLLM JSON schema allows only approved fact ids and pattern ids, so the model chooses and cannot write a fact; code inserts the sentence. The backend check stays, since a schema alone is no proof |
| K1 | The review tool fetches each evidence page and refuses a quote that is not in it or a domain that is not allowed; it flags scope words and numbers that differ |
| K2, K4 | A drafting helper: search (Wikipedia's API first), extract the text, Qwen drafts with the quote, code checks, a person approves. Nothing it drafts is spoken before that |

Not taken: web search while a parent waits, a vector database and reranker (for now), fine-tuning.

## 6b. Topic and profile (`../evidence/PROFILE_AND_TOPIC.md`), proposed

| Rule | Step |
|---|---|
| The confirmed drawn subject decides the knowledge. The chosen topic is never given to fact writing | K0 |
| A drawing that does not fit the topic: warn once, offer to change topic or retake (FR-P-12), then follow the drawing and drop the topic from the story | K0 (backend and worker), app screen |
| A typed subject the catalog does not know goes on after the adult confirms it; typed accents are compared as typed | K0; the first half changes today's rule and needs a yes |
| Age picks facts and wording; interests only order approved facts and choose the setting, never change a fact | K1, K3 (interest tags on facts) |
| Topics the adult leaves out are never spoken or shown | FEAT-099 S9 |

## 7. Not covered

GPU runs, deploys, approving any card, signing the SRS, real child data, commits and pushes.
