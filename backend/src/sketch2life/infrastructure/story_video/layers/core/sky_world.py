"""The air a plane flies through: far land, a bank of clouds behind it and one before it, each
going by at its own pace, on the clock of the whole story, so that nothing jumps at a cut."""

from __future__ import annotations

from functools import lru_cache
from typing import Final

import numpy as np
from PIL import Image, ImageOps

from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary

# Pixels a second at a height of 720, as the camera flies beside the plane.
_LAND_PACE: Final = 11.0
_BANK_PACE: Final = 62.0
_NEAR_PACE: Final = 210.0
_LAND_AT: Final = 14.0  # the second at which the far land stands as it is painted
_LAND_WIDE: Final = 1.18  # it is laid out wider than the frame, for the way it goes
_BANK_TOP: Final = 0.60  # of the height: how high the farther bank reaches
_NEAR_TOP: Final = 0.84
_NEAR_BIG: Final = 1.5
# The bank from its valley to a dip between two puffs, then from its start to the valley: the two
# ends of that stand equally high, so laid end to end it goes on (shares of its width).
_VALLEY: Final = 0.398
_DIP: Final = 0.698
_JOIN: Final = 0.03
_CLOUD_WIDE: Final = 0.42  # of the frame's width: the cloud the story flies through
_FADE: Final = 0.16  # of the height, over which the ground left below goes over into the sky


class SkyWorld:
    """``land`` painted, ``bank`` the cut-out of its nearest clouds, ``cloud`` a single one."""

    def __init__(
        self, size: tuple[int, int], land: Image.Image, bank: Image.Image | None,
        cloud: Image.Image | None, *, to_right: bool,
    ) -> None:
        self.size = size
        self.way = 1 if to_right else -1
        wide, tall = size
        self.scale = tall / 720
        big = ImageOps.fit(
            land.convert("RGB"), (round(wide * _LAND_WIDE), round(tall * _LAND_WIDE)),
            Image.Resampling.LANCZOS,
        )
        # What is cut off is the empty blue on top, not the clouds at the foot.
        drop = round(0.3 * (big.height - tall))
        rows = np.asarray(big.crop((0, drop, big.width, drop + tall)))
        # Its own mirror image on both sides: it goes on there without a join.
        self.land = np.concatenate([rows[:, ::-1], rows, rows[:, ::-1]], axis=1)
        self.bank = None if bank is None else _strip(bank, wide, tall, _BANK_TOP, 1.0)
        self.near = None if bank is None else _strip(bank, wide, tall, _NEAR_TOP, _NEAR_BIG)
        self.cloud = None
        if cloud is not None:
            cut = cloud.crop(cloud.getchannel("A").getbbox() or (0, 0, *cloud.size))
            across = round(_CLOUD_WIDE * wide)
            self.cloud = cut.resize((across, round(cut.height * across / cut.width)),
                                    Image.Resampling.LANCZOS)

    def behind(self, seconds: float) -> Image.Image:
        """The far land and the bank behind the plane (a new image each time)."""

        wide, tall = self.size
        room = self.land.shape[1] - wide - 2
        start = room / 2 - self.way * _LAND_PACE * self.scale * (seconds - _LAND_AT)
        start = min(max(start, 0.0), float(room))
        whole, part = int(start), round((start - int(start)) * 256)
        here = self.land[:, whole:whole + wide].astype(np.uint16)
        there = self.land[:, whole + 1:whole + 1 + wide].astype(np.uint16)
        mixed = ((here * (256 - part) + there * part) >> 8).astype(np.uint8)
        picture = Image.fromarray(mixed, "RGB")
        if self.bank is not None:
            self._lay(picture, self.bank, _BANK_PACE * seconds, 1.0)
        return picture

    def before(self, picture: Image.Image, seconds: float, strength: float = 1.0) -> None:
        """The tops of the clouds just below the camera, which go by fastest."""

        if self.near is not None and strength > 0.0:
            self._lay(picture, self.near, _NEAR_PACE * seconds, strength)

    def _lay(self, picture: Image.Image, strip: Image.Image, gone: float, strength: float) -> None:
        """``strip`` rises from below the frame as ``strength`` grows."""

        wide, tall = self.size
        ahead = round(self.way * gone * self.scale) % strip.width
        top = tall - round(strip.height * min(strength, 1.0))
        for left in range(ahead - strip.width, wide, strip.width):
            picture.paste(strip, (left, top), strip)

    def through(
        self, picture: Image.Image, share: float, plane: tuple[float, float],
    ) -> None:
        """The one cloud the words name: it comes from ahead of the plane, passes over the
        lower half of it at ``share`` .5 and is left behind."""

        if self.cloud is None or not 0.0 < share < 1.0:
            return
        wide = self.size[0]
        reach = max(plane[0], wide - plane[0]) + 0.55 * self.cloud.width
        middle = plane[0] + self.way * (2 * share - 1) * reach
        picture.paste(self.cloud, (round(middle - self.cloud.width / 2), round(plane[1])),
                      self.cloud)

    def left_below(self, ground: Image.Image, seconds: float, high: float) -> Image.Image:
        """The place on the ground sinks out of the picture as the plane gets ``high`` (0..1),
        and the open sky comes from above it."""

        wide, tall = self.size
        top = round(high * tall)
        if top <= 0:
            return ground
        fade = _FADE * tall * min(high / 0.2, 1.0)  # its own sky thins out towards its top
        ramp = np.clip((np.arange(tall) - top) / max(fade, 1.0), 0.0, 1.0)
        edge = np.repeat((255 * ramp * ramp * (3 - 2 * ramp)).astype(np.uint8)[:, None], wide, 1)
        sunk = Image.new("RGB", self.size)
        sunk.paste(ground.convert("RGB"), (0, top))
        picture = self.behind(seconds)
        picture.paste(sunk, (0, 0), Image.fromarray(edge, "L"))
        return picture


