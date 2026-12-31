"""A clean 2D crayon redraw of a cut vehicle: one side view on plain white.

Only the cut subject goes to Gemini (alone on white: no page, no other objects, no names or
metadata), so this is off by default and only a guarded client can make it. Only the side view is
asked for: the lights, the turning wheels, the slope and the movement are all drawn by code. The
caller checks each answer against the cut; a redraw that is not faithful enough is asked for once
more, within the cost cap. Over the cap, or on any failure, there is no design and the cut is used.
"""

from __future__ import annotations

import hashlib
import io
import logging
from collections.abc import Callable, Collection
from typing import TYPE_CHECKING, Any, Final

from PIL import Image

from . import board
from .client import RetryablePaintingError
from .guard import Adapter
from .painter import as_png

if TYPE_CHECKING:
    from .client import GeminiClient

_LOG = logging.getLogger(__name__)
ATTEMPTS: Final = 2  # the first redraw and one retry when it is not faithful enough
# A road vehicle (a car, a bus, a truck) has no character sheet: its cut is redrawn clean once.
# Words every picture of it is asked with: it stays the child's vehicle, in real crayon.
_FAITHFUL_SHAPE: Final = (
    "Follow the overall shape and proportions of the child's drawing: the length and height of "
    "the body, where the cabin sits and the size of the wheels. Add no mirrors, bumpers, "
    "windows or any other part the child did not draw. Real wax crayon on white paper with "
    "visible strokes and paper grain, outlines in the body's own crayon colour, never black "
    "outlines and never flat vector art. "
)
INSTRUCTION: Final = (
    "Redraw this cut-out vehicle from a child's drawing. " + board.CLEAN_REDRAW + _FAITHFUL_SHAPE
    + "Keep the same number and layout of windows, doors, wheels and lights. Exact side view, "
    "facing the same way, whole vehicle visible and centred, round dark tyres, evenly coloured "
    "windows. Plain pure white background. No road, no ground line, no shadow, no sky, no "
    "people, no text, no border, no white sticker outline."
)


_SAME: Final = (
    "It is the same vehicle: the same colours and where each colour is, the same windows and "
    "lights and the same wheel size, drawn neat and solidly filled in a child-like crayon "
    "look, at most 45% different from the child's picture, never a trace of it and never a "
    "realistic render. " + _FAITHFUL_SHAPE + "Round dark tyres, white inside the wheels "
    "between the spokes. Plain pure white background. No road, no ground line, no shadow, no "
    "sky, no people, no text, no border."
)
VIEWS: Final = {
    "front": "Draw the vehicle in this picture seen straight from the front. " + _SAME,
    "three_quarter_front": (
        "Draw the vehicle in this picture in a three-quarter front view, its front turned "
        "towards the left. " + _SAME
    ),
    "rear": (
        "Draw the vehicle in this picture seen straight from behind, with two red rear lamps. "
        + _SAME
    ),
    "three_quarter_rear": "Draw the vehicle in this picture in a three-quarter rear view, "
    "its back towards us and its front turned away towards the left. " + _SAME,
}
_STYLE: Final = (
    "Rich children's wax-crayon and coloured-pencil picture, warm saturated colours, "
    "visible strokes, depth in layers: near plants, middle trees, far hills, a textured sky. "
    "No vehicles, no people, no animals, no text, no border."
)
_OBJECT_STYLE: Final = (
    "Rich children's wax-crayon and coloured-pencil drawing, warm saturated colours, "
    "visible strokes, soft shading. Only this one object, no scenery, no text, no border."
)
SCENERY: Final = {
    "road": (
        "A wide side view of a countryside: a straight level grey road with a dashed line "
        "across the whole picture in the lower part, green grass, gentle hills, blue sky. "
        + _STYLE,
        "16:9",
    ),
    "bridge": (
        "A wide side view of a countryside: a straight level grey road with a dashed line "
        "across the whole picture in the lower part, crossing a river on a low stone bridge "
        "with three arches and a wooden rail, green grass, blue sky. " + _STYLE,
        "16:9",
    ),
    "house": (
        "One small cosy cottage with a red roof, a chimney, a door and a window on plain pure "
        "white. " + _OBJECT_STYLE,
        "4:3",
    ),
    "sunset": (
        "A wide side view of a countryside at sunset: a straight level grey road with a dashed "
        "line across the whole picture in the lower part, low orange sun at the upper right, "
        "warm evening sky, fields and hills. " + _STYLE,
        "16:9",
    ),
    "road_to_sun": (
        "A straight grey road seen from behind, running from the bottom centre to a point on "
        "the horizon in the exact middle of the picture, towards a setting sun, green fields "
        "both sides, orange evening sky. " + _STYLE,
        "16:9",
    ),
    "tree": (
        "One round green tree with a brown trunk on plain pure white. " + _OBJECT_STYLE,
        "1:1",
    ),
    "cloud": ("One fluffy pale blue cloud on plain pure white. " + _OBJECT_STYLE, "4:3"),
    "obstacle": (
        "One fallen brown tree branch with a few green leaves, lying flat, on plain pure "
        "white. " + _OBJECT_STYLE,
        "4:3",
    ),
}


_PLACE_STYLE: Final = (
    "Rich children's wax-crayon and coloured-pencil picture, warm saturated colours, "
    "visible strokes, depth in layers: near plants, middle trees, far hills, a textured sky. "
    "Side view like a stage, the lower third is flat empty ground where one character can "
    "stand and walk. A sun, where one shows, is round with short straight rays, whole and in the "
    "upper third, away from every edge, cloud and tree. "
    "No people, no animals, no vehicles, no text, no border."
)
WALKER_SCENERY: Final = {
    "meadow": "Sunny grass meadow with a few trees and gentle hills. No road.",
    "garden_path": "A garden with a narrow earth footpath, flower beds and a low wooden fence.",
    "pond": "A small pond with reeds and lily pads behind flat grass, hot sunny day.",
    "yellow_flower": (
        "A meadow with one yellow flower standing at the left side, the flower about one third "
        "as tall as the picture, small flowers around."
    ),
    "meadow_sunset": "A grass meadow with trees and gentle hills at sunset, orange sky, low sun.",
    "street": "A small town street with a wide pavement in front, colourful shop houses behind.",
    "crossing": (
        "A street corner with a zebra crossing and a traffic light on the right side, only the "
        "red lamp lit and the two other lamps dark grey, pavement in front."
    ),
    "station": (
        "A small police station building with a blue sign that shows one big yellow star and "
        "no letters, pavement in front."
    ),
    "park": "A city park with a bench, a lamp post and trees, paved path in front.",
    "street_sunset": (
        "A small town street at sunset, warm windows, a wide band of orange sky above the low "
        "roofs."
    ),
    "forest": (
        "A forest clearing with tall leafy trees and bushes behind, short grass in front."
    ),
}


