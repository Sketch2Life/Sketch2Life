"""Cut a picture of a subject into drawing steps (FEAT-113, amendment 15).

A teacher uploads a picture (PNG or JPEG). It is cleaned into a line mask, thinned to a skeleton, split into strokes at the
junctions, grouped into 5 to 8 steps by how close the strokes lie, ordered big and central parts first, and traced into
smooth polylines in a 0-100 square: the same shape as ``resources/guide_drawings/auto_steps.json``. Deterministic, CPU only.
The result is a draft for the step editor, not a finished guide.

scipy and scikit-image are loaded when first used, so an install without them still serves everything else.
"""

from __future__ import annotations

import io
from typing import Any, Final

SIDE: Final = 768
MIN_STEPS: Final = 4
MAX_STEPS: Final = 8
MIN_STROKES: Final = 4


class LineArtError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _libs() -> tuple[Any, Any, Any, Any]:
    try:
        import numpy as np
        from scipy import ndimage as ndi
        from skimage import draw, morphology
    except ImportError as error:  # pragma: no cover - depends on the install
        raise LineArtError("GUIDE_LINE_ART_UNAVAILABLE") from error
    return np, ndi, morphology, draw


def _square(data: bytes) -> Any:
    """The picture as a SIDE x SIDE grey array, centred on white, so every subject is cut at the same scale."""

    from PIL import Image, ImageOps

    try:
        picture = Image.open(io.BytesIO(data))
        picture.load()
    except Exception as error:
        raise LineArtError("GUIDE_LINE_ART_UNREADABLE") from error
    flat = Image.new("RGB", picture.size, "white")
    flat.paste(picture.convert("RGBA"), mask=picture.convert("RGBA").split()[3])
    fitted = ImageOps.contain(flat, (SIDE, SIDE), Image.Resampling.LANCZOS)
    canvas = Image.new("L", (SIDE, SIDE), 255)
    canvas.paste(fitted.convert("L"), ((SIDE - fitted.width) // 2, (SIDE - fitted.height) // 2))
    return canvas


def flatten(data: bytes) -> bytes:
    """The upload as a PNG on a white background (a transparent corner would turn black when saved as JPEG)."""

    from PIL import Image

    try:
        picture = Image.open(io.BytesIO(data))
        picture.load()
    except Exception as error:
        raise LineArtError("GUIDE_LINE_ART_UNREADABLE") from error
    rgba = picture.convert("RGBA")
    flat = Image.new("RGB", rgba.size, "white")
    flat.paste(rgba, mask=rgba.split()[3])
    out = io.BytesIO()
    flat.save(out, "PNG")
    return out.getvalue()


def _line_mask(grey: Any) -> Any:
    np, ndi, morphology, _draw = _libs()
    g = np.asarray(grey).astype(float)
    blurred = ndi.gaussian_filter(g, 1.2)
    local = ndi.uniform_filter(blurred, 45)
    mask = (blurred < local - 22) & (blurred < 150)
    mask = morphology.remove_small_objects(mask, max_size=120)
    return ndi.binary_closing(mask, structure=morphology.disk(3))


def _strokes(mask: Any) -> tuple[Any, Any, list[int]]:
    np, ndi, morphology, draw = _libs()
    n8 = np.ones((3, 3))
    sk=morphology.skeletonize(mask)
    # bridge endpoint gaps <=16px
    nb=ndi.convolve(sk.astype(int),n8,mode="constant")-1
    ends=np.argwhere(sk&(nb==1))
    lab0,_=ndi.label(sk,structure=n8)
    used=set()
    for i,(y,x) in enumerate(ends):
        d=np.hypot(ends[:,0]-y,ends[:,1]-x); d[i]=1e9
        for j in np.argsort(d)[:3]:
            if d[j]>16: break
            if lab0[tuple(ends[j])]==lab0[y,x] and d[j]>6: continue  # same piece far apart: skip (avoid loops)
            if (min(i,j),max(i,j)) in used: break
            used.add((min(i,j),max(i,j)));rr,cc=draw.line(y,x,*ends[j]);sk[rr,cc]=True;break
    sk=morphology.skeletonize(morphology.dilation(sk,morphology.disk(1)))
    nb=ndi.convolve(sk.astype(int),n8,mode="constant")-1
    junc=sk&(nb>=3)
    jd=morphology.dilation(junc,morphology.disk(2))
    br=sk&~jd
    lab,n=ndi.label(br,structure=n8)
    # prune tiny spurs
    sz=ndi.sum(br,lab,range(1,n+1))
    for i,s in enumerate(sz):
        if s<10: lab[lab==i+1]=0
    # merge branches through junctions by direction continuity
    jl,jn=ndi.label(morphology.dilation(jd,morphology.disk(2)),structure=n8)
    parent={}
    def find(a):
        while parent.setdefault(a,a)!=a: parent[a]=parent[parent[a]];a=parent[a]
        return a
    for j in range(1,jn+1):
        jm=jl==j; cy,cx=ndi.center_of_mass(jm)
        ids=[i for i in np.unique(lab[morphology.dilation(jm,morphology.disk(2))]) if i]
        vec={}
        for i in ids:
            ys,xs=np.where(lab==i);d=np.hypot(ys-cy,xs-cx);k=d<16
            if k.sum()<3: continue
            v=np.array([cx-xs[k].mean(),cy-ys[k].mean()]);v/=np.linalg.norm(v)+1e-9;vec[i]=v
        cand=sorted(((np.dot(vec[a],vec[b]),a,b) for a in vec for b in vec if a<b))
        used=set()
        for dot,a,b in cand:
            if dot>-0.8: break
            if a in used or b in used: continue
            used|={a,b};parent[find(a)]=find(b)
    out=np.zeros_like(lab)
    for i in np.unique(lab):
        if i: out[lab==i]=find(i)
    ids=[i for i in np.unique(out) if i]
    return sk,out,ids


def _groups(np: Any, ndi: Any, lab: Any, strokes: list[int], wanted: int) -> tuple[list[list[int]], dict[int, Any], dict[int, int]]:
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import cdist, squareform

    pts: dict[int, Any] = {}
    centre: dict[int, Any] = {}
    length: dict[int, int] = {}
    for s in strokes:
        ys, xs = np.where(lab == s)
        p = np.c_[xs, ys][::4]
        pts[s], centre[s], length[s] = p, p.mean(0), len(xs)
    n = len(strokes)
    gap = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            gap[i, j] = gap[j, i] = cdist(pts[strokes[i]], pts[strokes[j]]).min()
    cut = fcluster(linkage(squareform(gap), "average"), wanted, "maxclust")
    return [[strokes[i] for i in range(n) if cut[i] == c] for c in np.unique(cut)], centre, length


def _ordered(np: Any, groups: list[list[int]], centre: dict[int, Any], length: dict[int, int], side: int) -> list[list[int]]:
    total = [sum(length[s] for s in g) for g in groups]
    where = [np.mean([centre[s] for s in g], 0) for g in groups]

    def score(i: int, drawn: list[int]) -> float:
        near = 0.3 * (1 - min(np.hypot(*(where[i] - where[j])) for j in drawn) / side) if drawn else 0.0
        return 0.5 * total[i] / max(total) + 0.2 * (1 - np.hypot(*(where[i] - [side / 2, side / 2])) / (side / 2)) + near

    order = [int(np.argmax(total))]
    left = set(range(len(groups))) - set(order)
    while left:
        best = max(left, key=lambda i: score(i, order))
        order.append(best)
        left.remove(best)
    return [groups[i] for i in order]


def _rdp(np: Any, p: Any, eps: float) -> Any:
    if len(p) < 3:
        return p
    a, b = p[0], p[-1]
    ab = b - a
    span = np.hypot(*ab)
    q = p - a
    d = np.abs(ab[0] * q[:, 1] - ab[1] * q[:, 0]) / span if span > 0 else np.hypot(q[:, 0], q[:, 1])
    i = int(np.argmax(d))
    if d[i] > eps:
        return np.vstack([_rdp(np, p[: i + 1], eps)[:-1], _rdp(np, p[i:], eps)])
    return np.vstack([a, b])


def _smooth(np: Any, p: Any, rounds: int = 2) -> Any:
    for _ in range(rounds):
        out = [p[0]]
        for a, b in zip(p[:-1], p[1:]):
            out += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
        out.append(p[-1])
        p = np.array(out)
    return p


def _trace(np: Any, pixels: Any, link: float = 10.0) -> Any:
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import minimum_spanning_tree, shortest_path
    from scipy.spatial.distance import cdist

    if len(pixels) < 3:
        return pixels.astype(float)
    dist = cdist(pixels, pixels)
    dist[dist > link] = 0
    tree = minimum_spanning_tree(csr_matrix(dist))
    graph = tree + tree.T
    d0 = shortest_path(graph, unweighted=True, indices=0)
    a = int(np.argmax(np.where(np.isinf(d0), -1, d0)))
    d1, pred = shortest_path(graph, unweighted=True, indices=a, return_predecessors=True)
    b = int(np.argmax(np.where(np.isinf(d1), -1, d1)))
    path = [b]
    while path[-1] != a:
        path.append(pred[path[-1]])
    return pixels[path[::-1]].astype(float)


def _polylines(np: Any, ndi: Any, lab: Any, stroke: int) -> list[list[list[float]]]:
    parts, count = ndi.label(lab == stroke, structure=np.ones((3, 3)))
    found: list[list[list[float]]] = []
    for c in range(1, count + 1):
        ys, xs = np.where(parts == c)
        if len(xs) < 4:
            continue
        p = _rdp(np, _trace(np, np.c_[xs, ys]), 2.0)
        if len(p) > 25:
            p = _rdp(np, p, 4.0)
        p = _smooth(np, p)
        found.append([[round(float(x) / SIDE * 100, 1), round(float(y) / SIDE * 100, 1)] for x, y in p])
    return found


def cut_picture(data: bytes) -> list[list[list[list[float]]]]:
    """Steps, each a list of strokes, each a list of [x, y] in a 0-100 square. Raises ``LineArtError`` when it cannot."""

    np, ndi, _morphology, _draw = _libs()
    mask = _line_mask(_square(data))
    if mask.sum() < 400:
        raise LineArtError("GUIDE_LINE_ART_NO_LINES")
    _skeleton, lab, strokes = _strokes(mask)
    if len(strokes) < MIN_STROKES:
        raise LineArtError("GUIDE_LINE_ART_NO_LINES")
    wanted = int(min(MAX_STEPS, max(MIN_STEPS, round(len(strokes) / 9))))
    groups, centre, length = _groups(np, ndi, lab, strokes, wanted)
    steps = _ordered(np, groups, centre, length, SIDE)
    result = [[line for s in group for line in _polylines(np, ndi, lab, s)] for group in steps]
    result = [step for step in result if step]
    if len(result) < 2:
        raise LineArtError("GUIDE_LINE_ART_NO_LINES")
    return result


__all__ = ["LineArtError", "cut_picture", "flatten"]
