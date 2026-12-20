"""The fixed-joint rigs driving a subject's motion, class by class (RIG_SPEC): which reader poses
a picture, and the two places that ask for a pose, the scene renderer's moving parts and the
journey's walker. A rig that does not belong to the picture, or a class without a reader, gives
``None``: the old motion goes on as before.
"""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Mapping
from types import ModuleType
from typing import TYPE_CHECKING, Any, Final

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    LIBRARY,
    current_subject,
)
from sketch2life.infrastructure.story_video.layers.core.rig_drive import kept_rig, rig_for_picture
from sketch2life.infrastructure.story_video.layers.families.bird import auto_bird, rig_bird
from sketch2life.infrastructure.story_video.layers.families.humanoid import rig_humanoid
from sketch2life.infrastructure.story_video.layers.families.person import auto_person
from sketch2life.infrastructure.story_video.layers.families.quadruped import (
    auto_pet,
    auto_quadruped,
    rig_quadruped,
)
from sketch2life.infrastructure.story_video.layers.families.swimmer import auto_fish
from sketch2life.infrastructure.story_video.layers.families.vehicle import (
    rider,
    rig_aircraft,
    rig_vehicle,
    rig_vessel,
    wagons,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.families.walker.mover import WalkerMover
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

READERS: Final[dict[str, ModuleType]] = {
    rig_humanoid.KIND: rig_humanoid,
    rig_quadruped.KIND: rig_quadruped,
    rig_bird.KIND: rig_bird,
    rig_vehicle.KIND: rig_vehicle,
    rig_vessel.KIND: rig_vessel,
    rig_aircraft.KIND: rig_aircraft,
}
WALKING: Final = (rig_humanoid.KIND, rig_quadruped.KIND, rig_bird.KIND)
# Wheeled subjects posed by their fixed joints although the old rig could roll them; every other
# wheeled subject the old rig rolls (the car among them) keeps exactly its old motion.
ON_READER: Final = ("train", "bicycle")
# A vehicle with a rider is shown smaller, so that the rider's head stays in the picture.
RIDER_ROOM: Final = 0.75
_TOGETHER: Final = 0.9  # a vehicle and its rider together stand this tall, of the vehicle alone
_LEAST_ROOM: Final = 0.65  # ...but the vehicle is never shown smaller than this: the street has
# headroom over a vehicle for its rider's head
_NONE: Final = object()
_LOG = logging.getLogger(__name__)


def driver_for(kept: Mapping[str, Any] | None, picture: Image.Image) -> Any:
    """The reader's rig of ``picture`` for a stored rig, or ``None``."""

    if not kept:
        return None
    reader = READERS.get(str(kept.get("class")))
    if reader is None:
        return None
    try:
        return reader.build(kept, picture)
    except (ValueError, KeyError, TypeError, IndexError, ZeroDivisionError):
        return None


def _cached(owner: Any, picture: Image.Image, make: Any) -> Any:
    held = owner.__dict__.get("_fixed_rig")
    if held is not None and held[0] is picture:
        return held[1]
    driver = make()
    owner.__dict__["_fixed_rig"] = (picture, driver)
    return driver


PROFESSIONS: Final = ("chef", "teacher", "doctor", "police_officer", "firefighter")


def cleaned_person(picture: Image.Image) -> Image.Image:
    """A profession's drawing without the white paper in its hair and the copy of its tool drawn
    apart from it, wherever it is shown (standing, walking in, walking out), not only when posed."""

    return auto_person.cleaned(picture) if current_subject() in PROFESSIONS else picture


def _is_profession(rig: Mapping[str, Any] | None) -> bool:
    return current_subject() in PROFESSIONS or bool(rig and rig.get("subject") in PROFESSIONS)


def _is_fish(rig: Mapping[str, Any] | None) -> bool:
    return current_subject() == "fish" or bool(
        rig and (rig.get("subject") == "fish" or rig.get("class") == "fish"))


def _is_chicken(rig: Mapping[str, Any] | None) -> bool:
    return current_subject() == "chicken" or bool(rig and rig.get("subject") == "chicken")


def _driver(renderer: LayerRenderer) -> Any:
    """The fixed-joint rig posing the scene renderer's subject, kept per picture, or ``None``."""

    rig = getattr(renderer, "rig", None)
    pet = current_subject() in PET_RIG_SUBJECTS or bool(
        rig and rig.get("subject") in PET_RIG_SUBJECTS)
    if (rig and rig.get("class") not in READERS and not _is_profession(rig)
            and not _is_fish(rig) and not _is_chicken(rig) and not pet):
        return None  # the classes without a reader keep their own motion
    picture = renderer._subject

    def make() -> Any:
        # The elephant: a skeleton read off this very silhouette, whatever picture it is (the
        # journey's walker has no kept rig of its own), never the cut-out pieces.
        if current_subject() == "elephant" or (rig and rig.get("subject") == "elephant"):
            auto = auto_quadruped.build(picture)
            if auto is not None:
                _LOG.info("rig_driver class=auto_quadruped subject=elephant posed=True")
                return auto
            _LOG.warning("rig_driver elephant: no skeleton found on the silhouette, old motion")
        # A dog or a cat: its own skeleton read off the silhouette, its head and tail by code.
        if pet:
            animal = auto_pet.build(picture)
            if animal is not None:
                _LOG.info("rig_driver class=auto_pet subject=%s posed=True", current_subject())
                return animal
            _LOG.warning("rig_driver pet: no skeleton found on the silhouette, old motion")
        # The human professions: the same, a person's skeleton read off the silhouette.
        if _is_profession(rig):
            # A firefighter runs to the fire; the others walk: the mocap clip the gait follows.
            gait = "run" if current_subject() == "firefighter" or (
                rig and rig.get("subject") == "firefighter") else "walk"
            person = auto_person.build(picture, gait, getattr(renderer, "_facing", None))
            if person is not None:
                _LOG.info("rig_driver class=auto_person subject=%s posed=True bvh_gait=%s "
                          "greeting=wave_hello", current_subject(), gait)
                return person
            _LOG.warning("rig_driver profession: no skeleton found on the silhouette, old motion")
        # The chicken: a ground fowl's skeleton read off this very silhouette, soft skinning.
        if _is_chicken(rig):
            bird = auto_bird.build(picture, getattr(renderer, "_facing", None))
            if bird is not None:
                _LOG.info("rig_driver class=auto_bird subject=chicken posed=True")
                return bird
            _LOG.warning("rig_driver chicken: no skeleton found on the silhouette, old motion")
        # The fish: a spine chain read off this very silhouette, the whole drawing bent softly.
        if _is_fish(rig):
            fish = auto_fish.build(picture, getattr(renderer, "_facing", None))
            if fish is not None:
                _LOG.info("rig_driver class=auto_fish subject=fish posed=True")
                return fish
            _LOG.warning("rig_driver fish: no skeleton found on the silhouette, old motion")
            return None
        # The joints checked on its drawing, or else the kept rig that is this very drawing.
        kept = kept_rig(rig) if rig else rig_for_picture(picture, tuple(READERS))
        if (kept and kept.get("class") == rig_vehicle.KIND and renderer._rig is not None
                and kept.get("subject") not in ON_READER):
            return None  # wheels the old rig already rolls (the car among them) keep their motion
        driver = driver_for(kept, picture)
        _LOG.info("rig_driver class=%s subject=%s posed=%s", kept and kept.get("class"),
                  kept and kept.get("subject"), driver is not None)
        return driver

    return _cached(renderer, picture, make)


def skeleton_posed(renderer: LayerRenderer) -> bool:
    """Whether the subject is posed by a skeleton read off its own silhouette (the elephant):
    then the whole drawing bends softly and the old cut-out pieces must not be used at all."""

    return isinstance(
        _driver(renderer),
        (auto_quadruped.AutoQuadrupedRig, auto_person.AutoPersonRig, auto_fish.AutoFishRig,
         auto_bird.AutoBirdRig),
    )


def vessel_facing(renderer: LayerRenderer) -> str | None:
    """Which way a boat's bow points on its shown drawing (``"left"`` or ``"right"``), read from
    its fixed joints, or ``None`` when it has none: a boat sails the way its bow points."""

    driver = _driver(renderer)
    if not isinstance(driver, rig_vessel.VesselRig):
        return None
    bow, stern = driver.at.get("bow"), driver.at.get("stern")
    if bow is None or stern is None or abs(bow[0] - stern[0]) < 2:
        return None
    return "left" if bow[0] < stern[0] else "right"


def aircraft_points(renderer: LayerRenderer) -> dict[str, tuple[float, float]] | None:
    """The fixed joints of a plane's shown drawing, in its pixels, or ``None`` for anything else."""

    driver = _driver(renderer)
    if isinstance(driver, rig_aircraft.AircraftRig):
        return dict(driver.at.points)
    return None


def drives(renderer: LayerRenderer) -> bool:
    """Whether the scene renderer's subject is posed by its fixed joints."""

    return _driver(renderer) is not None


def drawn_smoke(renderer: LayerRenderer) -> bool:
    """Does the engine's own drawing carry smoke that drifts as it goes (then no second plume)?"""

    driver = _driver(renderer)
    return isinstance(driver, rig_vehicle.VehicleRig) and driver.puffs is not None


def chimney(renderer: LayerRenderer) -> tuple[float, float] | None:
    """Where the drawn chimney's top is in the latest posed picture, or ``None``."""

    driver = _driver(renderer)
    return driver.chimney() if isinstance(driver, rig_vehicle.VehicleRig) else None


# A pedalled vehicle shows no rider for now: the child drew none, and the stick rider of
# ``rider.py`` still ghosts over the paper drawing, is oversized and stays seated when the bike
# stops. Turn it on only once it shows only with the bike in the scene, at about 75% size, and
# is hidden when the bike stops.
RIDER_SHOWN: Final = False


def rider_room(subject: str | None, picture: Image.Image | None = None) -> float:
    """How much smaller a vehicle is shown to leave room for its rider: ``RIDER_ROOM`` when
    its kept rig has a saddle, a handlebar and a pedal, else 1; less where the rider seated on
    ``picture`` rises so far over it that vehicle and rider would stand taller than the vehicle
    alone was shown, though never below ``_LEAST_ROOM``."""

    if not subject:
        return 1.0
    folder = LIBRARY / subject
    if not (folder / "rig.json").is_file():
        return 1.0
    try:
        joints = json.loads((folder / "rig.json").read_text(encoding="utf8")).get("joints")
    except (OSError, ValueError):
        return 1.0
    seated = isinstance(joints, dict) and all(joints.get(n) for n in rider.JOINTS)
    if not seated:
        return 1.0
    rise = _rider_rise(picture) if picture is not None else None
    if rise is None:
        return RIDER_ROOM
    return max(_LEAST_ROOM, min(RIDER_ROOM, _TOGETHER / (1 + rise)))


def _rider_rise(picture: Image.Image) -> float | None:
    """How far the rider seated on ``picture`` rises over its top, of its height, at the
    highest the pedals lift them; ``None`` when no rider sits on it."""

    rig = rig_vehicle.build(rig_for_picture(picture, (rig_vehicle.KIND,)), picture)
    seated = rider.seat(rig) if rig is not None else None
    if rig is None or seated is None:
        return None
    radius = max(rig.radii.values())
    top = math.inf
    for step in range(8):
        rig.frame(step / 8, step * radius)
        top = min(top, seated.bounds()[1])
    return max(0.0, rig.skin.margin - top) / picture.height


def with_rider(
    renderer: LayerRenderer, layer: Image.Image, x: int, y: int,
) -> tuple[Image.Image, int, int]:
    """The posed vehicle ``layer`` laid at ``(x, y)`` with its rider on it (its far leg behind,
    its body and near leg in front), on a picture grown to hold the rider. A vehicle with no
    saddle, handlebar and pedal is returned as it is; so is a layer that is not the rig's own
    posed picture (resized or redrawn)."""

    if not RIDER_SHOWN:
        return layer, x, y
    driver = _driver(renderer)
    if not isinstance(driver, rig_vehicle.VehicleRig):
        return layer, x, y
    held = renderer.__dict__.get("_rider")
    if held is None or held[0] is not driver:
        held = (driver, rider.seat(driver))
        renderer.__dict__["_rider"] = held
    seated = held[1]
    posed = driver.skin.picture.size
    margin = 2 * driver.skin.margin
    if seated is None or layer.size != (posed[0] + margin, posed[1] + margin):
        return layer, x, y
    return seated.on(layer, x, y)


def consist_of(renderer: LayerRenderer) -> wagons.Consist | None:
    """The wagons made for the engine (built once), or ``None``."""

    driver = _driver(renderer)
    if not isinstance(driver, rig_vehicle.VehicleRig):
        return None
    held = renderer.__dict__.get("_consist")
    if held is None or held[0] is not driver:
        held = (driver, wagons.build(driver, renderer._subject, "train",
                                     longest=renderer.size[0] / wagons.IN_PICTURE,
                                     room=renderer.size[0]))
        renderer.__dict__["_consist"] = held
    found: wagons.Consist | None = held[1]
    return found


def draw_consist(
    renderer: LayerRenderer, picture: Image.Image, corner: tuple[float, float], faces_left: bool,
) -> bool:
    """Draw the wagons made from the engine's own drawing behind its latest posed picture laid
    at ``corner``; ``False`` (nothing drawn) when the engine is not posed by its fixed joints."""

    driver = _driver(renderer)
    if not isinstance(driver, rig_vehicle.VehicleRig):
        return False
    held = renderer.__dict__.get("_consist")
    if held is None or held[0] is not driver:
        # As long as the library wagons were: a ninth of the picture at most.
        held = (driver, wagons.build(driver, renderer._subject, "train",
                                     longest=renderer.size[0] / wagons.IN_PICTURE,
                                     room=renderer.size[0]))
        renderer.__dict__["_consist"] = held
    consist = held[1]
    if consist is None:
        return False
    distance, lift = driver.last
    turn = -driver.sign * distance / (consist.small or consist.radius)
    consist.draw(picture, corner, faces_left, turn, lift)
    return True


def posed(
    renderer: LayerRenderer, walking: Any, seconds: float, dx: float, envelope: float,
    ground: float | None = None,
) -> Image.Image | None:
    """The subject of the scene renderer posed by its fixed joints at this instant, or ``None``
    for the old moving parts. ``dx`` is how far it has gone (its wheels roll and its feet step by
    it); ``envelope`` (0-1) eases its own motion in and out at the cuts; ``ground`` (0-1, a plane
    only) is how far down its gear is: 1 on the runway, 0 in the air, ``None`` draws none."""

    driver = _driver(renderer)
    if driver is None:
        return None
    clock = seconds + getattr(renderer, "_start_seconds", 0.0)
    calm = max(0.0, min(1.0, envelope))
    driver.told = getattr(renderer, "_gestures_now", None) or {}  # gestures the words tell now
    if isinstance(driver, rig_aircraft.AircraftRig):
        aircraft: Image.Image = driver.frame(clock, dx, calm=calm, ground=ground)
        return aircraft
    posed_now: Image.Image = driver.frame(clock, dx, calm=calm)
    return posed_now


# Subjects whose every movement (walk, ears, trunk, tail, greeting) is worked out by code from
# their own skeleton: no motion sheet is drawn for them and no drawn key frame is played.
# The elephant reaches, holds and greets with its trunk; the pets with their head and tail.
TRUNK_SUBJECTS: Final = frozenset({"elephant"})
PET_RIG_SUBJECTS: Final = frozenset({"dog", "cat"})
CODE_MOTION_SUBJECTS: Final = TRUNK_SUBJECTS | PET_RIG_SUBJECTS
# birds whose skeleton is read off the model's own silhouette (auto_bird), not the cut's legs
AUTO_BIRD_SUBJECTS: Final = frozenset({"chicken"})

def walker_pose(
    mover: WalkerMover, stand: Image.Image, distance: float, seconds: float,
    gestures: Mapping[str, float] | None = None, *, own_rig: bool = False,
) -> tuple[Image.Image, float] | None:
    """The journey's walker posed by the fixed joints of its standing picture, with the height of
    its soles in the posed picture, or ``None`` (its drawn frames are played as before).
    ``distance`` is in pixels of ``stand``. ``own_rig``: the joints kept for the subject itself
    (laid on its redrawn picture), not looked up by the picture's likeness; ``gestures`` are what
    the words tell it to do now, shown by the part that does it."""

    def make() -> Any:
        if own_rig:
            return _driver(mover.renderer)
        return driver_for(rig_for_picture(stand, WALKING), stand)

    driver = _cached(mover, stand, make)
    if driver is None:
        return None
    if gestures is not None:
        driver.told = dict(gestures)
    elif isinstance(driver, auto_person.AutoPersonRig):
        # a person on the move shows what the words tell now (a book carried), not what the last
        # standing frame left behind
        driver.told = dict(getattr(mover.renderer, "_gestures_now", None) or {})
    layer = driver.frame(seconds, distance)
    bounds = stand.getchannel("A").getbbox()
    sole = (stand.height if bounds is None else bounds[3]) + driver.skin.margin
    return layer, float(sole)
