"""Fixed five-scene scripts of the preschool lessons (RV3).

The adult chooses who writes (``learning["script"]``):
"READY" tells the fixed script below, with no model writing;
otherwise the model words the script's scenes anew (places, moves, props and the four lesson
sentences stay), and the fixed script is told when that fails. The writer's own template ladder
stays the last resort.

A scene is (narration, move, place, prop or None). Scene 1 tells sentence 1 of the lesson, scene 2
sentence 2, scene 4 sentence 3 and scene 5 sentence 4; scene 3 is what the character does.
"""

from __future__ import annotations

import copy
import json
import logging
import re
from collections import Counter
from collections.abc import Callable, Mapping
from typing import Any

import learning_story as ls

from story_writer.kinds import (
    APPROVED_PROPS,
    PLACE_DESCRIPTIONS,
    _subject_kind,
    job_title,
    motion_family,
)
from story_writer.lexicon import PLACE_WORDS, named_props
from story_writer.plan import STORY_KEYS, _make_plot_plan

_LOG = logging.getLogger("video_director")

Story = tuple[dict[str, Any], dict[str, Any]]

# The scene that tells each of the four lesson sentences, and the kind of the last three.
_FACT_SCENES = (0, 1, 3, 4)
_VAGUE = ("điều vui", "điều thú vị", "điều hay", "một điều gì")
_ASKED_MOVES_AT = (2, 3)  # the try and the success must show the character going somewhere

# subject, character name, the lesson notes (equal to the lesson pack), part named by sentence 2,
# the words of each sentence that its scene must say, and the five scenes.
# A scene's thing is one approved code, or (code, side, size) for each of several.
_COOP = (("chicken_coop", "left", "large"),)
_COOP_AND_RICE = (*_COOP, ("rice_pile", "right", "small"))
# The one a helper goes to: shown by its library picture, as tall as a child beside a grown-up.
_LOST_CHILD = (("lost_child", "right", "large"),)