def _strip(bank: Image.Image, wide: int, tall: int, top: float, big: float) -> Image.Image:
    """``bank`` turned round at a dip in its outline, so that laid end to end it goes on without
    a join. Its highest puff reaches up to ``top`` of the height."""

    piece = bank.resize(
        (round(wide * big), round(bank.height * wide * big / bank.width)),
        Image.Resampling.LANCZOS,
    )
    valley, dip = round(_VALLEY * piece.width), round(_DIP * piece.width)
    join = round(_JOIN * piece.width)
    first = piece.crop((valley, 0, dip, piece.height))
    then = piece.crop((0, 0, valley, piece.height))
    strip = Image.new("RGBA", (first.width + then.width - join, piece.height))
    strip.paste(first, (0, 0))
    ramp = Image.linear_gradient("L").rotate(90).resize((join, piece.height))
    under = first.crop((first.width - join, 0, first.width, piece.height))
    strip.paste(Image.composite(then.crop((0, 0, join, piece.height)), under, ramp),
                (first.width - join, 0))
    strip.paste(then.crop((join, 0, then.width, piece.height)), (first.width, 0))
    box = strip.getchannel("A").getbbox() or (0, 0, *strip.size)
    low = min(box[1] + round((1 - top) * tall), strip.height)  # painted down to its last row
    return strip.crop((0, box[1], strip.width, low))


@lru_cache(maxsize=4)
def sky_world(
    subject: str | None, size: tuple[int, int], light: str, *, to_right: bool,
) -> SkyWorld | None:
    """The open sky of this subject's folder; none where the library has no picture of it."""

    library = PictureLibrary(subject=subject)
    land = library.background("sky_clouds", light)
    if land is None:
        return None
    day = light != "night"  # the bank is painted by day
    return SkyWorld(
        size, land, library.layer("layer.near", "sky_clouds") if day else None,
        library.prop("cloud") if day else None, to_right=to_right,
    )