_MATCH: Final = (
    "Every figure must look like the same drawing as the picture: the same head size against "
    "the body, the same leg and arm length and thickness, the same line weight and crayon "
    "pressure. Do not trace it cleaner, rounder or more lifelike than the picture. "
)
_KEEP_SHEET: Final = (
    "Keep the picture's own drawing: the same pencil and crayon strokes, the same outlines, "
    "proportions, leg and foot shapes, face, colours and markings. Do not improve or restyle it "
    "and add nothing that is not drawn: no shading, joints, wrinkles, nails, solid fills or "
    "smooth lines. "
)
_PAGE: Final = (
    "Plain pure white background, no text, no labels, no borders, no ground line, no shadow."
)
_GRID: Final = (
    "Make a strict grid of equal cells with one whole figure centred in each, all drawn at the "
    "same size, feet on the same level, figures never touching each other. "
)
_OF: Final = "The picture is a character from a child's drawing. "
# The arm poses of a person (a grown-up at work) open this way: Gemini has refused them under
# ``_OF``, which it seems to read as a picture of a child.
_OF_A_GROWN_UP: Final = "The picture is a crayon cartoon of a grown-up character. "
# The character sheet, in the order it is asked for. The first is drawn from the cut; every
# other one from that first picture, so the character stays the same across them.
MODEL_SHEET: Final = (
    "model", "1:1",
    "Draw this cut-out character once more as its clean 2D animation model, whole and "
    "centred, in the same pose and facing the same way. " + board.CLEAN_REDRAW + _PAGE,
)
# What a person's model keeps of the drawing. A person is not redrawn as an animal or a vehicle
# is (``board.CLEAN_REDRAW``): its own words, with the stance asked for below.
_KEEP_PERSON: Final = (
    "Apart from that stance, those two legs and that garment length, keep the child's own "
    "drawing: the same rough wax-crayon scribbles with white gaps, the same wobbly outlines, "
    "head and body proportions, shoe shapes, face, colours and markings. Do not improve or "
    "restyle it and add nothing else that is not drawn: no shading, joints, wrinkles, nails, "
    "solid fills or smooth lines. "
)
# A person's model is drawn ready to walk: both legs whole and apart, so the code that works the
# legs out of the picture (and swings them with a mocap walk) finds two legs, never one column
# under a long coat or dress, which is what makes a far leg shear or cross the near one.
PERSON_MODEL_SHEET: Final = (
    "model", "1:1",
    "Draw this cut-out character once more as its clean 2D animation model, whole and "
    "centred, in true side view facing the same way. Same head, face, hair, colours, clothes, "
    "crayon strokes and size. Only the stance and what it shows of the legs change: it "
    "stands in mid-step, the near foot "
    "a half step ahead of the far foot, so the two shoes are clearly apart on the same ground "
    "level with white paper showing between them. Both legs are drawn whole from hip to shoe "
    "as two separate legs, the far leg partly behind the near one but its trousers, knee and "
    "shoe plainly visible. A coat, dress or apron ends above the knee, so no garment hides "
    "the legs and the legs are never one column. Trousers or tights are crayoned in one "
    "colour with a clear closed outline, no frayed or torn edges. Arms hang down relaxed, "
    "the near arm in front of the body. A hand that holds something in the picture (a ladle, "
    "a book, a hose, a tool) still holds that same thing, drawn whole in the same hand: never "
    "leave out, shrink or redraw what the character holds. " + _KEEP_PERSON + _PAGE,
)
# Said again in a person's turnaround: the model's short garment stays short in every view.
_PERSON_LEGS: Final = (
    "Keep the same garment length as the picture: the coat, dress or apron ends above the "
    "knee and both legs show in every view. "
)
SHEET_SHAPES: Final = {
    "turnaround": (1, 5), "states": (1, 3), "motion": (2, 4), "drink": (1, 1),
    "swim": (2, 4), "flap": (1, 4), "rock": (1, 4), "bank": (1, 4), "gear": (1, 3),
    "side": (1, 1), "smoke": (1, 2), "bend": (1, 3),
    "poses": (2, 3),
}
GEAR_WORDS: Final = (
    'The picture is a toy aeroplane in side view, drawn in clean pencil-crayon lines with '
    'light hatching. Draw the same aeroplane with its landing gear put down, on one page as '
    'one row of three figures, left to right, all in true side view facing left, the same '
    'size, with a wide empty white space between them: 1) standing level on the ground; 2) '
    'coming in to land, nose raised a little; 3) just touching down, nose level. Landing gear '
    'of every figure has exactly TWO wheels in total: one small nose wheel on a short strut '
    'under the nose, and ONE bigger main wheel whose thick strut is fixed to the underside of '
    'the wing itself, about halfway along the wing, so that the wing is clearly drawn above '
    "the strut and the strut starts on the wing's lower surface and does NOT touch the body "
    'of the aeroplane. The main wheel hangs below the wing, clearly apart from the body, '
    'never on the belly. Never draw a second main wheel. The wheels are fat dark navy tyres '
    'with small light-grey hubs. In figures 1 and 3 both wheels touch exactly the same ground '
    "level. Keep the picture's aeroplane exactly: same colours, same clean soft lines and "
    'light hatching, same shapes, windows, wings and tail. Do not add shading, sky, runway or '
    'people. Redraw by hand, do not trace or copy. Number them 1, 2, 3 under the figures. '
    'Plain pure white background, no paper texture, no other text, no borders, no ground '
    'line, no shadow. Make the picture 21:9.'
)
# The subjects that are no walker, each with the one motion sheet asked after its model. Code
# moves them first (the body wave, the bob, the tilt); a sheet's frames are played only where
# code has nothing to move, and only when every frame is faithful to the model.
SUBJECT_MOTION: Final = {
    "swimmer": "swim", "fish": "swim", "bird": "flap", "vessel": "rock", "aircraft": "bank",
    "bicycle": "rock",
}
# A made thing, drawn with its own turnaround.
_MADE: Final = frozenset({"vessel", "aircraft", "bicycle"})
_CELLS: Final = (
    "Make a strict grid of equal cells with one whole figure centred in each, all drawn at the "
    "same size, figures never touching each other. "
)
_SUBJECT_WORDS: Final = {
    "swim": (
        "Draw it swimming: eight key frames in two rows of four, read left to right, in true "
        "side view facing left. Its whole body bends in one smooth wave that runs from just "
        "behind the head to the tail: in frames 1 to 4 the tail sweeps from up to down, in "
        "frames 5 to 8 back from down to up, and the fins lift and lower with it. The head, eye, "
        "mouth, colours and markings stay the same in all eight; it keeps its size and never "
        "turns. No two frames may look alike. "
    ),
    "flap": (
        "Draw it flapping its wings: four frames in one row, left to right, in true side view "
        "facing left, standing on its two legs with its feet in the same place: 1) wings "
        "folded; 2) wings half raised; 3) both wings raised high and spread wide; 4) wings "
        "coming down. Only the wings move; head, beak, comb, tail, legs and colours stay the "
        "same in all four. "
    ),
    "rock": (
        "Draw it rocking on a wave: four frames in one row, left to right, in true side view "
        "facing left: 1) level; 2) its front tipped up a little; 3) level; 4) its back tipped up "
        "a little. Sails, flags and every part stay the same in all four. "
    ),
    "bank": (
        "Draw it in flight: four frames in one row, left to right, in true side view facing "
        "left: 1) level; 2) its nose raised a little, climbing; 3) level; 4) its nose lowered a "
        "little, coming down. Wings, windows and every part stay the same in all four. "
    ),
}
# A steam train is drawn in two boards. Stage 1 comes from the child's picture: its turnaround and
# two smoke states. The side view that comes back from it is often a copy of the child's own
# side view, but its three-quarter front is a fresh drawing; stage 2 is drawn from that figure
# alone and gives a true fresh side view with the two smoke states.
TRAIN_BOARD_WORDS: Final = (
    "The picture is a character from a child's drawing. Draw its character board on one page as "
    "exactly two horizontal bands, one under the other, with a wide empty white space between "
    "them, the whole page filled evenly, none cut off. Band 1: its turnaround, five figures in "
    "one row, left to right: straight from the front; three-quarter front; true side view facing "
    "left; three-quarter rear; straight from behind. Band 2: two figures in one row, left to "
    "right: 1) a small puff of grey smoke rising from the chimney; 2) a big round cloud of grey "
    "smoke rising from the chimney. Both in exact side view facing left, the same size and build "
    "as the side view in band 1, all wheels visible on one level. Inside a band every figure is "
    "centred in an equal cell, all drawn at the same size, feet on the same level, never touching"
    " each other. All figures on the page share exactly one clean crayon style: the same outline "
    "weight, fill and colour; only the view or pose changes. Redraw every figure by hand as a "
    "new, clean 2D animation model, clearly improved over the child's drawing (at most 45% of it "
    "may differ from the picture, and less is fine): tidy confident outlines, even "
    "crayon fill, no loose scribbles outside the outline and no white gaps, every part well "
    "shaped and solidly joined. Keep the same colours and where each is, the same windows, "
    "wheels, chimney and every part that is drawn, and the same child-like crayon look, so the "
    "child still recognises their own drawing. Do not trace or copy the picture's strokes, and do"
    " not add what is not drawn; never a smooth blend, gradient or soft shading, and no shadow on"
    " the ground. The picture is already a plain side view, so figures 3, 6 and 7 are the ones "
    "most likely to come out as a copy of it: do NOT reproduce the picture's side view. Draw "
    "figures 3, 6 and 7 as a fresh side view of the same train, tilted a little (seen from "
    "slightly above, front end a touch nearer), with every wheel, spoke, window redrawn in new "
    "places, the smoke puffs in new shapes, so no part of them can be laid over the picture and "
    "match; the colours, parts and crayon look stay the same. Number the figures: a small plain "
    "digit in black pencil, about one twentieth of a figure's height, written close under the "
    "feet of each figure, centred below it and clear of it: 1 to 5 under band 1 from left to "
    "right, then 6 and 7 under band 2 from left to right. Plain pure white background, no other "
    "text or labels, no borders, no ground line. Make the picture square, 1:1."
)
TRAIN_SIDE_WORDS: Final = (
    "The picture is a toy steam train drawn in crayon, seen from the front-left (three-quarter "
    "view). Draw its side views on one page as exactly two horizontal bands, one under the other,"
    " with a wide empty white space between them, nothing cut off. Band 1: one figure, centred: "
    "the same train in true side view facing left, all wheels on one level, drawn fresh. Band 2: "
    "two figures in one row: 1) the same side view with a small puff of grey smoke rising from "
    "the chimney; 2) the same side view with a big round cloud of grey smoke rising from the "
    "chimney. All three figures have the same size and build and are centred in equal cells, "
    "never touching. Draw it as a new, clean 2D animation model, clearly improved over the "
    "picture (at most 45% may differ, and less is fine): tidy confident outlines, even crayon "
    "fill, no loose scribbles outside the outline and no white gaps, every part well shaped and "
    "solidly joined. Keep the same colours and every part, and the same child-like crayon look; "
    "do not shade and add nothing that is not drawn. Redraw the side view by hand with new "
    "strokes, do not copy the picture: it is a different view, so every part falls in a new "
    "place. Number them: a small plain black pencil digit close under each figure, 1 under band "
    "1, then 2 and 3 under band 2. Plain pure white background, no other text, no borders, no "
    "ground line, no shadow. Make the picture square, 1:1."
)
# The two boards of a train, in order: the sheet's name, its fixed words and its aspect.
TRAIN_STAGES: Final = (
    ("board", TRAIN_BOARD_WORDS, "1:1"),
    ("side", TRAIN_SIDE_WORDS, "1:1"),
)