SCRIPTS: tuple[dict[str, Any], ...] = (
    {
        "subject": "con mèo", "name": "Mướp", "title": "Mướp tìm quả bóng đỏ",
        "notes": "Đây là con mèo. Mèo có tai nhọn nghe rõ, râu dài dò đường. "
                 "Mèo kêu meo meo để gọi người. Mèo sống trong nhà để được chăm sóc.",
        "part": "tai", "terms": (("con mèo",), ("tai nhọn", "râu dài"), ("meo meo", "gọi người"), ("trong nhà", "chăm sóc")),
        "scenes": (
            ("Đây là con mèo tên Mướp. Mướp đi tìm quả bóng đỏ.", "enter", "yard", None),
            ("Lá rụng che mất bóng. Mèo có tai nhọn nghe rõ, râu dài dò đường.", "stay", "yard", "fallen_leaves"),
            ("Mướp nghe tiếng sột soạt. Mướp đi thật khẽ tới đống lá.", "go_to", "garden", "fallen_leaves"),
            ("Bóng đỏ đây rồi! Mèo kêu meo meo để gọi người. Mình cùng nghe Mướp kêu meo meo nào: meo meo!", "go_to", "garden", "ball"),
            ("Mèo sống trong nhà để được chăm sóc. Mướp đưa bóng về nhà.", "cross", "yard", "ball"),
        ),
    },
    {
        "subject": "con chó", "name": "Vàng", "title": "Vàng tìm quả bóng",
        "notes": "Đây là con chó. Chó có mũi thính để đánh hơi giỏi. "
                 "Có người đến, chó sủa gâu gâu để báo. Chó sống ở nhà cùng mọi người, giúp trông nhà.",
        "part": "mũi", "terms": (("con chó",), ("mũi thính", "đánh hơi"), ("gâu gâu",), ("ở nhà", "trông nhà")),
        "scenes": (
            ("Đây là con chó tên Vàng. Vàng có cái đuôi cong. Vàng chạy ra sân tìm bóng.", "enter", "yard", None),
            ("Bóng lăn đâu mất rồi. Chó có mũi thính để đánh hơi giỏi. Vàng nhìn quanh bụi hoa.", "stay", "garden", "flower_bush"),
            ("Vàng dí mũi xuống đất. Mũi Vàng hít hít. Vàng lần theo mùi đi quanh bụi hoa.", "go_to", "garden", "flower_bush"),
            ("Thấy bóng rồi! Vàng vẫy đuôi. Có tiếng động ngoài cổng. Chó sủa gâu gâu để báo có người đến nhà.", "go_to", "garden", "ball"),
            ("Chó sống ở nhà cùng mọi người, giúp trông nhà. Mình cùng nghe Vàng kêu gâu gâu nào: gâu gâu!", "cross", "yard", "ball"),
        ),
    },
    {
        "subject": "con cá", "name": "Bơ", "title": "Bơ tìm bạn đá trắng",
        "notes": "Đây là con cá. Cá có vây giữ thăng bằng và có đuôi. "
                 "Cá quẫy đuôi đẩy nước để bơi tới. Cá sống dưới nước vì cần nước để thở.",
        "part": "đuôi", "terms": (("con cá",), ("vây", "đuôi"), ("quẫy đuôi", "bơi tới"), ("dưới nước", "thở")),
        "scenes": (
            ("Đây là con cá tên Bơ. Bơ muốn tìm hòn đá trắng.", "enter", "lake_bottom", None),
            ("Rong xanh mọc phía trước. Cá có vây giữ thăng bằng và có đuôi.", "stay", "lake_bottom", "seaweed"),
            ("Bơ quẫy đuôi nhẹ nhàng. Bơ bơi tới đám rong xanh.", "go_to", "lake_bottom", "seaweed"),
            ("Hòn đá trắng kia rồi! Cá quẫy đuôi đẩy nước để bơi tới. Mình cùng xem Bơ quẫy đuôi nào!", "go_to", "lake_bottom", "white_pebble"),
            ("Cá sống dưới nước vì cần nước để thở. Bơ bơi tới bên hòn đá.", "cross", "lake_bottom", "white_pebble"),
        ),
    },
    {
        "subject": "con gà", "name": "Cồ", "title": "Cồ gọi ngày mới",
        "notes": "Đây là con gà. Gà có mỏ nhọn để mổ thóc. "
                 "Gà trống gáy ò ó o lúc trời sắp sáng. Gà ngủ trong chuồng để tránh mưa gió.",
        "part": "mỏ", "terms": (("con gà",), ("mỏ nhọn", "mổ thóc"), ("ò ó o",), ("chuồng", "mưa gió")),
        "scenes": (
            ("Đây là con gà tên Cồ. Cồ bước ra vườn. Cồ có cái mào đỏ.", "enter", "yard", _COOP_AND_RICE),
            ("Gà có mỏ nhọn để mổ thóc. Cồ cúi đầu xuống đất. Cồ mổ, mổ, mổ.", "stay", "yard", _COOP_AND_RICE),
            ("Cồ đi ra giữa vườn. Cồ vỗ cánh phành phạch. Cồ ngẩng đầu nhìn trời.", "go_to", "yard", _COOP),
            ("Gà trống gáy ò ó o lúc trời sắp sáng. Mình cùng nghe Cồ gáy ò ó o nào: ò ó o!", "stay", "yard", _COOP),
            ("Chuồng giúp gà tránh mưa gió. Cồ mổ thêm cái nữa. Rồi Cồ bước đi về chuồng.", "cross", "yard", _COOP_AND_RICE),
        ),
    },
    {
        "subject": "con voi", "name": "Bông", "title": "Bông đi tìm nước mát",
        "notes": "Đây là con voi. Voi có tai to phe phẩy cho mát. "
                 "Voi hút nước bằng vòi rồi đưa vào miệng. Voi sống trong rừng có nhiều lá, cỏ.",
        "part": "tai", "terms": (("con voi",), ("tai to", "mát"), ("hút nước", "vào miệng"), ("trong rừng",)),
        "scenes": (
            ("Đây là con voi tên Bông, có cái vòi thật dài. Bông bước từng bước vào bãi cỏ xanh.", "enter", "meadow", None),
            ("Trời nóng quá, Bông lững thững đi đến bên hồ nước. Voi có tai to phe phẩy cho mát.", "go_to", "meadow", None),
            ("Đàn vịt nhỏ đi ngang lối đi trong vườn. Bông dừng lại thật ngoan để chờ đàn vịt qua.", "stay", "garden_path", None),
            ("Bông đứng bên bờ ao. Voi hút nước bằng vòi rồi đưa vào miệng. Mình cùng xem Bông phun nước nào!", "go_to", "meadow", None),
            ("Voi sống trong rừng có nhiều lá, cỏ. Chiều xuống, Bông vẫy tai chào tạm biệt các bạn nhỏ.", "stay", "meadow", None),
        ),
    },
    {
        "subject": "máy bay", "name": "", "title": "Máy bay bay đi xa",
        "notes": "Đây là chiếc máy bay. Máy bay có hai cánh lớn để bay lên. "
                 "Máy bay chở người đi xa thật nhanh. Máy bay cần sân bay rộng để lấy đà.",
        "part": "cánh", "terms": (("máy bay",), ("cánh lớn",), ("đi xa",), ("sân bay", "lấy đà")),
        "scenes": (
            ("Đây là chiếc máy bay. Máy bay muốn bay đi thật xa.", "enter", "sky_clouds", None),
            ("Đám mây to chắn lối. Máy bay có hai cánh lớn để bay lên.", "stay", "sky_clouds", "cloud"),
            ("Máy bay bay tới sát đám mây trắng. Ù ù, bay tiếp thôi.", "go_to", "sky_clouds", "cloud"),
            ("Trời quang rồi! Máy bay chở người đi xa thật nhanh. Mình cùng dang tay làm cánh nhé.", "cross", "sky_clouds", "rainbow"),
            ("Sân bay rộng ở phía dưới kìa. Máy bay cần sân bay rộng để lấy đà.", "go_to", "airport", None),
        ),
    },
    {
        "subject": "xe đạp", "name": "", "title": "Xe đạp dạo quanh sân",
        "notes": "Đây là chiếc xe đạp. Xe đạp có hai bánh tròn để lăn đi. "
                 "Mình đạp bàn đạp thì bánh sau quay. Xe đạp cất ở nhà xe để khỏi gỉ.",
        "part": "bánh", "terms": (("xe đạp",), ("hai bánh", "lăn"), ("bàn đạp", "quay"), ("nhà xe", "gỉ")),
        "scenes": (
            ("Đây là chiếc xe đạp. Xe đạp muốn dạo quanh sân ngắm hoa.", "enter", "yard", None),
            ("Vũng nước nằm giữa sân. Xe đạp có hai bánh tròn để lăn đi.", "stay", "yard", "puddle"),
            ("Bánh xe quay chầm chậm. Xe lăn bánh tới bên vũng nước.", "go_to", "yard", "puddle"),
            ("Hoa kia rồi! Mình đạp bàn đạp thì bánh sau quay. Mình cùng đạp chân thử nhé.", "go_to", "yard", "flower"),
            ("Xe đạp cất ở nhà xe để khỏi gỉ. Kính coong, xe đi về.", "cross", "yard", None),
        ),
    },
    {
        "subject": "con thuyền", "name": "", "title": "Thuyền đi qua sông",
        "notes": "Đây là con thuyền. Thuyền có cánh buồm để đón gió đẩy đi. "
                 "Thuyền chở người và hàng qua sông. Thuyền đậu ở bến để người lên xuống.",
        "part": "buồm", "terms": (("con thuyền",), ("cánh buồm", "gió"), ("qua sông",), ("bến", "lên xuống")),
        "scenes": (
            ("Đây là con thuyền. Thuyền muốn đi sang bờ bên kia.", "enter", "lake_surface", None),
            ("Mưa rơi, sóng lắc. Thuyền có cánh buồm để đón gió đẩy đi.", "stay", "lake_surface", "raindrops"),
            ("Con thuyền nhấp nhô rẽ nước đi qua cơn mưa.", "go_to", "lake_surface", "raindrops"),
            ("Trời quang rồi! Thuyền chở người và hàng qua sông. Mình cùng lấy tay làm sóng nhé.", "cross", "lake_surface", "rainbow"),
            ("Thuyền đậu ở bến để người lên xuống. Thuyền lắc lư trên mặt nước.", "stay", "lake_surface", None),
        ),
    },
    {
        "subject": "ô tô", "name": "", "title": "Ô tô đi thăm bà",
        "notes": "Đây là chiếc ô tô. Ô tô có bánh xe tròn để lăn êm. "
                 "Ô tô chở người đi xa cho đỡ mỏi. Ô tô đỗ ở bãi để không chắn lối.",
        "part": "bánh xe", "terms": (("ô tô",), ("bánh xe", "lăn êm"), ("đỡ mỏi",), ("bãi", "chắn lối")),
        "scenes": (
            ("Đây là chiếc ô tô. Ô tô muốn chở bạn đi thăm bà.", "enter", "village_road", None),
            ("Cành khô chắn ngang đường. Ô tô có bánh xe tròn để lăn êm.", "stay", "village_road", "dry_branch"),
            ("Ô tô chạy chậm lại. Bánh xe lăn tới sát cành khô.", "go_to", "village_road", "dry_branch"),
            ("Đường thông rồi! Ô tô chở người đi xa cho đỡ mỏi. Mình cùng kêu bíp bíp nhé.", "cross", "village_road", "flower_bush"),
            ("Ô tô đỗ ở bãi để không chắn lối. Ô tô dừng lại nghỉ.", "stay", "parking_lot", None),
        ),
    },
    {
        "subject": "tàu hỏa", "name": "", "title": "Tàu hỏa chạy ra chợ",
        "notes": "Đây là tàu hỏa. Đầu tàu khỏe kéo nhiều toa để chở nhiều. "
                 "Tàu hỏa kêu tu tu để báo tàu sắp qua. Đường ray giữ tàu chạy đúng lối.",
        "part": "toa", "terms": (("tàu hỏa",), ("đầu tàu", "toa"), ("tu tu", "báo"), ("đường ray",)),
        "scenes": (
            ("Đây là tàu hỏa. Tàu hỏa muốn chạy ra chợ.", "enter", "meadow", None),
            ("Trời đổ mưa to. Đầu tàu khỏe kéo nhiều toa để chở nhiều.", "stay", "meadow", "raindrops"),
            ("Đầu tàu chạy xình xịch đi qua cơn mưa.", "go_to", "meadow", "raindrops"),
            ("Chợ kia rồi! Tàu hỏa kêu tu tu để báo tàu sắp qua. Mình cùng kêu tu tu nhé.", "go_to", "village_market", "market_stall"),
            ("Đường ray giữ tàu chạy đúng lối. Tàu lại xình xịch đi tiếp.", "cross", "meadow", None),
        ),
    },
    {
        "subject": "đầu bếp", "name": "", "title": "Đầu bếp đi chợ nấu canh",
        "notes": "Đây là đầu bếp. Đầu bếp đội mũ để tóc không rơi vào nồi. "
                 "Đầu bếp nấu món ngon để mọi người ăn no. Đầu bếp nấu ăn trong nhà bếp.",
        "part": "mũ", "terms": (("đầu bếp",), ("đội mũ", "tóc"), ("món ngon", "ăn no"), ("nhà bếp",)),
        "scenes": (
            ("Đây là đầu bếp. Đầu bếp muốn nấu nồi canh thật ngon.", "enter", "village_road", None),
            ("Trời bỗng mưa. Đầu bếp đội mũ để tóc không rơi vào nồi.", "stay", "village_road", "raindrops"),
            ("Đầu bếp bước nhanh qua mưa để ra chợ mua rau.", "go_to", "village_market", "market_stall"),
            ("Đủ rau rồi! Đầu bếp nấu món ngon để mọi người ăn no. Mình khuấy canh nhé.", "wave", "village_market", "market_stall"),
            ("Đầu bếp nấu ăn trong nhà bếp. Đầu bếp mang rau về.", "cross", "kitchen", "vegetables"),
        ),
    },
    {
        "subject": "bác sĩ", "name": "", "title": "Bác sĩ đi khám cho bạn nhỏ",
        "notes": "Đây là bác sĩ. Bác sĩ đeo ống nghe để nghe tim, hơi thở. "
                 "Bác sĩ khám bệnh giúp mọi người khỏe mạnh. Bác sĩ làm ở bệnh viện để chữa người bệnh.",
        "part": "ống nghe", "terms": (("bác sĩ",), ("ống nghe", "hơi thở"), ("khám bệnh", "khỏe mạnh"), ("bệnh viện",)),
        "scenes": (
            ("Đây là bác sĩ. Bác sĩ đi làm ở bệnh viện.", "enter", "village_road", None),
            ("Vũng nước chắn lối. Bác sĩ đeo ống nghe để nghe tim, hơi thở.", "stay", "village_road", "puddle"),
            ("Bác sĩ bước tới bên vũng nước thật khéo.", "go_to", "village_road", "puddle"),
            ("Tới bệnh viện rồi! Bác sĩ khám bệnh giúp mọi người khỏe mạnh. Mình cùng hít thật sâu nhé.", "go_to", "hospital_room", None),
            ("Bác sĩ làm ở bệnh viện để chữa người bệnh. Bác sĩ vẫy chào.", "wave", "hospital_room", None),
        ),
    },
    {
        "subject": "lính cứu hỏa", "name": "", "title": "Chú lính cứu hỏa giúp xóm nhỏ",
        "notes": "Đây là chú lính cứu hỏa. Chú đội mũ để che đầu khỏi vật rơi. "
                 "Chú phun nước để dập lửa, cứu người. Chú ở trạm để đi giúp thật nhanh.",
        "part": "mũ", "terms": (("lính cứu hỏa",), ("đội mũ", "che đầu"), ("phun nước",), ("trạm",)),
        "scenes": (
            ("Đây là chú lính cứu hỏa. Chú nghe chuông gọi và đi ngay.", "enter", "village_road", None),
            ("Cành khô chắn đường. Chú đội mũ để che đầu khỏi vật rơi.", "stay", "village_road", "dry_branch"),
            ("Chú lính cứu hỏa bước qua cành khô thật nhanh mà cẩn thận.", "cross", "village_road", "dry_branch"),
            ("Tới nơi rồi! Chú phun nước thật mạnh để giúp mọi người. Mình làm còi ò e nhé.", "go_to", "yard", "puddle"),
            ("Chú ở trạm cứu hỏa để đi giúp thật nhanh. Chú lính cứu hỏa đi về trạm.", "go_to", "fire_station", None),
        ),
    },
    {
        "subject": "công an", "name": "", "title": "Chú công an giúp bạn bị lạc",
        "notes": "Đây là chú công an. Chú mặc đồng phục để mọi người dễ nhận ra. "
                 "Chú công an giúp bạn khi bạn bị lạc. Chú làm ở đồn công an, sẵn sàng giúp đỡ.",
        "part": "đồng phục", "terms": (("công an",), ("đồng phục", "nhận ra"), ("bị lạc",), ("đồn công an",)),
        "scenes": (
            ("Đây là chú công an. Chú công an đi trên đường phố.", "enter", "village_road", None),
            ("Đàn vịt qua đường. Chú giơ tay. Chú mặc đồng phục để mọi người dễ nhận ra.", "stay", "village_road", None),
            ("Trong công viên có một bé đứng khóc. Chú nhìn quanh rồi đi tới.", "go_to", "garden_path", None),
            ("Chú công an giúp bạn khi bạn bị lạc. Chú dẫn bé về đồn công an chờ mẹ.", "cross", "police_station", None),
            ("Chú làm ở đồn công an, sẵn sàng giúp đỡ. Chiều rồi, chú vẫy tay chào con nhé.", "stay", "police_station", None),
        ),
    },
    {
        "subject": "cô giáo", "name": "", "title": "Cô giáo đi hái hoa cho lớp",
        "notes": "Đây là cô giáo. Cô giáo có sách để đọc chuyện hay. "
                 "Cô giáo dạy hát, kể chuyện cho bạn biết thêm. Cô giáo làm việc ở trường mầm non.",
        "part": "sách", "terms": (("cô giáo",), ("sách", "đọc"), ("hát", "kể chuyện"), ("trường mầm non",)),
        "scenes": (
            ("Đây là cô giáo. Cô muốn mang một bông hoa tới lớp.", "enter", "garden_path", None),
            ("Vũng nước chắn lối. Cô giáo có sách để đọc chuyện hay.", "stay", "garden_path", "puddle"),
            ("Cô ôm sách, bước vòng qua vũng nước thật khéo.", "go_to", "garden_path", "puddle"),
            ("Hoa đẹp quá! Cô giáo dạy hát, kể chuyện cho bạn biết thêm. Mình cùng hát nhé.", "go_to", "garden", "flower"),
            ("Cô giáo làm việc ở trường mầm non. Cô đi tới lớp.", "cross", "classroom", None),
        ),
    },
)


