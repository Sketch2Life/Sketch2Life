"""The listening tube a doctor is drawn with: found by what it is, dark thin line on the coat.

Two questions are answered from the drawing itself: whether a pose has the tube in its hand, and
where the one worn round the neck hangs down from the collar. In use, the hanging piece is taken
up: the coat closes where it hung, and the tube goes on from the collar to the hand.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import numpy as np
from PIL import Image

from sketch2life.infrastructure.story_video.layers.families.person import one_armed

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.families.person.poses import Pose

_DARK: Final = 105  # of 255: the brightest channel of a dark stroke
_GREY: Final = 45  # between its channels: more is a colour, not black
_BY_HAND: Final = 0.12  # of the height: a thing in the hand is this near its tip
_THICK: Final = 0.0002  # of the height squared: less dark than this in a hand is its outline
_CHEST: Final = (0.36, 0.72)  # of the height: the rows a tube hangs in
_LONG: Final = 0.07  # of the height: a tube hangs at least this far down
_THIN: Final = 0.07  # of the height: and is no wider where it hangs
_PIECE: Final = 0.03  # of the height squared: more dark than this in one piece is cloth
_CLOTH: Final = 0.07  # of the height: as much of the coat under the tube closes the coat
_OUT: Final = 0.1  # of the height: a hand this far before the coat is seen whole


def _dark(picture: np.ndarray) -> np.ndarray:
    rgb = picture[..., :3].astype(int)
    return np.asarray((picture[..., 3] > 128) & (rgb.max(axis=-1) < _DARK)
                      & (np.ptp(rgb, axis=-1) < _GREY))


def _piece(mask: np.ndarray) -> np.ndarray:
    """The piece of ``mask`` its first dot belongs to."""

    found = np.zeros_like(mask)
    found.ravel()[int(np.argmax(mask))] = True
    while True:
        wider = one_armed._grown(found, 2) & mask
        if (wider == found).all():
            return found
        found = wider


def _hangs(piece: np.ndarray, high: int) -> tuple[int, int] | None:
    """The rows a piece of dark line hangs down in as one thin line, from where its two halves
    meet under the collar (or where it begins) to its end; ``None`` when it is no such line."""

    rows = np.flatnonzero(piece.any(axis=1))
    if len(rows) < _LONG * high or piece.sum() > _PIECE * high**2:
        return None
    fork = int(rows[-1])
    for y in rows[::-1]:
        across = np.flatnonzero(piece[y])
        if across[-1] - across[0] > _THIN * high:
            break
        fork = int(y)
    return (fork, int(rows[-1])) if rows[-1] - fork >= _LONG * high else None


def in_hand(pose: Pose) -> bool:
    """Whether the drawn hand of ``pose`` has a dark thing in it, more than its own outline."""

    if pose.arm is None or not pose.arm.any():
        return False
    picture = np.asarray(pose.picture)
    high = picture.shape[0]
    ys, xs = np.mgrid[0:high, 0:picture.shape[1]]
    near = np.hypot(xs - pose.hand[0], ys - pose.hand[1]) < _BY_HAND * high
    thick = one_armed._shrunk(_dark(picture) & pose.arm & near, 1)
    return bool(thick.sum() > _THICK * high**2)


def taken_up(pose: Pose) -> tuple[Pose, tuple[float, float]] | None:
    """``pose`` with the hanging piece of its worn tube gone from the coat, and the place at the
    collar it hung from; ``None`` when no tube is drawn hanging on it."""

    picture = np.asarray(pose.picture).copy()
    high = picture.shape[0]
    dark = _dark(picture)
    if pose.arm is not None:
        dark &= ~pose.arm
    dark[: round(_CHEST[0] * high)] = False
    dark[round(_CHEST[1] * high):] = False
    joined = one_armed._grown(dark, 2)
    best: tuple[int, int, np.ndarray] | None = None
    while joined.any():
        piece = _piece(joined)
        joined &= ~piece
        found = _hangs(piece & dark, high)
        if found is not None and (best is None or found[1] - found[0] > best[1] - best[0]):
            best = (*found, piece)
    if best is None:
        return None
    fork, _low, piece = best
    at = float(np.flatnonzero((piece & dark)[fork]).mean())
    gone = one_armed._grown(piece & _dark(picture), 3)
    gone[: fork + 1] = False
    # The front of the coat goes on up as it is just under the tube: its edge and its cloth.
    foot = int(np.flatnonzero(gone.any(axis=1))[-1]) + 1
    span = max(2, min(round(_CLOTH * high), high - foot - 1))
    for y in range(fork + 1, foot):
        columns = np.flatnonzero(gone[y])
        if not len(columns):
            continue
        turn = (foot - 1 - y) % (2 * span - 2)
        below = foot + min(turn, 2 * span - 2 - turn)
        across = np.arange(columns[0], columns[-1] + 1)
        if pose.arm is not None:
            across = across[~pose.arm[y, across]]
        picture[y, across] = picture[below, across]
    return replace(pose, picture=Image.fromarray(picture, "RGBA")), (at, float(fork))


def held_out(pose: Pose, drawn: Pose) -> bool:
    """Whether the hand of ``pose`` stands out before the body of ``drawn`` (the pose it was
    swung from). Nearer, it goes behind the coat and leaves the tube's end hanging in the air."""

    body = np.asarray(drawn.picture.getchannel("A")) > 128
    if drawn.arm is not None:
        body = body & ~drawn.arm
    high = body.shape[0]
    near = round(0.03 * high)
    row = min(max(round(pose.hand[1]), 0), high - 1)
    columns = np.flatnonzero(body[max(row - near, 0) : row + near + 1].any(axis=0))
    if not len(columns):
        return True
    ahead = -1.0 if drawn.hand[0] < drawn.legs else 1.0
    edge = float(columns[0] if ahead < 0 else columns[-1]) + pose.legs - drawn.legs
    return bool((pose.hand[0] - edge) * ahead >= _OUT * high)


__all__ = ["held_out", "in_hand", "taken_up"]