STATE_NAMES: Final = {
    "animal": ("stand", "ears", "trunk"),
    "person": ("stand", "wave", "smile"),
}
# Band 2 of a living character's board: the two poses that are not the plain standing side
# view (that one is the third figure of band 1 and is added to the states row by code).
_PAIR_WORDS: Final = {
    "animal": (
        "1) both ears flung wide open like two open wings, held out far from the head, each "
        "ear twice as big as when standing and wider than the head (a small-eared animal: "
        "ears perked straight up and mouth a little open); 2) trunk raised high, or if it has "
        "no trunk, head raised high. Both in true side view facing left, the same size and "
        "build as the side view in band 1: body AND head both in true profile (one eye, one "
        "ear showing), never a face turned toward the viewer."
    ),
    "person": (
        "1) seen from the front, one hand raised high waving; 2) seen from the front, "
        "smiling broadly."
    ),
}
_STATE_WORDS: Final = {
    "animal": (
        "1) standing still; 2) both ears flung wide open like two open wings, held out far "
        "from the head, each ear twice as big as when standing and wider than the head (a "
        "small-eared animal: ears perked straight up and mouth a little open); "
        "3) trunk raised high, or if it has no trunk, head raised high. All three in true "
        "side view facing left, the same size as in 1): body AND head both in true "
        "profile (one eye, one ear showing), never a face turned toward the viewer."
    ),
    "person": (
        "1) standing still in true side view facing left, both feet flat side by side on the "
        "ground, the same short garment, both legs showing; 2) seen from the front, one hand "
        "raised high waving; 3) seen from the front, smiling broadly."
    ),
}