def _plain(text: str) -> str:
    return " ".join(ls._normal(text).split())


def find_script(data: Mapping[str, Any]) -> Mapping[str, Any] | None:
    """The fixed script of the run's lesson, when its drawing is the lesson's subject."""

    block = data.get("learning") or {}
    if (not block.get("plot")
            or block.get("fact_source") != "LESSON" or block.get("facts")):
        return None
    notes = _plain(str(data.get("lesson_subject_learning_notes") or ""))
    subject = _plain(str(data.get("confirmed_subject") or ""))
    for script in SCRIPTS:
        if _plain(script["notes"]) != notes:
            continue
        core = re.sub(r"^(?:con|chiếc|cái|chú|cô) ", "", script["subject"])
        return script if re.search(rf"(?<!\w){re.escape(core)}(?!\w)", subject) else None
    return None


def _things(prop: str | tuple[tuple[str, str, str], ...] | None) -> list[dict[str, str]]:
    listed = ((prop, "right", "medium"),) if isinstance(prop, str) else prop or ()
    return [{"name_en": name, "side": side, "size": size} for name, side, size in listed]


def fixed_story(
    data: Mapping[str, Any], script: Mapping[str, Any], narrations: list[str] | None = None,
) -> Story:
    """The script in the stored shape, told in its own words or in ``narrations``."""

    from story_writer.staging import _assemble

    plan = copy.copy(_make_plot_plan(data, [], name_syllables=3))
    sentences = [line.strip() for line in re.split(r"(?<=[.!])\s+", script["notes"]) if line.strip()]
    assigned: list[list[dict[str, Any]]] = [[] for _ in script["scenes"]]
    for number, (scene, sentence, terms) in enumerate(
            zip(_FACT_SCENES, sentences, script["terms"], strict=True)):
        kind = ("WHAT_IT_IS", "PART", "USE", "PLACE")[number]
        assigned[scene].append({
            "id": f"lesson-{number + 1}", "kind": kind, "text": sentence,
            "part": script["part"] if kind == "PART" else None, "key_terms": list(terms),
        })
    plan.assigned = assigned
    plan.name = script["name"]
    rows = {}
    for n, facts, (_text, move, place, prop) in zip(plan.numbers, assigned, script["scenes"], strict=True):
        rows[n] = {
            **dict.fromkeys(STORY_KEYS, ""),
            "key_term": script["subject"], "part": next((f["part"] for f in facts if f["part"]), None),
            "background_en": PLACE_DESCRIPTIONS[place],
            "props": _things(prop),
            "stage": {"place": place, "move": move, "view": "medium", "light": "day"},
            "coded": True, "approved_template": narrations is None,
        }
    return _assemble(
        plan, script["title"], rows, {}, set(), narrations or [scene[0] for scene in script["scenes"]],
        character_name=script["name"],
    )


