"""Local Vietnamese-capable fonts shared by the layer renderer and video assembler."""

from pathlib import Path
from typing import Final

from PIL import ImageFont

DEJAVU_FONT: Final = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_PATHS: Final = (
    "/usr/share/fonts/truetype/nunito/Nunito-Regular.ttf",
    "/usr/share/fonts/truetype/nunito/Nunito-Bold.ttf",
    "/usr/local/share/fonts/Nunito-Regular.ttf",
    "C:/Windows/Fonts/Nunito-Regular.ttf",
    str(Path(__file__).with_name("layers") / "core" / "fonts" / "Nunito-wght.ttf"),
    "/usr/share/fonts/truetype/baloo2/Baloo2-Regular.ttf",
    "/usr/local/share/fonts/Baloo2-Regular.ttf",
    "C:/Windows/Fonts/Baloo2-Regular.ttf",
    DEJAVU_FONT,
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
)


def story_font() -> str:
    return next((path for path in FONT_PATHS if Path(path).is_file()), DEJAVU_FONT)


def story_label_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(path, size)
    if Path(path).stem == "Nunito-wght":
        font.set_variation_by_name("Bold")
    return font
