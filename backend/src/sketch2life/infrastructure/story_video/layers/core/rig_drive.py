"""What every class reader of the fixed joints shares: joints in pixels of the picture shown (and
which way round it is shown), and how hard the subject goes, from how far it has come."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

import numpy as np
from PIL import Image

_SCALE: Final = 1000.0
_NEAR: Final = 0.03
_SAME: Final = 12.0  # the most two thumbnails of one drawing differ (grey levels, mean)
_SHAPE: Final = 0.08  # the most the shape of the ink box may differ from the still's


def is_point(value: Any) -> bool:
    return (
        isinstance(value, list | tuple) and len(value) == 2
        and all(isinstance(n, int | float) for n in value)
    )


def has(kept: Mapping[str, Any] | None, names: tuple[str, ...], kind: str) -> bool:
    """Whether a stored rig (``class``, ``joints``) is of class ``kind`` and names every one of
    ``names``."""

    if not kept or kept.get("class") != kind:
        return False
    joints = kept.get("joints")
    return isinstance(joints, Mapping) and all(is_point(joints.get(name)) for name in names)


def laid(kept: Mapping[str, Any], picture: Image.Image) -> Placed | None:
    """The joints of a stored rig on ``picture`` (see ``placed``)."""

    joints = kept.get("joints")
    if not isinstance(joints, Mapping):
        return None
    return placed(joints, picture, kept.get("still"))


def _hits(solid: np.ndarray, points: list[tuple[float, float]]) -> int:
    height, width = solid.shape
    reach = max(2, round(_NEAR * max(width, height)))
    count = 0
    for x, y in points:
        if not (0 <= x < width and 0 <= y < height):
            continue
        window = solid[max(0, int(y) - reach):int(y) + reach + 1,
                       max(0, int(x) - reach):int(x) + reach + 1]
        count += bool(window.any())
    return count


@dataclass(frozen=True)
class Placed:
    """The joints of a rig laid on the picture as it is shown, in its pixels."""

    points: dict[str, tuple[float, float]]
    mirrored: bool
    size: tuple[int, int]

    def __getitem__(self, name: str) -> tuple[float, float]:
        return self.points[name]

    def get(self, name: str) -> tuple[float, float] | None:
        return self.points.get(name)


def ink_of(picture: Image.Image) -> np.ndarray:
    """Where the drawing is: its opaque pixels, or on a white page its marks."""

    pixels = np.asarray(picture.convert("RGBA"))
    solid = pixels[..., 3] > 40
    if solid.mean() > 0.97:
        solid = solid & (pixels[..., :3].min(axis=2) < 235)
    return solid


_GRID: Final = 96  # cells along the long side of a stored silhouette
_MATCH: Final = 0.82  # the least overlap of the widened marks in the picture's frame: one
# drawing with itself agrees by 0.86 or more, two drawings by 0.78 or less


def marks(picture: Image.Image) -> np.ndarray:
    """The drawn marks, on a white page: dark or coloured strokes. Blank paper, its grey shade
    on a photographed page and a see-through ground are not marks."""

    page = Image.new("RGBA", picture.size, (255, 255, 255, 255))
    page.alpha_composite(picture.convert("RGBA"))
    pixels = np.asarray(page.convert("RGB")).astype(np.int16)
    darkest, brightest = pixels.min(axis=2), pixels.max(axis=2)
    marked: np.ndarray = ((brightest - darkest > 40) & (darkest < 225)) | (brightest < 150)
    return marked


def _coarse(solid: np.ndarray, cell: float) -> np.ndarray:
    height, width = solid.shape
    size = (max(1, round(width / cell)), max(1, round(height / cell)))
    grey = Image.fromarray(solid.astype(np.uint8) * 255).resize(size, Image.Resampling.BOX)
    return np.asarray(grey) > 64


def silhouette(picture: Image.Image) -> dict[str, Any]:
    """The marks of a still, coarse, as kept beside its rig (``still.mask``)."""

    solid = marks(picture)
    grid = _coarse(solid, max(picture.size) / _GRID)
    return {"w": int(grid.shape[1]), "h": int(grid.shape[0]),
            "bits": np.packbits(grid.ravel()).tobytes().hex()}


def _widened(grid: np.ndarray) -> np.ndarray:
    """Each mark grown by one cell, so a stroke a cell off still meets itself."""

    padded = np.pad(grid, 1)
    rows, columns = grid.shape
    grown: np.ndarray = np.max(
        [padded[i:i + rows, j:j + columns] for i in range(3) for j in range(3)], axis=0)
    return grown


def _unpacked(mask: Mapping[str, Any]) -> np.ndarray | None:
    try:
        width, height = int(mask["w"]), int(mask["h"])
        bits = np.unpackbits(np.frombuffer(bytes.fromhex(str(mask["bits"])), dtype=np.uint8))
    except (KeyError, TypeError, ValueError):
        return None
    if width < 2 or height < 2 or bits.size < width * height:
        return None
    return bits[: width * height].reshape(height, width).astype(bool)


def _correlated(picture: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """``out[i, j]`` sums ``picture[y + i - kh + 1, x + j - kw + 1] * kernel[y, x]``: every
    overlap of the two."""

    shape = (picture.shape[0] + kernel.shape[0] - 1, picture.shape[1] + kernel.shape[1] - 1)
    product = np.fft.rfft2(picture, shape) * np.fft.rfft2(kernel[::-1, ::-1], shape)
    return np.rint(np.fft.irfft2(product, shape))


@dataclass(frozen=True)
class Registered:
    """Where the still lies on the picture: picture px = ``offset`` + ``scale`` * still px, after
    turning the still round when ``mirrored``; ``overlap`` is how well the marks agree (0-1)."""

    scale: float
    offset: tuple[float, float]
    mirrored: bool
    overlap: float


def register(still: Mapping[str, Any] | None, picture: Image.Image) -> Registered | None:
    """The still laid on ``picture`` by its kept silhouette: the same drawing shown at another
    size, cropped, with another margin or turned round. ``None`` without a silhouette or when no
    placing makes the marks agree (another drawing)."""

    mask = None if not still else still.get("mask")
    size = None if not still else still.get("size")
    grid = None if not isinstance(mask, Mapping) else _unpacked(mask)
    if grid is None or not (isinstance(size, list) and len(size) == 2):
        return None
    solid = marks(picture)
    if not solid.any() or not grid.any():
        return None
    cell = max(picture.size) / _GRID  # picture px per cell
    shown = _widened(_coarse(solid, cell)).astype(np.float64)
    frame = np.ones_like(shown)
    kept_cell = float(size[0]) / grid.shape[1]  # still px per kept cell
    rows, columns = np.nonzero(solid)
    k_rows, k_columns = np.nonzero(grid)
    kept_wide = (k_columns.max() - k_columns.min() + 1) * kept_cell
    wide = (columns.max() - columns.min() + 1) / kept_wide
    tall = (rows.max() - rows.min() + 1) / ((k_rows.max() - k_rows.min() + 1) * kept_cell)
    first = max(wide, tall)  # a crop shortens one side only
    best: Registered | None = None

    def tried(scale: float) -> None:
        nonlocal best
        across = kept_cell * scale / cell  # picture cells per kept cell
        target = (max(1, round(grid.shape[1] * across)), max(1, round(grid.shape[0] * across)))
        if target[0] > 3 * shown.shape[1] or target[1] > 3 * shown.shape[0]:
            return
        laid_out = _widened(np.asarray(Image.fromarray(grid.astype(np.uint8) * 255).resize(
            target, Image.Resampling.BILINEAR)) > 127)
        for mirrored in (False, True):
            kernel = (laid_out[:, ::-1] if mirrored else laid_out).astype(np.float64)
            both = _correlated(shown, kernel)
            inside = _correlated(frame, kernel)
            union = inside + shown.sum() - both
            score = np.where(union > 0, both / np.maximum(union, 1), 0.0)
            at = np.unravel_index(int(np.argmax(score)), score.shape)
            if best is not None and score[at] <= best.overlap:
                continue
            dy, dx = at[0] - kernel.shape[0] + 1, at[1] - kernel.shape[1] + 1
            # Cells to picture px: the kernel's cell (0, 0) begins at the still's (0, 0) corner.
            fitted = target[0] * cell / (grid.shape[1] * kept_cell)
            best = Registered(fitted, (dx * cell, dy * cell), mirrored, float(score[at]))

    for scale in first * np.geomspace(0.85, 1.2, 15):
        tried(float(scale))
    if best is not None:  # then finer steps about the best one, past the coarse ones' gaps
        for scale in best.scale * np.geomspace(0.975, 1.025, 9):
            tried(float(scale))
    if best is None or best.overlap < _MATCH:
        return None
    return best


def signature(picture: Image.Image, solid: np.ndarray | None = None) -> np.ndarray | None:
    """The drawing in 16 by 16 grey levels, cropped to its ink on a white page: the same drawing
    at another size or margin gives nearly the same numbers, another drawing does not."""

    solid = ink_of(picture) if solid is None else solid
    if not solid.any():
        return None
    rows, columns = np.nonzero(solid)
    page = Image.new("RGBA", picture.size, (255, 255, 255, 255))
    page.alpha_composite(picture.convert("RGBA"))
    crop = page.crop((int(columns.min()), int(rows.min()), int(columns.max()) + 1,
                      int(rows.max()) + 1))
    return np.asarray(crop.convert("L").resize((16, 16), Image.Resampling.BOX), dtype=np.float32)


def same_drawing(still: Mapping[str, Any] | None, picture: Image.Image,
                 solid: np.ndarray | None = None) -> bool:
    """Whether ``picture`` is the drawing the rig was placed on (by the still's thumbnail; a rig
    stored without one is taken on the fit of its joints alone)."""

    thumb = None if not still else still.get("thumb")
    if not isinstance(thumb, list) or len(thumb) != 256:
        return True
    seen = signature(picture, solid)
    if seen is None:
        return False
    kept = np.asarray(thumb, dtype=np.float32).reshape(16, 16)
    return float(np.abs(seen - kept).mean()) <= _SAME


def rig_for_picture(picture: Image.Image, kinds: tuple[str, ...],
                    library: Any = None) -> dict[str, Any] | None:
    """The stored rig of one of ``kinds`` placed on this very drawing, found by its thumbnail
    (for a picture whose subject is not named)."""

    import json

    from sketch2life.infrastructure.story_video.layers.core.picture_library import LIBRARY

    seen = signature(picture)
    if seen is None:
        return None
    best: tuple[float, dict[str, Any]] | None = None
    for path in sorted((library or LIBRARY).glob("*/rig.json")):
        try:
            whole = json.loads(path.read_text(encoding="utf8"))
            still = whole["still"]
            if whole.get("class") not in kinds:
                continue
            joints = {n: v for n, v in whole["joints"].items() if v is not None}
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            continue
        if isinstance(still.get("mask"), Mapping):
            found = register(still, picture)
            miss = None if found is None else 1.0 - found.overlap  # by its silhouette
        else:
            thumb = still.get("thumb")
            if not isinstance(thumb, list) or len(thumb) != 256:
                continue
            apart = float(np.abs(seen - np.asarray(thumb, dtype=np.float32).reshape(16, 16)).mean())
            miss = None if apart > _SAME else apart / _SAME * (1 - _MATCH)
        if miss is not None and (best is None or miss < best[0]):
            best = (miss, {**whole, "joints": joints, "subject": path.parent.name})
    return None if best is None else best[1]


def kept_rig(rig: Mapping[str, Any] | None, library: Any = None) -> dict[str, Any] | None:
    """The whole stored rig (wheels, landing gear, the still it was placed on) whose joints are
    ``rig``'s: the renderer keeps only the named joints."""

    import json

    from sketch2life.infrastructure.story_video.layers.core.picture_library import LIBRARY

    if not rig or not rig.get("class"):
        return None
    wanted = {name: value for name, value in rig.items() if is_point(value)}
    key = (str(library or LIBRARY), json.dumps(wanted, sort_keys=True))
    if key in _KEPT:
        return _KEPT[key]
    found = None
    for path in sorted((library or LIBRARY).glob("*/rig.json")):
        try:
            whole = json.loads(path.read_text(encoding="utf8"))
            joints = {n: v for n, v in whole["joints"].items() if v is not None}
        except (ValueError, KeyError, AttributeError, OSError):
            continue
        if {n: v for n, v in joints.items() if is_point(v)} == wanted:
            found = {**whole, "joints": joints, "subject": path.parent.name}
            break
    _KEPT[key] = found
    return found