_TELLER = (
    "Bạn kể kịch bản của giáo viên thành đúng năm cảnh video cho trẻ ba đến sáu tuổi.\n"
    "title là tên truyện ngắn; name là tên riêng của nhân vật (như Bông).\n"
    "MỖI CẢNH CÓ HAI CÂU: cau_1 và cau_2, mỗi câu 8 đến 11 từ, cả cảnh từ {paced} đến {words} từ.\n"
    "1. Giữ đúng nhân vật, đồ vật, nơi chốn, thứ tự và kết thúc của giáo viên. Có "
    "sentence_of_each_scene thì cau_1 của cảnh n là nguyên câu n. Kịch bản chỉ một hai câu thì kể "
    "thành việc nhỏ có đầu có cuối: nhân vật muốn gì (viết chữ muốn), làm, được, chào ra về. Con vật thì thử một chỗ chưa được rồi mới được; người làm nghề thì làm từng bước của nghề, không có đoạn tìm chưa thấy.\n"
    "2. Điều chính trẻ học là câu vì sao hoặc để làm gì trong lesson_sentences; cho nhân vật tự "
    "làm việc đó. Cảnh nào cũng có điều để trẻ học hoặc làm theo. Chỉ dùng kiến thức trong "
    "lesson_sentences. Không chép câu kiến thức.\n"
    "3. Chỉ kể thứ trẻ nhìn thấy: nhân vật, bộ phận trong visible_parts, nơi chốn, đồ vật trong "
    "danh sách; không gọi tên loài hoa; không viết câu chỉ tả cảm giác. Đã đếm một bộ phận thì "
    "cả truyện gọi đúng con số ấy. Bộ phận không có trong visible_parts (như mũi) thì không nhắc.\n"
    "4. {call_rule}\n"
    "5. Viết tên loài trước tên riêng ở cảnh một và cảnh ba (như \"thỏ Bông\"), đúng chữ trong drawing_subject (chó, không thay bằng cún). Không mở câu bằng "
    "Bé hay Con. Tiếng Việt, không chữ số, không câu hỏi, mỗi câu kết thúc bằng . hoặc !\n"
    "6. prop là đồ vật trong câu, không có thì none. move: stay khi ở yên, go_to khi tới đồ vật, "
    "cross khi sang nơi khác.\n"
    "Ví dụ mẫu cho bài khác (con thỏ, \"Thỏ ăn rau để mau lớn\"), chỉ học cách viết, không chép "
    "nhân vật hay đồ vật:\n"
    "cảnh một: Sáng nay, thỏ Bông tung tăng chạy ra khu vườn. | Bụng đói meo, Bông đi tìm rau non "
    "để ăn.\n"
    "cảnh hai: Bông nhảy tới bên chiếc ghế gỗ to. | Dưới ghế không có rau, Bông lại nhảy đi tiếp.\n"
    "cảnh ba: Bông vểnh hai tai dài lên nhìn quanh. | Thỏ Bông thấy luống rau xanh ở phía xa.\n"
    "cảnh bốn: Bông ngồi xuống gặm rau giòn rồm rộp. | {rabbit_end}\n"
    "cảnh năm: Ăn rau xong, Bông no căng cái bụng tròn. | Bông vẫy hai tai dài chào khu vườn rồi "
    "về.\n"
    "Ví dụ mẫu cho truyện làm việc (bác làm vườn, \"Tưới cây để cây mau lớn\"), việc nào cũng có "
    "làm từng bước của nghề, không có đoạn tìm chưa thấy:\n"
    "cảnh một: Sáng nay, bác làm vườn Tâm đội nón ra sân. | Cây non đang khát, bác Tâm muốn tưới cho "
    "cây.\n"
    "cảnh hai: Bác Tâm xách thùng đi ra bên giếng tròn. | Bác múc đầy một thùng nước trong mát lạnh.\n"
    "cảnh ba: Bác làm vườn Tâm đi tới luống cây non. | Đất dưới gốc cây đang khô và nứt.\n"
    "cảnh bốn: Bác nghiêng thùng tưới đều từng gốc cây non. | {gardener_end}\n"
    "cảnh năm: Tưới cây xong, lá non xanh tươi trở lại. | Bác Tâm vẫy tay chào khu vườn rồi về.\n"
    "Trả về đúng JSON."
)
# Owner rule: an animal story asks the child to listen to the animal or to watch it, never to do
# what it does; a vehicle or a job story asks the child to join in.
_ANIMAL_KINDS = frozenset(("walker", "bird", "fish", "insect", "crawler"))
_CALL_WORDS = {
    False: {
        "call_rule": "cau_2 của cảnh bốn bắt đầu bằng Mình cùng và kết thúc bằng nhé!",
        "rabbit_end": "Mình cùng nhai rau như thỏ Bông nhé!",
        "gardener_end": "Mình cùng tưới cây như bác làm vườn Tâm nhé!",
    },
    True: {
        "call_rule": (
            "Truyện con vật rủ trẻ nghe hoặc xem nhân vật, không rủ trẻ làm theo: cau_2 của cảnh "
            "bốn là \"Mình cùng nghe <tên> kêu <tiếng> nào: <tiếng>!\" (ví dụ Mình cùng nghe Mướp "
            "kêu meo meo nào: meo meo!) hoặc, con vật không kêu, \"Mình cùng xem <tên> <việc nó "
            "làm> nào!\" (ví dụ Mình cùng xem Bơ quẫy đuôi nào!)."
        ),
        "rabbit_end": "Mình cùng xem thỏ Bông gặm rau giòn nào!",
        "gardener_end": "Mình cùng xem bác Tâm tưới cây nào!",
    },
}
_MOVES = ("enter", "stay", "go_to", "cross", "wave")
_TELL_ASKS = 3
# A scene shorter than this leaves the video silent: seconds are never cut below the video minimum.
_PACED_WORDS = 15
# A scene keeps at least this share of the words of the teacher's sentence.
_KEPT_SHARE = 0.85
_CALL_SCENE = 3  # the success: unless the story is an animal's, it asks the child to join in


