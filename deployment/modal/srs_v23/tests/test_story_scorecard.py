"""Offline scorecard checks using invented stories only."""
import json
import sys
from pathlib import Path

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))

from story_writer.scorecard import score_story


def story(lines, props):
    return {"narrations": lines, "learning": {"scenes": [
        {"direction": {"props": [{"name_en": p} for p in row]}} for row in props
    ]}}


def test_synthetic_dog_defects():
    sample = story([
        'Na, chú chó, đi dạo. Na muốn tìm bông hoa. Na bước nhẹ.',
        'Na, chú chó, thấy vũng nước. Na có tai mềm. Na nhìn vũng nước.',
        'Na đi qua vũng nước. Na có mắt tròn. Na bước tiếp.',
        'Na thấy bông hoa đỏ. Na có đuôi cong. Na đứng yên.',
        'Na ngắm bông hoa. Na vui. Na về nhà.',
    ], [[], [], [], [], []])
    score = score_story(sample, name='Na', subject='chó')
    assert sum(x['object'] == 'puddle' for x in score['M1']['unlisted_mentions']) == 3
    assert len(score['M2']['color_mismatches']) == 1
    assert score['M5']['name_openings'] == 15
    assert score['M5']['longest_equal_opening_run'] == 15
    assert score['M5']['appositives'] == 2
    assert score['M5']['name_has_part'] == 3
    assert score['subject_word']['at_least_two']


def test_clean_story_has_no_detected_faults():
    sample = story([
        'Chú chó Na đi dạo. Buổi sáng thật đẹp.',
        'Chó nghỉ dưới nắng. Bầu trời yên ả.',
        'Một làn gió thổi. Na bước tiếp.',
        'Trời sáng dịu. Na dừng lại.',
        'Cuối ngày, Na trở về. Mọi thứ yên bình.',
    ], [[], [], [], [], []])
    score = score_story(sample, name='Na', subject='chó')
    assert not score['M1']['unlisted_mentions']
    assert not score['M2']['color_mismatches']
    assert score['M5']['appositives'] == score['M5']['name_has_part'] == 0
    assert score['subject_word']['at_least_two']
    assert score['M7']['status'] == 'NOT MEASURED'


def test_case_matrix():
    cases = json.loads((MODAL / 'tests/fixtures/script_eval/cases.json').read_text(encoding='utf-8'))
    assert len(cases) == 60
    assert len({c['subject'] for c in cases}) == 20
    assert all(sum(c['subject'] == label for c in cases) == 3 for label in {c['subject'] for c in cases})
    assert all(c['age_months'] == (48 if i % 2 == 0 else 66) for i, c in enumerate(cases))


def test_catalogue_and_engine_verb_parity():
    import ast

    from story_writer.kinds import ENGINE_TRAVEL_VERBS, IN_PLACE_VERBS, NOT_SHOWN
    from story_writer.scorecard import OBJECTS

    root = MODAL.parents[2]
    catalogue = ast.parse((root / 'backend/src/sketch2life/domain/story_video/approved_catalogue.py').read_text(encoding='utf-8'))
    verbs = ast.parse((root / 'backend/src/sketch2life/infrastructure/story_video/layers/scene/verbs.py').read_text(encoding='utf-8'))
    def literal(tree, name):
        return ast.literal_eval(next(n.value for n in tree.body if isinstance(n, ast.AnnAssign) and n.target.id == name))
    assert set(OBJECTS.values()) == set(literal(catalogue, 'PROPS'))
    assert ENGINE_TRAVEL_VERBS == literal(verbs, 'TRAVEL_VERBS')
    assert IN_PLACE_VERBS == literal(verbs, 'IN_PLACE_VERBS')
    assert NOT_SHOWN == literal(verbs, 'NOT_SHOWN')


def test_obstacle_metadata_and_inference():
    lines = ['Na đi dạo.', 'Na vướng vũng nước.', 'Na đi qua vũng nước.', 'Na vui.', 'Na về.']
    good = story(lines, [[], ['puddle'], ['puddle'], [], []])
    assert all(score_story(good)['M7'][key] for key in ('declared_through_resolution', 'resolving_sentence_names_prop', 'resolving_sentence_has_engine_verb'))
    bad = story(lines, [[], ['puddle'], [], [], []])
    bad['obstacle'] = {'prop': 'puddle', 'start_scene': 2, 'resolve_scene': 4}
    result = score_story(bad)['M7']
    assert not result['declared_through_resolution']
    assert not result['resolving_sentence_names_prop']
    assert not result['resolving_sentence_has_engine_verb']
    bad['obstacle']['resolve_scene'] = 3
    bad['narrations'][2] = 'Na nhảy qua vũng nước.'
    assert not score_story(bad)['M7']['resolving_sentence_has_engine_verb']


def test_all_catalogue_aliases_are_detected():
    from story_writer.scorecard import OBJECTS
    for word, code in OBJECTS.items():
        sample = story([f'Na thấy {word}.'] * 5, [[], [], [], [], []])
        assert any(item['object'] == code for item in score_story(sample)['M1']['unlisted_mentions'])
        sample = story([f'Na thấy {word}.'] * 5, [[code]] * 5)
        assert not score_story(sample)['M1']['unlisted_mentions']
    sample = story(['Na thấy bông hoa vàng.'] * 5, [['flower']] * 5)
    assert not score_story(sample)['M2']['color_mismatches']


def test_m12_pairwise_and_unknown():
    from story_writer.scorecard import compare_stories
    def entry(filename, idea, lines):
        return {'file': filename, 'subject': 'chó', 'idea': idea, 'story': story(lines, [[], [], [], [], []])}
    first = entry('a', 'one', ['Một.', 'Hai.', 'Ba.', 'Bốn.', 'Năm.'])
    duplicate = entry('b', 'two', ['Một.', 'Hai.', 'Ba.', 'Khác.', 'Khác nữa.'])
    distinct = entry('c', 'three', ['Sáu.', 'Bảy.', 'Tám.', 'Chín.', 'Mười.'])
    result = compare_stories([first, duplicate, distinct])
    assert result['flagged_pairs'] == 1
    assert result['pairs'][0]['over_half']
    assert not result['pairs'][1]['over_half']
    duplicate['idea'] = ''
    assert compare_stories([first, duplicate])['status'] == 'NOT MEASURED'


def test_replay_resolves_case_metadata(tmp_path):
    from story_writer.scorecard import replay

    sample = story(['Một.', 'Hai.', 'Ba.', 'Bốn.', 'Năm.'], [[], [], [], [], []])
    sample.update({'opening': '', 'middle': '', 'ending': '', 'case_id': 'SCRIPT-EVAL-01'})
    (tmp_path / 'a.json').write_text(json.dumps(sample, ensure_ascii=False), encoding='utf-8')
    sample['case_id'] = 'SCRIPT-EVAL-02'
    (tmp_path / 'b.json').write_text(json.dumps(sample, ensure_ascii=False), encoding='utf-8')
    assert replay(tmp_path)['M12']['flagged_pairs'] == 1
