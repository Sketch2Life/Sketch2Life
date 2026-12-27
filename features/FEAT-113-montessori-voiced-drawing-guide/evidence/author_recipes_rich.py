"""Richer drawing recipes for the fifteen wave-1 subjects (FEAT-113, amendment 6).

Each subject keeps the same parts, in the same order, as its guide pack. Every step now draws a full, recognisable
piece (not one bare outline), and every closed shape carries a fill colour used for the coloured preview. The child's
guide follows the outlines only. Run:  python author_recipes_rich.py  (writes resources/drawing_recipes/vi.<subject>.simple.json
and prints rule breaks from check_recipe).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "backend" / "src"
sys.path.insert(0, str(ROOT))
from sketch2life.domain.drawing_recipe import check_recipe, parse_recipe  # noqa: E402

OUT = ROOT / "sketch2life" / "resources" / "drawing_recipes"

SKIN = "#f6d3b3"
WHITE = "#ffffff"


def _f(d, fill):
    if fill:
        d["fill"] = fill
    return d


def oval(cx, cy, rx, ry, fill=None):
    return _f({"shape": "oval", "center": [cx, cy], "rx": rx, "ry": ry}, fill)


def circ(cx, cy, r, fill=None):
    return _f({"shape": "circle", "center": [cx, cy], "radius": r}, fill)


def dot(x, y, r=1.8):
    return {"shape": "dot", "center": [x, y], "radius": r}


def line(a, b):
    return {"shape": "line", "from": list(a), "to": list(b)}


def poly(pts, fill=None):
    return _f({"shape": "polyline", "points": [list(p) for p in pts]}, fill)


def tri(pts, fill=None):
    return _f({"shape": "triangle", "points": [list(p) for p in pts]}, fill)


def curve(pts, fill=None):
    return _f({"shape": "curve", "points": [list(p) for p in pts]}, fill)


def rect(x, y, w, h, fill=None):
    return _f({"shape": "rect", "corner": [x, y], "width": w, "height": h}, fill)


def step(part, text, *strokes):
    return {"part": part, "instruction_vi": text, "strokes": list(strokes)}


def smile(cx, cy, w=8):
    return curve([(cx - w, cy), (cx - w / 2, cy + 4), (cx + w / 2, cy + 4), (cx + w, cy)])


def face(cx=50, cy=45, glasses=False):
    out = [dot(cx - 7, cy, 1.9), dot(cx + 7, cy, 1.9), smile(cx, cy + 7, 7)]
    out += [oval(cx - 12, cy + 5, 3, 2, "#f8a5b0"), oval(cx + 12, cy + 5, 3, 2, "#f8a5b0")]
    if glasses:
        out = [circ(cx - 7, cy, 5), circ(cx + 7, cy, 5), *out[:3]]
    return out


def person_coat(fill, left=12, right=88):
    return poly([(left, 96), (left + 2, 74), (30, 62), (70, 62), (right - 2, 74), (right, 96)], fill)


def head(cx=50, cy=42, r=19):
    return [rect(cx - 6, cy + r - 4, 12, 8, SKIN), circ(cx, cy, r, SKIN)]


R = {}

# ----------------------------------------------------------------------------- animals
R["cat"] = ("Vẽ con mèo", ["mèo", "con mèo", "chú mèo", "mèo con", "mèo mướp", "cat"], [
    step("thân", "Vẽ thân tròn và bụng sáng màu.", oval(50, 70, 24, 24, "#f2a03d"), oval(50, 75, 12, 15, "#fde3b8")),
    step("đầu", "Vẽ hình bầu dục to làm đầu.", oval(50, 36, 22, 18, "#f2a03d")),
    step("tai", "Vẽ hai tai nhọn có phần hồng bên trong.",
         tri([(30, 27), (31, 8), (46, 19)], "#f2a03d"), tri([(70, 27), (69, 8), (54, 19)], "#f2a03d"),
         tri([(34, 24), (34, 13), (42, 19)], "#f4a6c8"), tri([(66, 24), (66, 13), (58, 19)], "#f4a6c8")),
    step("mắt", "Vẽ hai mắt tròn và mũi tam giác.",
         oval(42, 34, 4, 5, WHITE), oval(58, 34, 4, 5, WHITE), dot(42, 35, 2.2), dot(58, 35, 2.2),
         tri([(47, 41), (53, 41), (50, 45)], "#f4a6c8")),
    step("miệng", "Vẽ miệng cong sang hai bên.",
         curve([(50, 45), (50, 49), (46, 50), (43, 47)]), curve([(50, 45), (50, 49), (54, 50), (57, 47)])),
    step("râu", "Vẽ ba sợi râu dài mỗi bên.",
         line((29, 39), (11, 35)), line((29, 42), (10, 43)), line((30, 45), (13, 51)),
         line((71, 39), (89, 35)), line((71, 42), (90, 43)), line((70, 45), (87, 51))),
    step("chân", "Vẽ hai chân trước có chân tròn.",
         rect(36, 76, 10, 14, "#f2a03d"), rect(54, 76, 10, 14, "#f2a03d"),
         oval(41, 91, 7, 4, "#fde3b8"), oval(59, 91, 7, 4, "#fde3b8")),
    step("đuôi", "Vẽ chiếc đuôi dài cong lên.",
         curve([(72, 86), (88, 94), (96, 76), (90, 60), (87, 56), (84, 60), (88, 74), (86, 80), (80, 82), (72, 78)], "#f2a03d")),
])

R["dog"] = ("Vẽ chú chó", ["chó", "con chó", "chú chó", "cún", "chó con", "dog"], [
    step("thân", "Vẽ thân tròn dài và một đốm nâu.", oval(58, 58, 28, 17, "#e0a458"), oval(68, 52, 9, 7, "#b9762f")),
    step("đầu", "Vẽ đầu tròn có mõm phía trước.", circ(26, 42, 13, "#e0a458"), oval(15, 47, 8, 6, "#fde3b8")),
    step("tai", "Vẽ một chiếc tai cụp xuống.",
         curve([(30, 31), (42, 30), (42, 48), (34, 52), (32, 46), (30, 40), (30, 31)], "#8a5a2b")),
    step("mắt", "Chấm mắt, mũi và vẽ miệng.",
         oval(22, 38, 3.4, 3.4, WHITE), dot(22, 38, 1.6), dot(8, 46, 2.6),
         curve([(10, 51), (14, 54), (20, 53), (23, 50)])),
    step("chân trước", "Vẽ hai chân trước.",
         rect(34, 66, 8, 24, "#e0a458"), rect(46, 66, 8, 24, "#e0a458"), oval(38, 91, 6, 3.5, "#fde3b8"), oval(50, 91, 6, 3.5, "#fde3b8")),
    step("chân sau", "Vẽ hai chân sau.",
         rect(68, 70, 8, 20, "#e0a458"), rect(80, 70, 8, 20, "#e0a458"), oval(72, 91, 6, 3.5, "#fde3b8"), oval(84, 91, 6, 3.5, "#fde3b8")),
    step("đuôi", "Vẽ đuôi cong vểnh lên.",
         curve([(84, 54), (92, 46), (95, 34), (91, 30), (88, 40), (80, 50), (84, 54)], "#8a5a2b")),
])

R["chicken"] = ("Vẽ con gà", ["gà", "con gà", "gà mái", "gà con", "chicken"], [
    step("bụng", "Vẽ thân gà tròn làm bụng.", oval(50, 62, 28, 24, "#f7d58a")),
    step("đầu", "Vẽ vòng tròn làm đầu.", circ(34, 36, 13, "#f7d58a")),
    step("lưng", "Vẽ nét cong làm lưng gà.", curve([(46, 41), (56, 43), (66, 47), (72, 54)])),
    step("đuôi", "Vẽ ba chiếc lông đuôi cong.",
         curve([(76, 53), (82, 42), (90, 32), (93, 36), (87, 48), (80, 57), (76, 53)], "#d9534f"),
         curve([(77, 58), (86, 52), (94, 48), (95, 53), (87, 62), (79, 64), (77, 58)], "#f08a3c"),
         curve([(74, 49), (78, 37), (84, 25), (88, 28), (84, 41), (78, 51), (74, 49)], "#f2c14e")),
    step("mào", "Vẽ mào đỏ, mỏ nhọn và mắt.",
         poly([(28, 25), (27, 15), (31, 19), (34, 12), (37, 19), (41, 15), (40, 25)], "#e63946"),
         tri([(22, 31), (11, 37), (22, 41)], "#f5a623"), dot(30, 33, 1.8), oval(21, 47, 3, 4, "#e63946")),
    step("chân", "Vẽ hai chân có ngón chân.",
         line((44, 84), (44, 94)), poly([(38, 95), (44, 94), (50, 95)]), line((58, 84), (58, 94)), poly([(52, 95), (58, 94), (64, 95)])),
    step("cánh", "Vẽ chiếc cánh to có lông.",
         curve([(46, 56), (58, 52), (70, 60), (66, 72), (54, 74), (46, 66), (46, 56)], "#f0b45c"),
         line((54, 62), (62, 65)), line((52, 68), (60, 70))),
])

R["fish"] = ("Vẽ con cá", ["cá", "con cá", "cá vàng", "chú cá", "fish"], [
    step("thân", "Vẽ thân cá hình bầu dục và bụng sáng.", oval(46, 52, 32, 22, "#ffb347"), oval(46, 62, 22, 9, "#ffe0b0")),
    step("đuôi", "Vẽ chiếc đuôi xòe như cái quạt.", poly([(76, 52), (95, 34), (89, 52), (95, 70), (76, 52)], "#f08a3c")),
    step("mắt", "Vẽ mắt tròn, chấm giữa, thêm miệng.",
         circ(30, 46, 6, WHITE), dot(29, 46, 2.6), curve([(15, 55), (18, 58), (22, 58), (25, 56)])),
    step("vây trên", "Vẽ vây trên lên cao.", poly([(30, 34), (42, 13), (62, 32)], "#f08a3c")),
    step("vây dưới", "Vẽ vây dưới nhỏ.", poly([(40, 73), (48, 90), (62, 73)], "#f08a3c")),
    step("sọc", "Vẽ ba sọc trắng trên thân.",
         curve([(46, 35), (51, 45), (51, 59), (46, 69), (43, 59), (43, 45), (46, 35)], "#fff3de"),
         curve([(57, 35), (62, 45), (62, 59), (57, 69), (54, 59), (54, 45), (57, 35)], "#fff3de"),
         curve([(67, 39), (71, 47), (71, 57), (67, 64), (64, 57), (64, 47), (67, 39)], "#fff3de")),
])

R["elephant"] = ("Vẽ con voi", ["voi", "con voi", "chú voi", "voi con", "elephant"], [
    step("thân", "Vẽ thân voi to tròn.", oval(60, 56, 30, 24, "#9fb4c7"), oval(60, 66, 18, 10, "#b9c9d8")),
    step("đầu", "Vẽ cái đầu tròn ở bên trái.", circ(28, 46, 17, "#9fb4c7")),
    step("vòi", "Vẽ chiếc vòi dài cong xuống.",
         poly([(17, 53), (10, 63), (9, 75), (13, 86), (21, 91), (26, 87), (21, 81), (19, 71), (22, 61), (28, 56)], "#9fb4c7"),
         line((13, 68), (19, 68)), line((13, 77), (19, 77))),
    step("mắt", "Vẽ mắt tròn nhỏ có lông mi.", oval(23, 41, 3.4, 3.4, WHITE), dot(23, 41, 1.6)),
    step("tai", "Vẽ chiếc tai to như cái quạt.",
         curve([(34, 32), (48, 26), (56, 40), (48, 56), (38, 54), (34, 44), (34, 32)], "#c6d4e1")),
    step("chân trước", "Vẽ hai chân trước to khỏe.", rect(44, 72, 10, 20, "#9fb4c7"), rect(56, 72, 10, 20, "#9fb4c7"), line((46, 89), (52, 89)), line((58, 89), (64, 89))),
    step("chân sau", "Vẽ hai chân sau.", rect(71, 72, 10, 20, "#9fb4c7"), rect(83, 72, 10, 20, "#9fb4c7")),
    step("đuôi", "Vẽ chiếc đuôi nhỏ có chùm lông.", curve([(88, 48), (94, 53), (95, 62), (92, 68)]), oval(92, 71, 3, 3.5, "#7f93a6")),
])

# ----------------------------------------------------------------------------- transport
R["car"] = ("Vẽ ô tô", ["ô tô", "xe hơi", "xe ô tô", "car"], [
    step("thân xe", "Vẽ thân xe có mui và cửa.",
         poly([(8, 66), (8, 54), (24, 51), (32, 35), (66, 35), (78, 51), (92, 55), (92, 66), (8, 66)], "#e84c4c"),
         line((50, 39), (50, 64)), line((55, 54), (62, 54))),
    step("bánh xe", "Vẽ hai bánh xe tròn.", circ(28, 68, 11, "#3d3d4e"), circ(72, 68, 11, "#3d3d4e")),
    step("trục", "Vẽ trục giữa mỗi bánh.", circ(28, 68, 5, "#cfd8dc"), circ(72, 68, 5, "#cfd8dc"), dot(28, 68, 1.5), dot(72, 68, 1.5)),
    step("cửa sổ", "Vẽ hai cửa sổ trong suốt.",
         poly([(36, 39), (48, 39), (48, 50), (35, 50), (36, 39)], "#bfe6ff"), poly([(53, 39), (65, 39), (72, 50), (53, 50), (53, 39)], "#bfe6ff")),
    step("đèn", "Vẽ đèn trước và đèn sau.", circ(88, 59, 4, "#ffe066"), rect(9, 57, 4, 6, "#ff8c42")),
])

R["bicycle"] = ("Vẽ xe đạp", ["xe đạp", "chiếc xe đạp", "bicycle"], [
    step("bánh sau", "Vẽ bánh sau tròn và trục giữa.", circ(24, 66, 20, "#3d3d4e"), circ(24, 66, 16, WHITE), circ(24, 66, 3, "#cfd8dc"), line((24, 50), (24, 82)), line((8, 66), (40, 66))),
    step("khung", "Vẽ khung xe hình tam giác.",
         line((24, 66), (46, 68)), line((46, 68), (40, 40)), line((40, 40), (24, 66)), line((40, 41), (66, 42)), line((46, 68), (66, 42))),
    step("càng", "Vẽ càng trước và tay lái.", line((66, 42), (76, 66)), line((66, 42), (63, 31)), curve([(56, 30), (60, 28), (66, 28), (70, 31)])),
    step("bánh trước", "Vẽ bánh trước và trục giữa.", circ(76, 66, 20, "#3d3d4e"), circ(76, 66, 16, WHITE), circ(76, 66, 3, "#cfd8dc"), line((76, 50), (76, 82)), line((60, 66), (92, 66))),
    step("yên", "Vẽ cọc và yên xe.", line((40, 40), (40, 33)), oval(40, 31, 8, 3, "#5a3d2b")),
    step("bàn đạp", "Vẽ đĩa xích và bàn đạp.", circ(46, 68, 6, "#ffd166"), line((46, 68), (40, 79)), rect(34, 79, 9, 3, "#5a3d2b")),
])

R["boat"] = ("Vẽ chiếc thuyền", ["thuyền", "thuyền buồm", "chiếc thuyền", "boat"], [
    step("thân thuyền", "Vẽ thân thuyền rộng có sọc.", poly([(10, 66), (90, 66), (78, 86), (22, 86), (10, 66)], "#d9534f"), line((14, 72), (86, 72))),
    step("cột buồm", "Vẽ cột buồm thẳng đứng.", line((50, 66), (50, 10))),
    step("buồm to", "Vẽ cánh buồm to căng gió.", tri([(52, 16), (52, 60), (86, 60)], "#fff7e6"), line((52, 38), (69, 60))),
    step("buồm nhỏ", "Vẽ cánh buồm nhỏ.", tri([(48, 24), (48, 56), (22, 56)], "#ffb703")),
    step("cờ", "Vẽ lá cờ trên đỉnh.", poly([(50, 10), (66, 14), (50, 19)], "#e63946")),
    step("sóng", "Vẽ sóng nước phía dưới.",
         curve([(5, 82), (10, 75), (18, 75), (26, 82), (34, 89), (42, 89), (50, 82), (58, 75), (66, 75), (74, 82), (82, 89), (90, 89), (95, 82),
                (95, 86), (95, 90), (95, 94), (70, 94), (30, 94), (5, 94), (5, 90), (5, 86), (5, 82)], "#7ec8f0")),
])

R["train"] = ("Vẽ tàu hỏa", ["tàu hỏa", "tàu", "đầu tàu", "train"], [
    step("đầu tàu", "Vẽ đầu tàu, buồng lái và khung xe.", rect(8, 48, 50, 24, "#e63946"), rect(58, 34, 32, 38, "#e63946"), rect(8, 72, 82, 6, "#3d3d4e")),
    step("mái", "Vẽ mái che buồng lái.", rect(54, 28, 40, 7, "#2b2d42")),
    step("cửa sổ", "Vẽ cửa sổ vuông.", rect(66, 40, 16, 14, "#bfe6ff")),
    step("ống khói", "Vẽ ống khói loe miệng.", poly([(18, 48), (20, 31), (16, 26), (34, 26), (30, 31), (32, 48)], "#3d3d4e")),
    step("bánh xe", "Vẽ ba bánh xe.", circ(22, 82, 9, "#555b6e"), circ(48, 82, 9, "#555b6e"), circ(76, 82, 9, "#555b6e")),
    step("trục", "Vẽ trục giữa mỗi bánh.", circ(22, 82, 3, "#dddddd"), circ(48, 82, 3, "#dddddd"), circ(76, 82, 3, "#dddddd"), line((22, 82), (76, 82))),
])

R["airplane"] = ("Vẽ máy bay", ["máy bay", "phi cơ", "airplane"], [
    step("thân", "Vẽ thân máy bay dài như quả trứng.", oval(50, 50, 40, 10, "#e8f1ff"), line((12, 54), (88, 54))),
    step("cánh", "Vẽ cánh lớn phía dưới.", poly([(42, 57), (26, 90), (40, 90), (62, 58)], "#4aa3df")),
    step("cánh xa", "Vẽ cánh xa phía trên.", poly([(44, 44), (36, 16), (48, 16), (62, 43)], "#3b82c4")),
    step("đuôi", "Vẽ đuôi đứng phía sau.", poly([(14, 44), (6, 24), (18, 24), (26, 41)], "#ef476f")),
    step("cánh đuôi", "Vẽ cánh đuôi nhỏ.", poly([(16, 55), (8, 64), (18, 64), (28, 56)], "#4aa3df")),
    step("cửa sổ", "Vẽ các cửa sổ tròn.", circ(36, 49, 3, "#bfe6ff"), circ(46, 49, 3, "#bfe6ff"), circ(56, 49, 3, "#bfe6ff"), circ(66, 49, 3, "#bfe6ff")),
    step("buồng lái", "Vẽ kính buồng lái ở mũi.", poly([(76, 44), (86, 46), (89, 50), (76, 50), (76, 44)], "#bfe6ff")),
])

# ----------------------------------------------------------------------------- professions
R["doctor"] = ("Vẽ bác sĩ", ["bác sĩ", "doctor"], [
    step("áo choàng", "Vẽ áo choàng trắng rộng.", person_coat("#f4f9ff"), line((50, 70), (50, 96))),
    step("đầu", "Vẽ cổ và đầu tròn.", *head()),
    step("tóc", "Vẽ tóc ngắn phủ trên đầu.", curve([(31, 42), (30, 27), (40, 19), (50, 19), (60, 19), (70, 27), (69, 42), (62, 33), (50, 29), (38, 33), (31, 42)][:10], "#5a3d2b")),
    step("mắt", "Vẽ hai mắt và miệng cười.", *face(50, 45)),
    step("cổ áo", "Vẽ cổ áo chữ V và áo trong.", tri([(44, 62), (56, 62), (50, 78)], "#8ecae6"), tri([(36, 62), (49, 80), (49, 62)], "#ffffff"), tri([(64, 62), (51, 80), (51, 62)], "#ffffff")),
    step("ống nghe", "Vẽ ống nghe đeo quanh cổ.", curve([(38, 64), (34, 82), (52, 90), (58, 80)]), circ(58, 83, 4, "#cfd8dc")),
    step("túi áo", "Vẽ túi áo có cây bút.", rect(66, 78, 14, 12, "#e4eefa"), line((72, 76), (72, 83))),
])

R["teacher"] = ("Vẽ giáo viên", ["giáo viên", "cô giáo", "teacher"], [
    step("áo", "Vẽ áo len rộng ở phía dưới.", person_coat("#6aa84f"), line((50, 70), (50, 96))),
    step("đầu", "Vẽ cổ và đầu tròn.", *head()),
    step("tóc", "Vẽ tóc có búi cao.", curve([(31, 42), (30, 27), (40, 19), (50, 19), (60, 19), (70, 27), (69, 42), (62, 33), (50, 29), (38, 33), (31, 42)][:10], "#6b4423"), circ(50, 14, 7, "#6b4423")),
    step("mắt", "Vẽ kính, hai mắt và miệng cười.", *face(50, 45, glasses=True)),
    step("cổ áo", "Vẽ cổ áo tròn.", curve([(38, 62), (40, 72), (60, 72), (62, 62)], "#9bd17f")),
    step("sách", "Vẽ quyển sách mở trước ngực.",
         poly([(26, 78), (50, 73), (74, 78), (74, 94), (50, 95), (26, 94), (26, 78)], "#e76f51"),
         poly([(29, 79), (49, 76), (49, 92), (29, 91), (29, 79)], WHITE), poly([(71, 79), (51, 76), (51, 92), (71, 91), (71, 79)], WHITE)),
])

R["chef"] = ("Vẽ đầu bếp", ["đầu bếp", "bếp trưởng", "chef"], [
    step("áo", "Vẽ áo bếp trắng rộng.", person_coat("#ffffff"), line((50, 70), (50, 96))),
    step("đầu", "Vẽ cổ và đầu tròn.", *head(50, 44)),
    step("mũ", "Vẽ mũ bếp cao có nếp.", rect(32, 24, 36, 9, WHITE), oval(50, 14, 20, 9, WHITE), circ(34, 17, 8, WHITE), circ(66, 17, 8, WHITE)),
    step("mắt", "Vẽ hai mắt và miệng cười.", *face(50, 47)),
    step("khăn quàng", "Vẽ khăn quàng cổ màu đỏ.", tri([(38, 63), (62, 63), (50, 80)], "#e63946")),
    step("cúc áo", "Vẽ hàng cúc áo ở giữa.", circ(44, 84, 2.8, "#d9d9d9"), circ(44, 91, 2.8, "#d9d9d9"), circ(56, 87, 2.8, "#d9d9d9")),
    step("muôi", "Vẽ tay cầm chiếc muôi.", circ(86, 86, 5, SKIN), line((86, 86), (90, 58)), oval(90, 52, 5, 4.5, "#b0b7c3")),
])

R["firefighter"] = ("Vẽ lính cứu hỏa", ["lính cứu hỏa", "cứu hỏa", "firefighter"], [
    step("áo", "Vẽ áo bảo hộ vàng rộng.", person_coat("#f2b705", 18, 78)),
    step("đầu", "Vẽ cổ và đầu tròn.", *head(48, 43)),
    step("mũ bảo hộ", "Vẽ mũ bảo hộ đỏ có vành.", curve([(28, 34), (28, 22), (36, 10), (48, 9), (60, 10), (68, 22), (68, 34)], "#d62828"), rect(24, 32, 48, 8, "#d62828"), circ(48, 22, 4.5, "#ffd166")),
    step("mắt", "Vẽ hai mắt và miệng cười.", *face(48, 47)),
    step("vạch phản quang", "Vẽ hai vạch phản quang bạc.", rect(20, 78, 58, 5, "#e8ecef"), rect(19, 88, 60, 5, "#e8ecef")),
    step("vòi nước", "Vẽ vòi nước cầm trên tay.", circ(78, 74, 5, SKIN), poly([(78, 74), (86, 63), (93, 68), (85, 80)], "#5d6d7e")),
    step("tia nước", "Vẽ ba tia nước phun ra.",
         curve([(88, 64), (86, 52), (88, 40), (90, 26), (94, 38), (94, 52), (88, 64)], "#4cc9f0"),
         curve([(87, 64), (80, 54), (76, 44), (76, 32), (82, 42), (88, 54), (87, 64)], "#4cc9f0"),
         curve([(90, 64), (93, 58), (96, 54), (96, 62), (94, 66), (92, 66), (90, 64)], "#4cc9f0")),
])

R["police"] = ("Vẽ công an", ["công an", "cảnh sát", "police"], [
    step("áo", "Vẽ áo đồng phục rộng.", person_coat("#26408b")),
    step("đầu", "Vẽ cổ và đầu tròn.", *head(50, 44)),
    step("mũ", "Vẽ mũ có vành che trước.", poly([(31, 30), (32, 14), (68, 14), (69, 30), (31, 30)], "#26408b"), rect(30, 28, 40, 7, "#111827"), poly([(34, 36), (66, 36), (72, 42), (28, 42), (34, 36)], "#111827")),
    step("mắt", "Vẽ hai mắt và miệng cười.", *face(50, 49)),
    step("huy hiệu", "Vẽ huy hiệu vàng trên mũ.", circ(50, 21, 4.5, "#ffd166")),
    step("cà vạt", "Vẽ cà vạt giữa cổ áo.", tri([(44, 63), (56, 63), (50, 70)], "#ffffff"), poly([(47, 66), (53, 66), (55, 84), (50, 90), (45, 84), (47, 66)], "#111827")),
    step("túi áo", "Vẽ hai túi áo hai bên.", rect(22, 78, 14, 12, "#1d3470"), rect(64, 78, 14, 12, "#1d3470")),
])


def main() -> None:
    bad = False
    for subject, (title, aliases, steps) in R.items():
        old = json.loads((OUT / f"vi.{subject}.simple.json").read_text(encoding="utf-8"))
        assert [x["part"] for x in old["steps"]] == [x["part"] for x in steps], subject  # same parts as the guide pack
        raw = {"schema_version": "sketch2life.drawing-recipe.v1", "subject_id": subject, "level": "simple", "title_vi": old["title_vi"], "aliases": old["aliases"], "steps": steps}
        try:
            broken = check_recipe(parse_recipe(raw))
        except Exception as error:  # noqa: BLE001
            broken = [str(error)]
        if broken:
            bad = True
            print(subject, broken)
            continue
        if "--check" not in sys.argv:
            (OUT / f"vi.{subject}.simple.json").write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(subject, "ok", sum(len(s["strokes"]) for s in steps), "strokes")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
