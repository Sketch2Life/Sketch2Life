# FEAT-100 research: knowledge that is not wrong, for any drawing (2026-11-28)

## 1. The question

The owner: research the knowledge base; make sure a generated video meets the knowledge requirement, states no wrong
fact, and is enough for every topic.

## 2. What can and cannot be promised

| Wish | What holds |
|---|---|
| No wrong fact | A model writing free text cannot promise it, and neither can a model checking it. It can be promised by construction that **only sentences a named person approved are spoken**. A reviewer can still err, so a sentence must be easy to withdraw |
| Every topic | A child can draw anything, so subject facts cannot all be approved in advance. Every drawing can still get a video that says only approved things: facts about its group, and what is seen in the drawing |
| Both at once | Possible only if an uncovered subject gets **less** knowledge, never unchecked knowledge |

## 3. The product today (measured)

`evidence/coverage.py` (`coverage.json`):

| Measure | Value |
|---|---|
| Knowledge cards, facts in them | 40, 242 |
| Cards approved, so used by the product | **0** |
| Catalog subjects (18 topics) with a card | 44 of 162 |
| Topics with no card at all | 10: space, fairy tale, home, food, kitchen, neighbourhood, clothing, toys, weather, music |

So every learning video made now takes its facts from the lesson notes or from the model (`AI_DRAFT`).

`evidence/leaks.py` (`leaks.json`), the product's writer and backend rules with a fake model: the approved fact is
"Bạn ong có hai cánh"; the answer denies it ("không hề có hai cánh"), denies a second fact and adds "ten legs and
talks like a person". The model check reported unlisted claims both times it ran. **The third answer was returned by
the worker and accepted by the backend.**

| # | Gap | Where |
|---|---|---|
| G1 | No card is approved | `resources/knowledge_cards/` |
| G2 | Facts for an uncovered subject are drafted and then judged by the same model, with no source | `learning_story.py`, `_draft_facts` |
| G3 | The check for claims outside the facts is skipped on the last attempt | `learning_story.py`, `generate_learning_story` |
| G4 | A fact counts as told when its key words appear; "not", or a changed sentence around them, passes. Worker and backend use the same test | `check_script`, `check_learning_script` |
| G5 | The story sentences are free model text and may carry knowledge | `_script_prompt` |
| G6 | A count seen in the drawing and a count true of the animal are not told apart | videos of FEAT-099 (legs, wings) |
| G7 | A card needs a source link to be approved, not a quote per sentence, and has no field for "some kinds only" | `knowledge_card.py` |
| G8 | Part counts read by a model can be wrong (antennae counted as legs, FEAT-099 Rev 10) | part reading and cutting |
| G9 | The adult sees "not verified" points and confirms them; a parent is not an expert on each subject | `learning_view` |

`evidence/CARD_SAMPLE_AUDIT.md`: of 11 sentences picked as risky, 5 of the bee card need a change (one count wrong,
four true of only some bees) and 3 others need rewording or a judgement.

**SRS.** FEAT-063 v2.7-draft asks for adult confirmation of the script (BR-45) and blocks unsafe, private and medical
claims (BR-36, AC-21). No requirement found on factual correctness or knowledge coverage of the Parent video: an open
point for the owner.

## 4. Outside evidence

| Finding | Bearing |
|---|---|
| FActScore splits text into small claims and checks each against a source; in its biography test the best model scored 66.7% ([as summarised](https://arxiv.org/pdf/2406.19276.pdf); older models) | free generation states unsupported things |
| SAFE, a model checker with web search, agreed with crowd annotators on 72% of about 16,000 facts ([paper](https://arxiv.org/pdf/2403.18802)) | an automatic checker is a helper, not a gate |
| Best result on a Vietnamese fact-checking benchmark of news claims: macro F1 89.9% ([ViFactCheck](https://arxiv.org/html/2412.15308v1)) | about one judgement in ten wrong even with the evidence given; a different domain |
| Models struggle to correct their own reasoning without outside feedback ([Huang et al.](https://arxiv.org/abs/2310.01798); studied on reasoning, not facts) | no support for a model reviewing itself (G2) |
| Wikidata's structured data is CC0 ([licensing](https://www.wikidata.org/wiki/Wikidata:Licensing)); Wikipedia text is CC BY-SA 4.0 ([note](https://creativecommons.org/2023/06/29/wikipedia-moves-to-cc-4-0-licenses/)) | write sentences in our own words, keep the quote and link as the record |
| The 2018 primary subject "Nature and Society" (grades 1 to 3) has six themes: family, school, local community, plants and animals, people and health, Earth and sky ([secondary summary](https://hoatieu.vn/tai-lieu/10-cau-hoi-dap-mon-tnxh-theo-chuong-trinh-giao-duc-pho-thong-2018-202839)) | a frame for "enough knowledge" by age |

The figures come from search summaries of the sources, not from reading the papers. The official preschool and primary
programme texts were **not read**; mapping facts to them is work still to do.

## 5. Conclusions

1. Remove every path by which an unapproved sentence reaches the voice (G2 to G5). This is code, with no GPU.
2. Check knowledge once, offline, by a person with the quote in front of them, and reuse it. Models may find sources
   and flag doubts.
3. Make "no card" a normal case with its own true content, not a case for invention.
4. State scope ("many kinds") and keep the drawing's counts apart from the world's.