def _lecture(narration: str, notes: str) -> str | None:
    """The sentence of ``narration`` that only repeats a sentence of the lesson notes."""

    facts = [set(ls._words(line)) for line in re.split(r"(?<=[.!?])\s+", notes) if line.strip()]
    for sentence in re.split(r"(?<=[.!?…])\s+", narration):
        said = set(ls._words(sentence))
        if any(fact and fact <= said and len(said - fact) <= 2 for fact in facts):
            return sentence
    return None


# A named kind of flower is never painted: the picture shows a flower, not a rose.
_FLOWER_KINDS = re.compile(
    r"(?<!\w)hoa (hồng|cúc|sen|lan|mai|đào|ly|huệ|hướng dương|tulip|nhài|phượng|giấy)(?!\w)")
# Body parts a narration may only name when the drawing shows them. Words with another common
# meaning (hoa, lá, cành, thân, đầu, mai, cổ) are left to the reviewer.
_BODY_PARTS = (
    "bánh xe", "vây lưng", "vây bụng", "vây ngực", "vây đuôi", "chân", "tai", "mũi", "mắt",
    "miệng", "mỏ", "đuôi", "cánh", "vây", "râu", "vảy", "vòi", "sừng", "bờm", "ngà", "mào",
    "càng", "răng", "lưỡi",
)
_PART = re.compile(r"(?<!\w)(?:" + "|".join(_BODY_PARTS) + r")(?!\w)")
_PART_COUNT = re.compile(
    r"(?<!\w)(hai|ba|bốn|năm|sáu|bảy|tám|mười|\d+|đôi|cặp) (?:(?:cái|chiếc) )?("
    + "|".join(_BODY_PARTS) + r")(?!\w)")