# Band 3 of a made thing's board: the four frames of its own motion sheet.
_MADE_STATES: Final = {
    "vessel": (
        "1) level; 2) its front tipped up a little; 3) level; 4) its back tipped up a little "
        "(rocking on a wave). Sails, flags and every part stay the same in all four."
    ),
    "aircraft": (
        "1) level; 2) its nose raised a little, climbing; 3) level; 4) its nose lowered a "
        "little, coming down (in flight). Wings, windows and every part stay the same in all four."
    ),
    "bicycle": board.BICYCLE_STATES,
}
# A made thing whose motion is not the vessel's rocking on a wave: the words of its own sheet.
_KIND_MOTION_WORDS: Final = {
    "bicycle": (
        "Draw it riding over a bump: four frames in one row, left to right, in true side "
        "view facing left: " + board.BICYCLE_STATES + " "
    ),
}


# What tells a person's eight frames apart. Without it the second step comes back as a copy of
# the first.
_WALK_WORDS: Final = {
    "animal": (
        "No two frames may look alike: in frames 1 and 5 the legs are stretched far apart, about "
        "half a body length between front and back feet; in frames 2 and 6 they are close "
        "together under the body. Frame by frame: 1) long stride, near front leg and far "
        "hind leg reach far forward, the other two legs stretched back; 2) body lowest, all four "
        "feet near the ground, legs bunched under the body; 3) the near front leg lifted and "
        "bent, the far hind leg planted straight, body highest; 4) near front leg and far hind "
        "leg stretched forward again, the other two reaching back; 5) long stride with the "
        "other pair: far front leg and near hind leg reach far forward; 6) body lowest, legs "
        "bunched, the far front foot lifting; 7) the far front leg lifted and bent, the near "
        "hind leg planted straight; 8) far front leg and near hind leg stretched forward, tail "
        "and ears swung the other way. The second row is never a copy of the first: in every "
        "frame of row two each leg stands where the opposite leg of the same frame in row one "
        "stood, so frame 5 is the mirror of frame 1 in its leg positions, 6 of 2, 7 of 3, "
        "8 of 4. The body stays as long as in the picture and the head the same size against it. "
    ),
    "person": (
        "No two frames may look alike. 1) long stride, near leg forward on its heel, near arm "
        "swung back; 2) near knee bent taking the weight, far foot just off the ground behind; "
        "3) upright on the near leg, far knee bent high as it passes; 4) far leg reaching "
        "forward, near heel lifting; 5) long stride, far leg forward, near leg behind, near arm "
        "swung forward; 6) far knee bent taking the weight, near foot just off the ground "
        "behind; 7) upright on the far leg, near knee bent high in front; 8) near leg reaching "
        "forward, far heel lifting. The near leg and arm are drawn over the far ones. "
        "The second row is never a copy of the first: in frames 5 to 8 the other leg is in front "
        "and the other arm swings forward. "
    ),
}


# What a walk sheet keeps still, and how its legs are drawn. A person walks with the whole body: a
# leg with a knee, a shoe that lifts at the heel, arms that swing against the legs.
_WALK_RULES: Final = {
    "animal": (
        "Only the legs change place; head, face and tail stay the same in all eight. Take the "
        "legs and feet exactly from the picture: the same outline, fill and foot shapes. Add "
        "no toes and no knees. Legs never spread wide or cross each other: each step is a "
        "short natural stride. "
    ),
    "person": (
        "Legs and arms move, and the body dips a little in frames 2 and 6; head, face, hair, hat "
        "and clothes stay the same in all eight, with both shoes drawn whole. Each leg bends "
        "at the knee as a walking person's does. The arms swing against the legs, bent a little "
        "at the elbow. A hand that holds something in the picture holds the same thing in the "
        "same way in all eight frames, and that arm stays up with it: only the free arm swings. "
        "A tool keeps the same end up as in the picture: a ladle or a spoon whose bowl hangs "
        "below the hand keeps its bowl below the hand, never turned upside down. "
        "An empty hand stays empty. "
    ),
}