_KEPT: dict[tuple[str, str], dict[str, Any] | None] = {}


def placed(
    rig: Mapping[str, Any], picture: Image.Image, still: Mapping[str, Any] | None = None,
) -> Placed | None:
    """The joints on ``picture``. The rig was placed on a still of the drawing looking left
    (``still``: its size and the box of its ink, 0-1000); the picture shown may be that drawing
    at another size, with another margin, or turned round. The rig is laid from the still's ink
    box onto the picture's; a picture whose ink box has another shape is another drawing and
    gets no rig. The way round that puts more joints on ink wins; fewer than four in five joints
    on the drawing either way: no rig."""

    width, height = picture.size
    solid = ink_of(picture)
    if not solid.any():
        return None
    if still and isinstance(still.get("mask"), Mapping):
        return _registered_points(rig, picture, still, solid)
    if not same_drawing(still, picture, solid):
        return None
    rows, columns = np.nonzero(solid)
    to = (float(columns.min()), float(rows.min()), float(columns.max() + 1), float(rows.max() + 1))
    box = (0.0, 0.0, _SCALE, _SCALE)
    if still and isinstance(still.get("box"), list) and len(still["box"]) == 4:
        box = tuple(float(v) for v in still["box"])  # type: ignore[assignment]
        size = still.get("size")
        if isinstance(size, list) and len(size) == 2:
            drawn = (box[2] - box[0]) * size[0] / max((box[3] - box[1]) * size[1], 1e-6)
            shown = (to[2] - to[0]) / max(to[3] - to[1], 1e-6)
            if abs(drawn / max(shown, 1e-6) - 1) > _SHAPE:
                return None

    def onto(value: Any) -> tuple[float, float]:
        x = to[0] + (float(value[0]) - box[0]) / max(box[2] - box[0], 1e-6) * (to[2] - to[0])
        y = to[1] + (float(value[1]) - box[1]) / max(box[3] - box[1], 1e-6) * (to[3] - to[1])
        return x, y

    flat = {name: onto(value) for name, value in rig.items() if is_point(value)}
    if not flat:
        return None
    as_drawn = _hits(solid, list(flat.values()))
    turned = {name: (to[0] + to[2] - x, y) for name, (x, y) in flat.items()}
    round_hits = _hits(solid, list(turned.values()))
    mirrored = round_hits > as_drawn
    best = max(as_drawn, round_hits)
    if best < 0.8 * len(flat):
        return None
    return Placed(turned if mirrored else flat, mirrored, (width, height))