# Said of a mood, not of the screen. A sound ("Sột soạt!") is heard and stays.
_MOOD = re.compile(
    r"(?<!\w)(?:cảm giác|cảm thấy|khoan khoái|dễ chịu|tuyệt vời|thật tuyệt|thú vị|"
    r"vui (?:quá|ghê|thật)|thích (?:quá|ghê|thật))(?!\w)")
# The sky and the time of day are on the screen too.
_SKY_WORDS = ("trời", "nắng", "mưa", "gió", "mây", "sáng", "trưa", "chiều", "tối")


def _shown_fault(
    scenes: list[dict[str, Any]], *, subject: str, name: str, features: list[str],
    direction: str,
) -> str | None:
    """The first thing a telling says that the video cannot show, or says in two ways.

    The teacher's own words are the story and pass. Everything else names only what is on the
    screen: no kind of flower, no body part the drawing does not show (checked when the drawing
    was read), no sentence that only tells a mood and names nothing to look at, and one count for each part.
    """

    from story_writer.checks import _EXTRA_PARTS, _PART_IDIOMS, _part_visible, _says

    given = ls._normal(direction)
    evidence = " ".join([subject, *features])
    own = [word for word in (ls._normal(name), *ls._subject_names(subject)) if word]
    counts: dict[str, tuple[int, int, str]] = {}
    for number, scene in enumerate(scenes, start=1):
        for sentence in re.split(r"(?<=[.!?…])\s+", scene["narration"]):
            text = ls._normal(sentence)
            if not text or text.rstrip(".!") in given:
                continue
            if (kind := _FLOWER_KINDS.search(text)) and kind[0] not in given:
                return (f"cảnh {number} nói \"{kind[0]}\" nhưng hình chỉ vẽ bông hoa; "
                        "nói bông hoa hoặc khóm hoa")
            bare = _PART_IDIOMS.sub(" ", text)
            parts = _PART.findall(bare)
            if features:
                for part in parts:
                    seen = _part_visible(part, evidence) or any(
                        _says(evidence, word) for word in _EXTRA_PARTS.get(part, ()))
                    if not seen and part not in given:
                        return (f"cảnh {number} nhắc \"{part}\" nhưng hình không có; "
                                "chỉ kể bộ phận có trong visible_parts")
            for said, part in _PART_COUNT.findall(bare):
                count = 2 if said in ("đôi", "cặp") else ls.largest_count(said)
                before = counts.setdefault(part, (count, number, said))
                if before[0] != count:
                    return (f"cảnh {before[1]} nói \"{before[2]} {part}\", cảnh {number} nói "
                            f"\"{said} {part}\"; cả truyện dùng một cách đếm")
            shown = (
                parts or named_props(sentence, name) or text.startswith("mình cùng")
                or any(_says(text, word) for word in (*own, *PLACE_WORDS, *_SKY_WORDS))
            )
            if not shown and _MOOD.search(text):
                return (f"cảnh {number} có câu \"{sentence}\" không kể việc gì nhìn thấy được; "
                        "thay bằng một việc nhân vật làm")
    return None


_PLAIN_WORDS = frozenset((
    "có", "và", "cái", "chiếc", "con", "một", "những", "các", "rất", "thật", "là", "của",
    "với", "để", "dùng", "thì", "mà", "ở", "trong", "trên", "đây", "này", "đó", "giúp",
    "nhờ", "vì", "nên", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "mười", "đôi",
    "cặp",
))
_WHY = re.compile(r"(?<!\w)(?:để|giúp|nhờ|vì|nên)(?!\w)")


def _lesson_point(notes: str, subject: str, name: str) -> tuple[str, list[str]] | None:
    """The why-or-how of the lesson notes: its sentence and the words that carry it.

    Lesson notes hold what the thing is, a part, what it does and where it lives. The point is
    the third of four sentences (the use); in shorter notes it is the sentence that gives a
    reason or a use. A lesson of part names alone has no point to ask for.
    """

    lines = [line.strip() for line in re.split(r"(?<=[.!?…])\s+", notes) if line.strip()]
    chosen = lines[2] if len(lines) == 4 else None  # the checked form: its third idea is the use
    if chosen is None:
        chosen = next((line for line in lines if _WHY.search(ls._normal(line))), None)
    if chosen is None:
        chosen = next((line for line in lines if not _PART.search(ls._normal(line))), None)
    if chosen is None:
        return None
    left_out = {
        *_PLAIN_WORDS, *ls._words(name), *ls._words(subject),
        *(word for part in _BODY_PARTS for word in part.split()),
    }
    words = [word for word in dict.fromkeys(ls._words(chosen)) if word not in left_out]
    return (chosen, words) if len(words) >= 2 else None