# What a person's hands do, drawn: an arm bent by code comes out of the chest as a stiff stick.
_ARM_POSES: Final = (
    "Draw six arm poses of this same character in two rows of three, read left to right, every "
    "one standing still in true side view facing left with both legs straight and both feet "
    "flat side by side on the ground, never in a step, even if the picture shows one; all six "
    "have exactly the same legs, feet, body and head; only the near arm changes. In this strict "
    "side view only ONE arm is drawn, the near one, growing from the near shoulder in front of "
    "the body; the far arm is hidden behind the body and is never drawn. When the near arm is "
    "raised or held out, no second arm, sleeve or hand hangs at the side: one hand in each "
    "figure. 1) standing at rest, the near arm hanging down; 2) waving, the near hand "
    "raised beside the head in front of the face with the elbow bent, palm open, tilted forward; "
    "3) waving with the same near arm as pose 2, on the same side of the head, palm open, tilted "
    "back a little; 4) a stop sign, the near arm stretched forward at shoulder height with the "
    "palm upright and the fingers up; 5) reaching, the near arm forward at waist height with the "
    "hand open; 6) the near hand holding the thing the character holds, or held in front "
    "of the chest if it holds nothing (a doctor uses the stethoscope: its ear tips in the ears, "
    "the near arm holding its round end out ahead, none left round the neck). Each arm grows "
    "from the shoulder, never from the middle of the chest, with a natural elbow, and the "
    "hand never covers the face. A thing held in the "
    "picture stays in the hand. "
)


# Somebody who shares a story with the walker (a lost child, a parent): a picture of the
# library, never of the child's drawing, asked to take steps.
COMPANION_WALK: Final = (
    "The picture is a character from a children's crayon story. Draw its walk cycle: exactly "
    "four key frames in one single row, left to right, the same person facing the same way as "
    "in the picture, side view. 1) long stride, near leg forward on its heel; 2) legs passing, "
    "far knee bent; 3) long stride, far leg forward; 4) legs passing, near knee bent. Same "
    "face, hair, clothes, colours, size and crayon strokes in all four. " + _GRID + _PAGE
)


COMPANION_STILL: Final = (
    "Draw {who}, one person standing, the whole body centred, in true side view facing "
    "left, as a clean 2D children's crayon illustration with soft flat colours and a dark "
    "wobbly outline. " + _PAGE
)


_LIKE: Final = (
    "The picture given shows the drawing style only: use the same head and body proportions, "
    "outline, crayon shading and face, and draw another person, not the one shown. "
)


def sheet_instructions(kind: str) -> dict[str, tuple[str, str]]:
    """Each sheet after the model, as its name, aspect and fixed words."""

    if kind in SUBJECT_MOTION:
        keep = board.KEEP_MODEL + ("No water, no sky, no people. " if kind in _MADE else _MATCH)
        motion = SUBJECT_MOTION[kind]
        move = _KIND_MOTION_WORDS.get(kind, _SUBJECT_WORDS[motion])
        found = {
            motion: (
                "16:9" if SHEET_SHAPES[motion][0] > 1 else "21:9",
                _OF + move + _CELLS + keep + _PAGE,
            ),
        }
        if kind in _MADE:  # its other sides, for the turns of a journey
            found["turnaround"] = (
                "21:9",
                _OF + "Draw its turnaround, five figures in one row, left to right: straight "
                "from the front; three-quarter front; true side view facing left; "
                "three-quarter rear; straight from behind. " + _CELLS + keep + _PAGE,
            )
        if kind == "aircraft":
            found["gear"] = ("21:9", GEAR_WORDS)
        return found
    # A person's sheets keep their own words; an animal's repeat its clean model.
    keeps = _KEEP_SHEET if kind == "person" else board.KEEP_MODEL
    sheets = {
        "turnaround": (
            "21:9",
            _OF + "Draw its turnaround, five figures in one row, left to right: straight from "
            "the front; three-quarter front; true side view facing left; three-quarter rear; "
            "straight from behind. " + (_PERSON_LEGS if kind == "person" else "")
            + _GRID + _MATCH + keeps + _PAGE,
        ),
        "states": (
            "21:9",
            _OF + "Draw three figures in one row, left to right: " + _STATE_WORDS[kind] + " "
            + _GRID + _MATCH + keeps + _PAGE,
        ),
        "motion": (
            "16:9",
            _OF + "Draw its walk cycle: eight key frames in two rows of four, read left to "
            "right, in true side view facing left. Frames: contact, down, passing, up, then "
            "contact with the other leg, down, passing, up. The legs swing and lift from the "
            "body and every part stays joined to it. " + _WALK_RULES[kind]
            + _WALK_WORDS[kind] + _GRID
            + _MATCH + keeps + _PAGE,
        ),
    }
    if kind == "person":
        sheets["poses"] = (
            "16:9", _OF_A_GROWN_UP + _ARM_POSES + _GRID + _MATCH + _KEEP_SHEET + _PAGE)
    if kind == "animal":  # the trunk at the mouth, a pose no frame of the others draws
        sheets["drink"] = (
            "1:1",
            _OF + "Draw it once in true side view facing left, standing, drinking. If it has "
            "a trunk, the trunk is curled down and under with its tip in the mouth. If it has "
            "no trunk, do NOT give it one: the head is lowered with the nose down close to the "
            "ground and the mouth a little open, as when lapping water or sniffing the ground. "
            "Nothing else about the body changes. "
            + board.KEEP_MODEL + _PAGE,
        )
    return sheets


JOINTS: Final = (
    "Rigging task. Do not generate or edit any image. Look at the attached character, seen from "
    "the side, standing, facing left. Return ONLY a JSON object. All points are [x, y] integers "
    "from 0 to 1000, relative to the picture's width and height, origin at the top left. Keys: "
    '"legs": every leg that reaches the ground, from left to right, each {"hip": where the leg '
    'joins the body (inside a coat or skirt: the true hip), "hem": the lowest point of clothing '
    'covering this leg or null, "foot": the middle of the foot or shoe, "width": thickness of '
    'the leg in the units of x}; "tail": null, or {"base": where the tail leaves the body, '
    '"outline": 8 to 14 points around the whole tail only}; "eyes": each {"centre": point, '
    '"radius": in the units of x}. Optional keys, only when the character has them (otherwise '
    'omit the key): "ears": each ear of an animal, each {"root": where the ear joins the head, '
    '"outline": 8 to 14 points around the whole ear}; "trunk": {"root": where the trunk leaves '
    'the face, "tip": the end of the trunk, "outline": 10 to 16 points around the whole trunk, '
    '"mouth": the middle of the mouth}.'
)


def _aircraft_model(turnaround: bytes, model: bytes) -> bytes:
    row = Image.open(io.BytesIO(turnaround))
    side = board._side_view(board._erase_numbers(row, 5))
    size = Image.open(io.BytesIO(model)).size
    clean = Image.open(io.BytesIO(side)).resize(size, Image.Resampling.LANCZOS)
    out = io.BytesIO()
    clean.save(out, format="PNG")
    return out.getvalue()