_REDRAWN: Final = 0.06  # how far (share of the picture) a laid joint may be moved onto ink


def _still_ink_box(still: Mapping[str, Any]) -> tuple[float, float, float, float] | None:
    """The box of the still's marks in still pixels (from its kept silhouette)."""

    grid = _unpacked(still["mask"])
    size = still.get("size")
    if grid is None or not (isinstance(size, list) and len(size) == 2):
        return None
    rows, columns = np.nonzero(grid)
    if rows.size == 0:
        return None
    cell = float(size[0]) / grid.shape[1]
    return (float(columns.min()) * cell, float(rows.min()) * cell,
            float(columns.max() + 1) * cell, float(rows.max() + 1) * cell)


def boxed_points(
    rig: Mapping[str, Any], picture: Image.Image, still: Mapping[str, Any], solid: np.ndarray,
) -> Placed | None:
    """The joints of a stored rig laid on a REDRAWN picture of the same subject (a clean sheet
    figure: the same animal in the same pose, but not the same strokes, so its silhouette does
    not register). The still's ink box is stretched onto the picture's, each joint is moved
    onto the nearest ink and each foot onto the ground ink under it. The way round that puts
    more joints on ink wins; four in five on ink either way, else no rig (the caller's
    ``sane`` then checks the body it makes)."""

    frame = _still_ink_box(still)
    rows, columns = np.nonzero(solid)
    if frame is None or rows.size == 0:
        return None
    size = still["size"]
    to = (float(columns.min()), float(rows.min()), float(columns.max() + 1), float(rows.max() + 1))
    reach = max(2, round(_REDRAWN * max(picture.size)))

    def lay(mirrored: bool) -> dict[str, tuple[float, float]]:
        laid_out: dict[str, tuple[float, float]] = {}
        for name, value in rig.items():
            if not is_point(value):
                continue
            x = float(value[0]) / _SCALE * float(size[0])
            y = float(value[1]) / _SCALE * float(size[1])
            u = (x - frame[0]) / max(frame[2] - frame[0], 1e-6)
            v = (y - frame[1]) / max(frame[3] - frame[1], 1e-6)
            u = 1 - u if mirrored else u
            laid_out[name] = (to[0] + u * (to[2] - to[0]), to[1] + v * (to[3] - to[1]))
        return laid_out

    def onto_ink(points: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
        height, width = solid.shape
        moved: dict[str, tuple[float, float]] = {}
        for name, (x, y) in points.items():
            cx, cy = min(max(int(x), 0), width - 1), min(max(int(y), 0), height - 1)
            top, left = max(0, cy - reach), max(0, cx - reach)
            window = solid[top:cy + reach + 1, left:cx + reach + 1]
            if "_foot_" in name and window.any():
                # A foot stands on the lowest ink in its column.
                lows = np.nonzero(window.any(axis=1))[0]
                moved[name] = (x, float(top + lows.max()))
                continue
            if window.any():
                if window[cy - top, cx - left]:
                    moved[name] = (x, y)
                    continue
                ys, xs = np.nonzero(window)
                at = int(np.argmin((ys + top - cy) ** 2 + (xs + left - cx) ** 2))
                moved[name] = (float(xs[at] + left), float(ys[at] + top))
            else:
                moved[name] = (x, y)
        return moved

    best: tuple[int, bool, dict[str, tuple[float, float]]] | None = None
    for mirrored in (False, True):
        points = onto_ink(lay(mirrored))
        hits = _hits(solid, list(points.values()))
        if best is None or hits > best[0]:
            best = (hits, mirrored, points)
    if best is None or not best[2] or best[0] < 0.8 * len(best[2]):
        return None
    return Placed(best[2], best[1], picture.size)


def _registered_points(
    rig: Mapping[str, Any], picture: Image.Image, still: Mapping[str, Any], solid: np.ndarray,
) -> Placed | None:
    """The joints laid by the still's silhouette (see ``register``)."""

    found = register(still, picture)
    if found is None:
        return boxed_points(rig, picture, still, solid)
    still_width, still_height = (float(v) for v in still["size"])
    kept_width = still_width  # the silhouette spans the whole still

    def onto(value: Any) -> tuple[float, float]:
        x = float(value[0]) / _SCALE * still_width
        y = float(value[1]) / _SCALE * still_height
        if found.mirrored:
            x = kept_width - x
        return found.offset[0] + found.scale * x, found.offset[1] + found.scale * y

    points = {name: onto(value) for name, value in rig.items() if is_point(value)}
    if not points or _hits(solid | marks(picture), list(points.values())) < 0.8 * len(points):
        return None
    return Placed(points, found.mirrored, picture.size)


def sane(
    at: Placed, picture: Image.Image, chains: tuple[tuple[str, ...], ...],
    above: tuple[tuple[str, str], ...] = (), floor_share: float = 0.15,
) -> bool:
    """Whether the laid joints make a body that can stand: down every limb (``chains``, top joint
    first) each joint lies lower than the last, a middle joint lies near the middle, the last one
    stands on the drawing's lowest ink (within ``floor_share`` of its height), and each pair of
    ``above`` has its first joint higher. A rig that fails is never trusted."""

    solid = ink_of(picture)
    rows = np.nonzero(solid.any(axis=1))[0]
    if rows.size == 0:
        return False
    top, bottom = float(rows.min()), float(rows.max())
    tall = max(bottom - top, 1.0)
    for chain in chains:
        points = [at.get(name) for name in chain]
        if any(point is None for point in points):
            if points[0] is not None and points[-1] is None:
                return False  # a limb that starts and never reaches the ground
            continue
        ys = [point[1] for point in points if point is not None]
        if any(lower <= upper + 0.01 * tall for upper, lower in zip(ys, ys[1:], strict=False)):
            return False
        if len(ys) == 3 and abs(ys[1] - (ys[0] + ys[2]) / 2) > 0.35 * (ys[2] - ys[0]):
            return False
        if ys[-1] < bottom - floor_share * tall:
            return False  # the foot is not on the ground
    for upper, lower in above:
        high, low = at.get(upper), at.get(lower)
        if high is not None and low is not None and high[1] >= low[1]:
            return False
    return True


def smooth(value: float) -> float:
    value = min(max(value, 0.0), 1.0)
    return value * value * (3 - 2 * value)


@dataclass
class Pace:
    """How hard the subject goes now (0 standing, 1 full pace), eased so it never snaps, and the
    distance it has come, from which a cycle's phase is read so the feet do not slide."""

    full_speed: float  # pixels a second at which the cycle is at full stride
    ease_seconds: float = 0.25
    amount: float = 0.0
    _last: tuple[float, float] | None = field(default=None, repr=False)

    def step(self, seconds: float, distance: float) -> float:
        last = self._last
        self._last = (seconds, distance)
        if last is None or not 0 < seconds - last[0] < 0.5:
            wanted = self.amount
            if last is None:
                return self.amount
        else:
            speed = abs(distance - last[1]) / (seconds - last[0])
            wanted = min(speed / max(self.full_speed, 1e-6), 1.0)
        gap = 0.04 if last is None else max(0.0, min(seconds - last[0], 0.5))
        share = 1 - math.exp(-gap / self.ease_seconds)
        self.amount += (wanted - self.amount) * share
        return self.amount


def phase_of(distance: float, cycle_length: float) -> float:
    """Radians through a cycle after ``distance`` pixels, one cycle every ``cycle_length``."""

    return 2 * math.pi * abs(distance) / max(cycle_length, 1.0)
