"""Author the five profession recipes for FEAT-113 and draw them for review.

    python features/FEAT-113-montessori-voiced-drawing-guide/evidence/recipes/author_profession_recipes.py

Writes ``backend/src/sketch2life/resources/drawing_recipes/vi.<subject>.simple.json`` after every rule of
``check_recipe`` passes, and ``<subject>_steps.png`` next to this file (a local drawing of the data).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "backend" / "src"))

from sketch2life.domain.drawing_recipe import check_recipe, parse_recipe  # noqa: E402

OUT = ROOT / "backend" / "src" / "sketch2life" / "resources" / "drawing_recipes"

# Shoulders and chest: the biggest part, so it is drawn first. Neck line at y=63 touches the head (50,44 r17).
TORSO = {
    "shape": "polyline",
    "points": [[16, 96], [18, 78], [30, 69], [42, 63], [58, 63], [70, 69], [82, 78], [84, 96]],
}
HEAD = {"shape": "circle", "center": [50, 44], "radius": 17}


def dot(x: float, y: float, r: float = 1.5) -> dict:
    return {"shape": "dot", "center": [x, y], "radius": r}


def smile(cx: float, cy: float, r: float = 6) -> dict:
    return {"shape": "arc", "center": [cx, cy], "radius": r, "from_deg": 30, "to_deg": 150}


def step(part: str, instruction: str, *strokes: dict) -> dict:
    return {"part": part, "instruction_vi": instruction, "strokes": list(strokes)}


def recipe(subject: str, title: str, aliases: list[str], steps: list[dict]) -> dict:
    return {
        "schema_version": "sketch2life.drawing-recipe.v1",
        "subject_id": subject,
        "level": "simple",
        "title_vi": title,
        "aliases": aliases,
        "steps": steps,
    }


RECIPES = [
    recipe(
        "doctor",
        "Vẽ bác sĩ",
        ["bác sĩ", "bác sỹ", "thầy thuốc", "doctor"],
        [
            step("áo choàng", "Vẽ áo choàng rộng ở phía dưới.", TORSO),
            step("đầu", "Vẽ hình tròn làm đầu.", HEAD),
            step(
                "tóc",
                "Vẽ tóc ngắn phủ trên đầu.",
                {"shape": "arc", "center": [50, 44], "radius": 19.5, "from_deg": 190, "to_deg": 350},
            ),
            step("mắt", "Chấm hai mắt và vẽ miệng cười.", dot(43, 46), dot(57, 46), smile(50, 50)),
            step("cổ áo", "Vẽ cổ áo hình chữ V.", {"shape": "polyline", "points": [[41, 63], [50, 76], [59, 63]]}),
            step(
                "ống nghe",
                "Vẽ ống nghe đeo quanh cổ.",
                {
                    "shape": "curve",
                    "points": [[40, 64], [34, 78], [42, 88], [50, 87.5], [58, 88], [66, 78], [60, 64]],
                },
                {"shape": "circle", "center": [50, 90.5], "radius": 3},
            ),
            step("túi áo", "Vẽ túi áo ở bên trái.", {"shape": "rect", "corner": [22, 80], "width": 11, "height": 11}),
        ],
    ),
    recipe(
        "teacher",
        "Vẽ giáo viên",
        ["giáo viên", "cô giáo", "thầy giáo", "teacher"],
        [
            step("áo", "Vẽ áo ở phía dưới.", TORSO),
            step("đầu", "Vẽ hình tròn làm đầu.", HEAD),
            step(
                "tóc",
                "Vẽ tóc buộc cao thành búi.",
                {"shape": "arc", "center": [50, 44], "radius": 19.5, "from_deg": 190, "to_deg": 350},
                {"shape": "circle", "center": [50, 24], "radius": 6.5},
            ),
            step("mắt", "Chấm hai mắt và vẽ miệng cười.", dot(43, 46), dot(57, 46), smile(50, 50)),
            step(
                "cổ áo",
                "Vẽ cổ áo tròn.",
                {"shape": "arc", "center": [50, 63], "radius": 9, "from_deg": 0, "to_deg": 180},
            ),
            step(
                "sách",
                "Vẽ quyển sách mở trước ngực.",
                {"shape": "polyline", "points": [[27, 95], [27, 79], [50, 85], [73, 79], [73, 95], [27, 95]]},
                {"shape": "line", "from": [50, 85], "to": [50, 95]},
            ),
        ],
    ),
    recipe(
        "chef",
        "Vẽ đầu bếp",
        ["đầu bếp", "bếp trưởng", "thợ nấu ăn", "chef"],
        [
            step("áo", "Vẽ áo bếp rộng ở phía dưới.", TORSO),
            step("đầu", "Vẽ hình tròn làm đầu.", HEAD),
            step(
                "mũ",
                "Vẽ chiếc mũ bếp cao trên đầu.",
                {"shape": "rect", "corner": [38, 24], "width": 24, "height": 9},
                {
                    "shape": "curve",
                    "points": [
                        [38, 24], [28, 22], [28, 12], [34, 10],
                        [36, 5], [44, 4], [50, 7],
                        [56, 4], [64, 5], [66, 10],
                        [72, 12], [72, 22], [62, 24],
                    ],
                },
            ),
            step("mắt", "Chấm hai mắt và vẽ miệng cười.", dot(43, 46), dot(57, 46), smile(50, 50)),
            step(
                "khăn quàng",
                "Vẽ khăn quàng cổ hình tam giác.",
                {"shape": "triangle", "points": [[40, 63], [60, 63], [50, 76]]},
            ),
            step(
                "cúc áo",
                "Vẽ hàng cúc áo ở giữa.",
                {"shape": "line", "from": [50, 76], "to": [50, 95]},
                dot(44, 83, 2.2),
                dot(44, 90, 2.2),
            ),
            step(
                "muôi",
                "Vẽ chiếc muôi cầm ở tay.",
                {"shape": "line", "from": [82, 92], "to": [89, 63]},
                {"shape": "circle", "center": [89, 58], "radius": 5},
            ),
        ],
    ),
    recipe(
        "firefighter",
        "Vẽ lính cứu hỏa",
        ["lính cứu hỏa", "chú lính cứu hỏa", "cứu hỏa", "firefighter"],
        [
            step("áo", "Vẽ áo bảo hộ rộng ở phía dưới.", TORSO),
            step("đầu", "Vẽ hình tròn làm đầu.", HEAD),
            step(
                "mũ bảo hộ",
                "Vẽ mũ bảo hộ tròn trên đầu.",
                {"shape": "arc", "center": [50, 40], "radius": 19, "from_deg": 180, "to_deg": 360},
                {"shape": "line", "from": [26, 40], "to": [74, 40]},
                {"shape": "triangle", "points": [[45, 27], [55, 27], [50, 35]]},
            ),
            step("mắt", "Chấm hai mắt và vẽ miệng cười.", dot(43, 47), dot(57, 47), smile(50, 51)),
            step(
                "vạch phản quang",
                "Vẽ hai vạch phản quang trên áo.",
                {"shape": "line", "from": [20, 82], "to": [81, 82]},
                {"shape": "line", "from": [20, 89], "to": [82, 89]},
            ),
            step(
                "vòi nước",
                "Vẽ vòi nước dài cầm trên tay.",
                {"shape": "curve", "points": [[82, 88], [92, 86], [94, 70], [90, 63]]},
                {"shape": "rect", "corner": [87, 56], "width": 7, "height": 7},
            ),
            step(
                "tia nước",
                "Vẽ ba tia nước phun ra.",
                {"shape": "line", "from": [89, 55], "to": [83, 45]},
                {"shape": "line", "from": [90.5, 55], "to": [90.5, 43]},
                {"shape": "line", "from": [92, 55], "to": [95.5, 46]},
            ),
        ],
    ),
    recipe(
        "police",
        "Vẽ công an",
        ["công an", "chú công an", "cảnh sát", "police"],
        [
            step("áo", "Vẽ áo đồng phục rộng ở phía dưới.", TORSO),
            step("đầu", "Vẽ hình tròn làm đầu.", HEAD),
            step(
                "mũ",
                "Vẽ chiếc mũ có vành che trước.",
                {"shape": "rect", "corner": [30, 34], "width": 40, "height": 7},
                {"shape": "arc", "center": [50, 34], "radius": 20, "radius_y": 12, "from_deg": 180, "to_deg": 360},
                {"shape": "polyline", "points": [[33, 41], [36, 45], [64, 45], [67, 41]]},
            ),
            step("mắt", "Chấm hai mắt và vẽ miệng cười.", dot(43, 50), dot(57, 50), smile(50, 53, 5)),
            step(
                "huy hiệu",
                "Vẽ huy hiệu nhỏ trên mũ.",
                {"shape": "triangle", "points": [[46, 27], [54, 27], [50, 33]]},
            ),
            step(
                "cà vạt",
                "Vẽ cà vạt thẳng giữa cổ áo.",
                {
                    "shape": "polyline",
                    "points": [[46, 63], [54, 63], [52, 70], [55, 88], [50, 92], [45, 88], [48, 70], [46, 63]],
                },
            ),
            step(
                "túi áo",
                "Vẽ túi áo ở bên phải.",
                {"shape": "rect", "corner": [60, 76], "width": 14, "height": 12},
                {"shape": "line", "from": [60, 81], "to": [74, 81]},
            ),
        ],
    ),
]


def draw(recipe_obj, path: Path) -> None:
    parsed = parse_recipe(recipe_obj)
    tile, scale = 260, 2.5
    tiles = len(parsed.steps)
    sheet = Image.new("RGB", (tile * min(tiles, 4), tile * ((tiles + 3) // 4)), "white")
    for index in range(tiles):
        img = Image.new("RGB", (tile, tile), "white")
        pen = ImageDraw.Draw(img)
        for number, st in enumerate(parsed.steps[: index + 1]):
            colour = (56, 103, 246) if number == index else (23, 36, 62)
            for stroke in st.strokes:
                pts = [(x * scale, y * scale) for x, y in stroke.samples]
                pen.line(pts, fill=colour, width=3)
        pen.text((6, 4), f"{index + 1}. {parsed.steps[index].part}", fill=(0, 0, 0))
        sheet.paste(img, ((index % 4) * tile, (index // 4) * tile))
    sheet.save(path)


def main() -> int:
    failed = False
    for item in RECIPES:
        parsed = parse_recipe(item)
        broken = check_recipe(parsed)
        print(item["subject_id"], "OK" if not broken else broken)
        if broken:
            failed = True
            continue
        (OUT / f"vi.{item['subject_id']}.simple.json").write_text(
            json.dumps(item, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        draw(item, HERE / f"{item['subject_id']}_steps.png")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
