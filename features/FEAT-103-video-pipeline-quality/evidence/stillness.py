"""How long the picture of a finished video stands still, per scene. Reads only.

Run from the folder holding ``butterfly.mp4`` (FEAT-101 second video); needs ffmpeg and Pillow.
"""

import shutil
import subprocess

from PIL import Image, ImageChops

WIDTH, HEIGHT, RATE = 320, 180, 5
STARTS = (0, 9.6, 19.4, 29.3, 39.6, 48.8)


def main() -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    raw = subprocess.run(
        [ffmpeg, "-v", "error", "-i", "butterfly.mp4", "-vf", f"fps={RATE},scale={WIDTH}:{HEIGHT}",
         "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True, check=True,
    ).stdout
    size = WIDTH * HEIGHT
    frames = [
        Image.frombytes("L", (WIDTH, HEIGHT), raw[i * size:(i + 1) * size])
        .crop((0, 0, WIDTH, int(HEIGHT * 0.82)))  # without the captions
        for i in range(len(raw) // size)
    ]
    moved = []
    for before, after in zip(frames, frames[1:]):
        changed = ImageChops.difference(before, after).point(lambda v: 255 if v > 25 else 0)
        moved.append(changed.histogram()[255] / (changed.width * changed.height))
    for scene, (start, end) in enumerate(zip(STARTS, STARTS[1:]), start=1):
        part = moved[int(start * RATE) + 3:int(end * RATE) - 3]  # without the turn between scenes
        still = sum(share < 0.002 for share in part) / len(part)
        print(f"scene {scene}: {start}-{end}s still {still:.0%}, changed {sum(part) / len(part):.2%}")


if __name__ == "__main__":
    main()