def _point_fault(scenes: list[dict[str, Any]], *, notes: str, subject: str, name: str) -> str | None:
    """Asks again when no scene has the character do the thing the lesson is about."""

    point = _lesson_point(notes, subject, name)
    if point is None:
        return None
    sentence, words = point
    need = max(2, (len(words) + 1) // 2)
    if any(len(set(words) & set(ls._words(scene["narration"]))) >= need for scene in scenes):
        return None
    return (f"truyện chưa kể điều chính của bài \"{sentence}\"; cho nhân vật tự làm việc đó "
            "trong một cảnh, với đồ vật trẻ thấy trên hình (không chép nguyên câu)")


def _sentences_of(direction: str) -> list[str]:
    """The teacher's story sentences; a Teacher run gives them on the ``Định hướng`` line."""

    first = re.search(r"(?m)^Định hướng: (.+)$", direction)
    text = first.group(1) if first else direction
    return [line.strip() for line in re.split(r"(?<=[.!?])\s+|\n+", text) if line.strip()]


def _telling_fault(
    scenes: list[dict[str, Any]], max_words: int, told: list[str], notes: str = "",
) -> str | None:
    """``told`` holds the teacher's sentence of each scene when the script has one per scene."""

    for number, (scene, sentence) in enumerate(zip(scenes, told or [""] * len(scenes), strict=True), start=1):
        wanted = set(ls._words(sentence))
        lost = wanted - set(ls._words(scene["narration"]))
        if len(wanted) - len(lost) < _KEPT_SHARE * len(wanted):
            return (f"cảnh {number} phải giữ nguyên câu của giáo viên: {sentence} "
                    f"(thiếu: {' '.join(sorted(lost))})")
        line = scene["narration"]
        # A sentence the teacher wrote is the story, also when it is a sentence of the lesson.
        repeated = _lecture(line, notes)
        if repeated and not set(ls._words(repeated)) <= wanted:
            return (f"cảnh {number} chép câu kiến thức \"{repeated}\"; "
                    "thay bằng một việc nhân vật đang làm")
        count = len(line.split())
        if count < ls.MIN_NARRATION_WORDS or count > max_words:
            return f"cảnh {number} có {count} từ, phải từ {ls.MIN_NARRATION_WORDS} đến {max_words} từ"
        if not line.endswith((".", "!")) or "?" in line or re.search(r"\d", line):
            return f"cảnh {number} phải là câu kể, không chữ số, kết thúc bằng . hoặc !"
    return None


def _other_call(line: str) -> bool:
    """Does the line ask the child along other than to listen or to watch?"""

    said = ls._normal(line)
    allowed = re.findall(r"mình cùng (?:nghe|xem) (?:\S+ )+?nào\b", said)
    return said.count("mình cùng") != len(allowed)


def _joined(scene: Mapping[str, Any]) -> str:
    """The narration of one answered scene: its two sentences, in one line."""

    said = [scene["narration"]] if scene.get("narration") else [scene["cau_1"], scene["cau_2"]]
    return " ".join(part for part in map(_clean, said) if part)


def _clean(text: object) -> str:
    """One answered text without the stray marks the sampled model puts around it (",cún ..." or ", ")."""

    line = " ".join(str(text).split()).lstrip(" ,.;:!?-")
    return line[:1].upper() + line[1:]


def teacher_story(data: Mapping[str, Any], model: ls.GenerateJson) -> Story | None:
    """The teacher's own script told in five scenes; ``None`` when there is none to tell.

    No scene planner and no picture-action rules: the words follow the teacher, and each scene
    takes the nearest drawable place, prop and move.
    """

    from story_writer.draft_adapter import approved_places
    from story_writer.staging import _assemble

    block = data.get("learning") or {}
    direction = str(data.get("lesson_direction") or "").strip()
    if (not direction or not block.get("plot") or block.get("fact_source") != "LESSON"
            or block.get("facts") or str(block.get("script") or "") == "READY"):
        return None
    plan = copy.copy(_make_plot_plan(data, [], name_syllables=3))
    if plan.data.get("_lesson_mismatch"):
        return None
    max_words = int(block["max_words"])
    places = approved_places(motion_family(plan.subject))
    schema = {
        "type": "object", "additionalProperties": False, "required": ["title", "name", "scenes"],
        "properties": {
            "title": {"type": "string", "maxLength": 60},
            "name": {"type": "string", "maxLength": 20},
            "scenes": {"type": "array", "minItems": len(plan.numbers), "maxItems": len(plan.numbers), "items": {
                "type": "object", "additionalProperties": False,
                "required": ["cau_1", "cau_2", "place", "prop", "move"],
                "properties": {
                    # Two fields, because a rule alone did not get two sentences out of the model.
                    "cau_1": {"type": "string", "minLength": 28, "maxLength": 120},
                    "cau_2": {"type": "string", "minLength": 28, "maxLength": 100},
                    "place": {"type": "string", "enum": list(places)},
                    "prop": {"type": "string", "enum": [*APPROVED_PROPS, "none"]},
                    "move": {"type": "string", "enum": list(_MOVES)},
                },
            }},
        },
    }
    told = _sentences_of(direction)
    told = told if len(told) == len(plan.numbers) else []
    user = json.dumps({
        "teacher_script": direction,
        **({"sentence_of_each_scene": told} if told else {}),
        "lesson_sentences": str(data.get("lesson_subject_learning_notes") or ""),
        "visible_parts": [str(feature) for feature in data.get("visible_features") or ()],
        "drawing_subject": str(data.get("confirmed_subject") or ""),
        "adult_wish": str(data.get("adult_rewrite_hint") or data.get("adult_confirmed_idea") or ""),
        **({"no_given_name": f"name để trống; gọi nhân vật là {job[1]}"}
           if (job := job_title(plan.subject)) else {}),
    }, ensure_ascii=False)
    paced = min(_PACED_WORDS, max_words)
    animal = _subject_kind(plan.subject) in _ANIMAL_KINDS
    system = _TELLER.format(paced=paced, words=max_words, **_CALL_WORDS[animal])
    asked, problem = user, "LEARNING_SCRIPT_INVALID"
    short = None  # a good telling with scenes too short to pace: kept in case none is better
    for _attempt in range(_TELL_ASKS):
        try:
            answer = json.loads(model(system, asked, schema, 1_200))
            scenes = [{**scene, "narration": _joined(scene)} for scene in answer["scenes"]]
            # A title of stray marks is not worth another ask; a name of stray marks is no name.
            title = _clean(answer["title"]) or plan.subject[:1].upper() + plan.subject[1:]
            name = "" if job_title(plan.subject) else _clean(answer["name"]).rstrip(" ,.;:!?-")
            if len(scenes) != len(plan.numbers):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            continue
        fault = _telling_fault(
            scenes, max_words, told, str(data.get("lesson_subject_learning_notes") or ""))
        if fault is None and not ls.subject_repeated(
                [scene["narration"] for scene in scenes], subject=plan.subject, character_name=name):
            fault = (f"chữ chỉ {plan.subject} phải có ở ít nhất hai cảnh và nhân vật ở ít nhất ba "
                     f"cảnh; viết tên loài trước tên {name} ở cảnh một và cảnh ba")
        if fault is None:
            fault = _shown_fault(
                scenes, subject=plan.subject, name=name, direction=direction,
                features=[str(feature) for feature in data.get("visible_features") or ()])
        if fault is None and not told:  # a full script of the teacher is the story as it is
            fault = _point_fault(
                scenes, subject=plan.subject, name=name,
                notes=str(data.get("lesson_subject_learning_notes") or ""))
        # The teacher's own words are the story; only a call the model added is taken back.
        if fault is None and animal and "mình cùng" not in ls._normal(direction) and any(
                _other_call(scene["narration"]) for scene in scenes):
            fault = ("truyện con vật chỉ rủ trẻ nghe hoặc xem: \"Mình cùng nghe ... nào: ...!\" "
                     "hoặc \"Mình cùng xem ... nào!\"")
        if fault is None:
            plan.assigned = [[] for _ in scenes]
            # A first sentence that names no place belongs where the story mostly happens.
            if not any(f" {word} " in ls._normal(scenes[0]["narration"]) for word in PLACE_WORDS):
                scenes[0]["place"] = Counter(scene["place"] for scene in scenes).most_common(1)[0][0]
            plan.name = name if name and name in scenes[0]["narration"] else ""
            rows, before = {}, None
            spoken: set[str] = set()  # the things the words have named so far
            for n, scene in zip(plan.numbers, scenes, strict=True):
                place = scene["place"] if scene["place"] in places else places[0]
                move = scene["move"] if scene["move"] in _MOVES else "stay"
                if before is None:
                    move = "enter"
                elif place != before and move in ("stay", "wave"):
                    move = "cross"
                before = place
                # What the sentence names is shown. The model's own choice stands in only for a
                # thing the character goes to, or one the words named earlier in the story.
                props = list(dict.fromkeys(code for _, code in named_props(scene["narration"])))[:2]
                if (not props and scene["prop"] in APPROVED_PROPS
                        and (move == "go_to" or scene["prop"] in spoken)):
                    props = [scene["prop"]]
                spoken.update(props)
                rows[n] = {
                    **dict.fromkeys(STORY_KEYS, ""),
                    "key_term": plan.subject[:60], "part": None,
                    "background_en": PLACE_DESCRIPTIONS[place],
                    "props": [{"name_en": prop, "side": "right", "size": "medium"} for prop in props],
                    "stage": {"place": place, "move": move, "view": "medium", "light": "day"},
                    "coded": True, "approved_template": False,
                }
            try:
                story = _assemble(plan, title, rows, {}, set(), [s["narration"] for s in scenes],
                                  character_name=plan.name)
            except ls.LearningStoryError as error:
                fault = str(error)[:60]
            else:
                brief = [n for n, scene in enumerate(scenes, 1) if len(scene["narration"].split()) < paced]
                called = len(scenes) <= _CALL_SCENE or (
                    "mình cùng" in ls._normal(scenes[_CALL_SCENE]["narration"]) if animal
                    else "nhé" in ls._words(scenes[_CALL_SCENE]["narration"]))
                if not brief and called:
                    return story
                # Asked again; a telling that is only short or lacks the call is still used.
                short = short or story
                fault = (f"cảnh {', '.join(map(str, brief))} ngắn quá, mỗi cảnh ít nhất {paced} từ"
                         if brief else
                         f"cảnh {_CALL_SCENE + 1} thiếu lời rủ trẻ nghe hoặc xem "
                         "(Mình cùng nghe ... nào!)" if animal else
                         f"cảnh {_CALL_SCENE + 1} thiếu lời rủ trẻ làm theo (Mình cùng ... nhé!)")
        _LOG.warning("lesson_story_refused teller=teacher code=%s", fault)
        problem = fault
        asked = f"{user}\nLần trước sai: {problem}. Viết lại cả năm cảnh."
    if short is not None:
        return short
    raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")


def lesson_story(
    data: Mapping[str, Any], script: Mapping[str, Any],
    write: Callable[[Mapping[str, Any]], Story], shown: Callable[[Story], bool],
) -> Story:
    """The adult's choice: the ready script, or a story the AI writes from the lesson plan.

    The AI writes from the lesson's notes and the teacher's own direction. The ready script
    stands in only when the AI produces no sentence of its own.
    """

    def ready_story() -> Story | None:
        try:
            story = fixed_story(data, script)
        except ls.LearningStoryError as error:
            _LOG.warning("lesson_story_refused teller=script code=%s", str(error)[:60])
            return None
        return story if shown(story) else None

    if str((data.get("learning") or {}).get("script") or "") == "READY":
        return ready_story() or write(data)
    try:
        written = write(data)
    except ls.LearningStoryError as error:
        _LOG.warning("lesson_story_refused teller=writer code=%s", str(error)[:60])
        fallback = ready_story()
        if fallback is None:
            raise
        return fallback
    # A story no model wrote is a bare template: the lesson's own script says more.
    if written[1].get("script_source") == "TEMPLATE":
        return ready_story() or written
    return written