class GeminiDrawingDesigner(Adapter):
    one_board = False  # True: model + turnaround + states come from one picture, not three
    # Takes a board that was paid for and then not used, so it can be looked at (local runs).
    keep: Callable[[str, bytes], None] | None = None

    def sheets(
        self, cut_png: bytes, *, kind: str,
        accept: Callable[[str, bytes], bool] = lambda name, found: True,
        skip: frozenset[str] = frozenset(),
        bends: bool = False,
    ) -> dict[str, bytes]:
        """The character sheet of a living subject: the model, then the sheets drawn from it.
        Empty without a model; any other sheet that fails is left out. The sheets named in
        ``skip`` are never asked for (a subject whose motion is worked out by code). ``bends``
        says the story has a person bend down: its one board then holds a band of three
        bending poses too (the ``bend`` sheet), in the same picture, with no call more."""

        run = "sheet-" + hashlib.sha256(cut_png).hexdigest()[:32]
        if kind == "train":
            return self._train_sheets(cut_png, run, accept)
        # A person's model is drawn on its own first (two separate legs, see PERSON_MODEL_SHEET);
        # its states come from that model afterwards, so the one-call board never replaces it.
        if kind != "person" and self.one_board and (
            kind in _STATE_WORDS or kind in _MADE_STATES or kind == "fish"
        ):
            if kind == "bicycle":
                whole = self._bicycle_board(cut_png, run, accept)
            elif kind == "fish":
                # The owner's fish board is the whole of the paid work: two calls, never more.
                return self._fish_board(cut_png, run, accept)
            else:
                whole = self._board_all(cut_png, kind, run, accept)
            if "model" in whole:  # one call drew the model, turnaround and states; the rest follow
                found = {name: data for name, data in whole.items() if name not in skip}
                for name, (aspect, words) in sheet_instructions(kind).items():
                    if name in found or name in skip:
                        continue
                    picture = self._sheet(found["model"], name, words, aspect, run, accept)
                    if picture is not None:
                        found[name] = picture
                return found
        name, aspect, words = PERSON_MODEL_SHEET if kind == "person" else MODEL_SHEET
        model = self._sheet(cut_png, name, words, aspect, run, accept)
        if model is None:
            return {}
        found = {name: model}
        if self.one_board and kind in _STATE_WORDS:
            drawn = self._board(model, kind, run, accept, bends=bends and kind == "person")
            found.update({name: data for name, data in drawn.items() if name not in skip})
        for name, (aspect, words) in sheet_instructions(kind).items():
            if name in found or name in skip:
                continue
            picture = self._sheet(model, name, words, aspect, run, accept)
            if picture is not None:
                found[name] = picture
                if kind == "aircraft" and name == "turnaround":
                    clean = _aircraft_model(picture, model)
                    if not accept("model", clean):
                        return {}
                    model = found["model"] = clean
            elif kind == "aircraft" and name == "turnaround":
                return {}
        return found

    def person(
        self, who: str, *, style: bytes | None = None,
        accept: Callable[[bytes], bool] = lambda found: True,
    ) -> bytes | None:
        """A new companion drawn from fixed words, in the style of ``style``, one of the
        library's own companions: nothing of the child is sent."""

        words = COMPANION_STILL.format(who=who)
        run = "person-" + hashlib.sha256(who.encode("utf-8") + (style or b"")).hexdigest()[:32]
        for attempt in range(ATTEMPTS):
            try:
                picture = as_png(*(
                    self.client.compose(words, aspect="3:4", run=run, attempt=attempt)
                    if style is None else
                    self.client.redraw(
                        style, _LIKE + words, run=run, aspect="3:4", attempt=attempt,
                    )
                ))
            except RetryablePaintingError:
                continue
            except Exception:  # noqa: BLE001 - never log provider data
                _LOG.warning("gemini_person_unavailable")
                return None
            if accept(picture):
                return picture
        return None

    def walk(
        self, still_png: bytes, *, accept: Callable[[bytes], bool] = lambda found: True,
    ) -> bytes | None:
        """The walk sheet of a companion from its still library picture."""

        run = "walk-" + hashlib.sha256(still_png).hexdigest()[:32]
        return self._sheet(
            still_png, "walk", COMPANION_WALK, "16:9", run, lambda _, found: accept(found),
        )

    def skeleton(self, still_png: bytes) -> dict[str, Any] | None:
        """The joints of a standing side view, which code checks and moves."""

        run = "joints-" + hashlib.sha256(still_png).hexdigest()[:32]
        try:
            return self.client.read(still_png, JOINTS, run=run)
        except Exception:  # noqa: BLE001 - never log provider data; code finds the legs
            _LOG.warning("gemini_joints_unavailable")
            return None

    def _train_sheets(
        self, cut_png: bytes, run: str, accept: Callable[[str, bytes], bool],
    ) -> dict[str, bytes]:
        """A train's sheets from two boards. Board 1 (from the child's picture) gives the
        turnaround; board 2 (from its three-quarter front alone) gives a fresh side view, the
        ``model``, and the ``smoke`` sheet of its two smoke states. When board 2 fails the side
        view of board 1 is the model, so the video never shows the child's strokes."""

        (_one, first_words, aspect), (_two, side_words, _aspect) = TRAIN_STAGES
        first = self._sheet(
            cut_png, "board", first_words, aspect, run, lambda _name, found: (
                board.split_all(found) is not None and 2 not in board.traced_figures(
                    found, cut_png)),
        )
        cut = board.split_all(first) if first is not None else None
        if cut is None:
            return {}
        found: dict[str, bytes] = {}
        if accept("turnaround", cut["turnaround"]):
            found["turnaround"] = cut["turnaround"]
        stage_two = board.figure_png(cut["turnaround"], 1, 5)
        second = self._sheet(
            stage_two, "side", side_words, aspect, run + "-side", lambda _name, picture: (
                (side := board.split_side(picture)) is not None
                and accept("model", side["model"])),
        )
        side = board.split_side(second) if second is not None else None
        if side is not None:
            found["model"] = side["model"]
            if accept("smoke", side["smoke"]):
                found["smoke"] = side["smoke"]
        else:
            _LOG.warning("gemini_train_side_fallback")
            if not accept("model", cut["model"]):
                return {}
            found["model"] = cut["model"]
        return found

    def _bicycle_board(
        self, cut_png: bytes, run: str, accept: Callable[[str, bytes], bool],
    ) -> dict[str, bytes]:
        """A bicycle's model, turnaround and motion sheets from the owner's two-call board:
        call 1 draws two numbered bands (the turnaround, figures 1 to 5, and four poses,
        figures 6 to 9), call 2 (an edit) redraws 3 and 6 to 9 as a clearly different bicycle
        and keeps 1, 2, 4, 5. Two paid calls at most, never more. A call 2 that fails or does
        not cut into the two bands leaves the board of call 1, which is already a whole board.
        The model is the side view, figure 3."""

        def cuts(found: bytes) -> bool:
            return board.split_bicycle(found) is not None

        picture = self._sheet(
            cut_png, "board", board.BICYCLE_BOARD_WORDS, board.BOARD_ALL_ASPECT, run,
            lambda _name, found: cuts(found), attempts=1,  # one paid call, never a retry
        )
        if picture is None:
            return {}
        edited = self._sheet(
            picture, "board-redraw", board.BICYCLE_REDRAW_WORDS, board.BOARD_ALL_ASPECT,
            run + "-redraw", lambda _name, found: cuts(found), attempts=1,
        )
        if edited is None:
            _LOG.warning("gemini_bicycle_board_redraw_kept_first_board")
        else:
            picture = edited
        cut = board.split_bicycle(picture)
        if cut is None:
            return {}
        cut[SUBJECT_MOTION["bicycle"]] = cut.pop("states")
        if not all(accept(name, sheet) for name, sheet in cut.items()):
            return {}
        return cut

    def _fish_board(
        self, cut_png: bytes, run: str, accept: Callable[[str, bytes], bool],
    ) -> dict[str, bytes]:
        """A swimmer's model, turnaround and states from the owner's two-call fish board: call 1
        draws two numbered bands (five views, figures 1 to 5, and two poses, figures 6 and 7),
        call 2 (an edit) redraws figure 3, the side view that is the model, and keeps the rest.
        Two paid calls at most. A call 2 that fails or does not cut into the two bands leaves the
        board of call 1, which is already a whole board (the bicycle board's pattern). Band 1
        is the turnaround, the side view (figure 3) the model, the states row the side view with
        the two poses."""

        def cuts(found: bytes) -> bool:
            return board.split_all(found) is not None

        picture = self._sheet(
            cut_png, "board", board.FISH_BOARD_WORDS, board.BOARD_ALL_ASPECT, run,
            lambda _name, found: cuts(found), attempts=1,  # one paid call, never a retry
        )
        if picture is None:
            return {}
        edited = self._sheet(
            picture, "board-redraw", board.FISH_REDRAW_WORDS, board.BOARD_ALL_ASPECT,
            run + "-redraw", lambda _name, found: cuts(found), attempts=1,
        )
        if edited is None:
            _LOG.warning("gemini_fish_board_redraw_kept_first_board")
        else:
            picture = edited
        cut = board.split_all(picture)
        if cut is None or not all(accept(name, sheet) for name, sheet in cut.items()):
            return {}
        return cut

    def _board_all(
        self, cut_png: bytes, kind: str, run: str, accept: Callable[[str, bytes], bool],
    ) -> dict[str, bytes]:
        """The model, turnaround and states sheets cut from ONE picture drawn from the cut-out
        (one Gemini call instead of three). Empty when the picture has not the bands asked
        (two for a living character, three for a made thing) or a cut is not accepted: the caller
        then asks the sheets one by one."""

        made = kind in _MADE_STATES
        words = board.board_all_words(
            _MADE_STATES[kind] if made else _PAIR_WORDS[kind], made=made)
        drawn: list[bytes] = []

        def whole(_name: str, found: bytes) -> bool:
            drawn[:] = [found]
            if board.split_all(found, made=made) is None:
                _LOG.warning("gemini_board_all_not_split")
                return False
            traced = [] if made else board.traced_figures(found, cut_png)
            if traced:
                _LOG.warning("gemini_board_all_traced figures=%s", ",".join(map(str, traced)))
            return not traced

        picture = self._sheet(cut_png, "board", words, board.BOARD_ALL_ASPECT, run, whole)
        if picture is None and drawn and self.keep is not None:
            self.keep("board-all", drawn[-1])  # paid for, so it can be looked at
        cut = board.split_all(picture, made=made) if picture is not None else None
        if cut is not None and kind == "aircraft":
            cut["model"] = _aircraft_model(cut["turnaround"], cut["model"])
        if cut is not None and made:  # band 3 is the thing's own motion sheet
            cut[SUBJECT_MOTION[kind]] = cut.pop("states")
        if cut is None or not all(accept(name, sheet) for name, sheet in cut.items()):
            return {}
        return cut

    def _board(
        self, model: bytes, kind: str, run: str, accept: Callable[[str, bytes], bool],
        *, bends: bool = False,
    ) -> dict[str, bytes]:
        """The turnaround, states and walk sheets cut from ONE picture (one Gemini call instead
        of three). Empty when the picture has not exactly four bands or a cut is not accepted:
        the caller then asks for the missing sheets one by one. With ``bends`` the same picture
        is asked for a fifth band, the three poses of bending down (the ``bend`` sheet); a
        board that comes without it is kept as it is, and the bending is then done by code."""

        # A person's board keeps the two-legs rule its own turnaround sheet is asked with.
        legs = _PERSON_LEGS if kind == "person" else ""
        rules = _WALK_RULES[kind] if kind == "person" else "Only the legs change place. "
        words = board.board_words(
            _STATE_WORDS[kind], rules + legs + _WALK_WORDS[kind],
            board.BEND_WORDS if bends else "", clean=kind != "person")
        drawn: list[bytes] = []

        def bands(_name: str, found: bytes) -> bool:
            drawn[:] = [found]
            return board.split(found, bend=bends) is not None

        picture = self._sheet(model, "board", words, board.BOARD_ASPECT, run, bands)
        cut = board.split(picture, bend=bends) if picture is not None else None
        kept = {name: sheet for name, sheet in (cut or {}).items() if accept(name, sheet)}
        if drawn and (cut is None or len(kept) < len(cut)):
            _LOG.warning(
                "gemini_board_not_used split=%s lost=%s", cut is not None,
                ",".join(sorted(set(cut or {}) - set(kept))) or "all",
            )
            if self.keep is not None:
                self.keep("board", drawn[-1])
        return kept

    def _sheet(
        self, source: bytes, name: str, words: str, aspect: str, run: str,
        accept: Callable[[str, bytes], bool], attempts: int = ATTEMPTS,
    ) -> bytes | None:
        for attempt in range(attempts):
            try:
                picture = as_png(*self.client.redraw(
                    source, words, run=run, aspect=aspect,
                    attempt=attempt,
                ))
            except RetryablePaintingError:
                continue
            except Exception:  # noqa: BLE001 - never log provider data; code moves the cut
                _LOG.warning("gemini_sheet_unavailable sheet=%s", name)
                return None
            if accept(name, picture):
                return picture
            _LOG.warning("gemini_sheet_rejected sheet=%s attempt=%d", name, attempt)
        return None

    def design(
        self, cut_png: bytes, *, accept: Callable[[bytes], bool] = lambda found: True,
    ) -> bytes | None:
        """The first clean redraw of a road vehicle that ``accept`` keeps, or ``None``.
        ``cut_png`` must be the cut subject alone on white."""

        run = "redraw-" + hashlib.sha256(cut_png).hexdigest()[:32]
        for attempt in range(ATTEMPTS):
            try:
                found = as_png(*self.client.redraw(cut_png, INSTRUCTION, run=run, attempt=attempt))
            except RetryablePaintingError:
                continue
            except Exception:  # noqa: BLE001 - never log provider data; the cut is kept
                _LOG.warning("gemini_redraw_unavailable")
                return None
            if accept(found):
                return found
            _LOG.warning("gemini_redraw_not_faithful attempt=%d", attempt)
        return None

    def views(
        self, cut_png: bytes, *, accept: Callable[[bytes], bool] = lambda found: True,
        only: Collection[str] | None = None,
    ) -> dict[str, bytes]:
        """The other sides of the same road vehicle. A view that fails is left out; like
        ``design`` it is sent the cut alone on white."""

        run = "views-" + hashlib.sha256(cut_png).hexdigest()[:32]
        found: dict[str, bytes] = {}
        for number, (name, instruction) in enumerate(VIEWS.items()):
            if only is not None and name not in only:
                continue
            try:
                picture = as_png(*self.client.redraw(cut_png, instruction, run=run, attempt=number))
            except Exception:  # noqa: BLE001 - never log provider data; the side view serves
                _LOG.warning("gemini_view_unavailable view=%s", name)
                continue
            if accept(picture):
                found[name] = picture
        return found

    def wagon(
        self, cut_png: bytes, *, kind: str, accept: Callable[[bytes], bool],
    ) -> bytes | None:
        """Ask for a single matching wagon using the cut locomotive alone."""
        if kind not in ("train", "high_speed_train"):
            return None
        carriage = (
            "a low, streamlined passenger carriage with small black rail wheels and windows"
            if kind == "high_speed_train"
            else "a short wooden freight wagon with two visible dark rail wheels"
        )
        prompt = (
            f"Draw only {carriage} for this locomotive. Use the same palette as the cut "
            "drawing, with tidy outlines and even crayon fill in a child-like look. Exact side "
            "view, whole wagon centred with white margin. Keep the wheels on one level. "
            "Plain pure white background. No locomotive, other carriages, track, shadow, "
            "smoke, scenery, text, sticker outline or border."
        )
        run = "wagon-" + hashlib.sha256(cut_png + kind.encode()).hexdigest()[:32]
        for attempt in range(ATTEMPTS):
            try:
                picture = as_png(*self.client.redraw(cut_png, prompt, run=run, attempt=attempt))
            except RetryablePaintingError:
                continue
            except Exception:  # noqa: BLE001 - the library wagon serves
                _LOG.warning("gemini_wagon_unavailable")
                return None
            if accept(picture):
                return picture
        return None


class GeminiRideScenery(Adapter):
    """The painted places of a ride story, from fixed words only. Painted once per process."""

    def __init__(self, client: GeminiClient):
        super().__init__(client)
        self._painted: dict[str, bytes] = {}
        self._places: dict[str, bytes] = {}

    def places(self, names: Collection[str]) -> dict[str, bytes]:
        """The named places of a walker's story, each painted once per process."""

        missing = [name for name in names if name not in self._places]
        if missing:
            self._places.update(self.paint_places(missing))
        return {name: self._places[name] for name in names if name in self._places}

    def plates(self, only: Collection[str] | None = None) -> dict[str, bytes]:
        for number, (name, (instruction, aspect)) in enumerate(SCENERY.items()):
            if name in self._painted or (only is not None and name not in only):
                continue
            try:
                self._painted[name] = as_png(*self.client.compose(
                    instruction, aspect=aspect, run="ride-scenery-v1", attempt=number,
                ))
            except Exception:  # noqa: BLE001 - never log provider data; code draws instead
                _LOG.warning("gemini_scenery_unavailable plate=%s", name)
        return dict(self._painted)

    def paint_places(self, names: Collection[str]) -> dict[str, bytes]:
        """Paints the named places of a walker's story; ``places`` and the saved-picture cache
        keep them."""

        found: dict[str, bytes] = {}
        for number, (name, words) in enumerate(WALKER_SCENERY.items()):
            if name not in names:
                continue
            try:
                found[name] = as_png(*self.client.compose(
                    words + " " + _PLACE_STYLE, aspect="16:9", run="walker-places-v1",
                    attempt=number,
                ))
            except Exception:  # noqa: BLE001 - never log provider data; code draws instead
                _LOG.warning("gemini_scenery_unavailable plate=%s", name)
        return found


__all__ = [
    "ATTEMPTS", "SCENERY",
    "SHEET_SHAPES", "STATE_NAMES", "SUBJECT_MOTION", "TRAIN_BOARD_WORDS", "TRAIN_SIDE_WORDS",
    "TRAIN_STAGES", "GeminiDrawingDesigner", "GeminiRideScenery",
    "sheet_instructions",
]
