"""Turns the 4x Blender renders (blender_npc.py) into pixel-art sprites.

Downscales 4x, makes alpha hard, maps every colour onto one shared palette (taken from the idle frame, so all
frames match) and draws a 1 px dark outline around the silhouette.
    python Tools/story_art/pixelate.py <raw_dir> <out_dir>
    python Tools/story_art/pixelate.py --scene <render.png> <out.png>   # opaque background, no outline
"""
import os
import sys

from PIL import Image

SCALE = 4
OUTLINE = (38, 28, 40, 255)
COLORS = 48


def downscale(path):
    im = Image.open(path).convert("RGBA")
    w, h = im.size[0] // SCALE, im.size[1] // SCALE
    src = im.load()
    out = Image.new("RGBA", (w, h))
    dst = out.load()
    for y in range(h):
        for x in range(w):
            r = g = b = a = 0
            for dy in range(SCALE):
                for dx in range(SCALE):
                    pr, pg, pb, pa = src[x * SCALE + dx, y * SCALE + dy]
                    r += pr * pa; g += pg * pa; b += pb * pa; a += pa
            n = SCALE * SCALE
            if a / n < 110:
                dst[x, y] = (0, 0, 0, 0)
            else:
                dst[x, y] = (r // a, g // a, b // a, 255)
    return out


def outline(im):
    px = im.load()
    w, h = im.size
    solid = [[px[x, y][3] > 0 for x in range(w)] for y in range(h)]
    for y in range(h):
        for x in range(w):
            if solid[y][x]:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and solid[ny][nx]:
                    px[x, y] = OUTLINE
                    break
    return im


def main(raw_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    names = sorted(f for f in os.listdir(raw_dir) if f.endswith(".png"))
    small = {n: downscale(os.path.join(raw_dir, n)) for n in names}
    # One palette for all frames, built from every frame together.
    sheet = Image.new("RGB", (sum(i.size[0] for i in small.values()), max(i.size[1] for i in small.values())), (255, 0, 255))
    x = 0
    for im in small.values():
        sheet.paste(im.convert("RGB"), (x, 0), im)
        x += im.size[0]
    palette = sheet.quantize(COLORS, method=Image.Quantize.MEDIANCUT)
    for n, im in small.items():
        q = im.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE).convert("RGBA")
        q.putalpha(im.getchannel("A"))
        outline(q).save(os.path.join(out_dir, n))
        print("wrote", n, q.size)


def illustration(src, dst, factor=2, colors=20, outline_px=2):
    """Pixel illustration in the style of Aytac's Aysel: 2x downscale, flat colour bands, thick dark outline."""
    im = Image.open(src).convert("RGBA")
    w, h = im.size[0] // factor, im.size[1] // factor
    small = im.resize((w, h), Image.Resampling.BOX)
    alpha = small.getchannel("A").point(lambda a: 255 if a > 120 else 0)
    flat = small.convert("RGB").quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGBA")
    flat.putalpha(alpha)
    for _ in range(outline_px):
        flat = outline(flat)
    flat.save(dst)
    print("wrote", dst, flat.size)


def scene(src, dst, colors=56):
    im = Image.open(src).convert("RGB")
    small = im.resize((im.size[0] // SCALE, im.size[1] // SCALE), Image.Resampling.BOX)
    small.quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB").save(dst)
    print("wrote", dst, small.size)


if __name__ == "__main__":
    if sys.argv[1] == "--illustration":
        illustration(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "--scene":
        scene(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[1], sys.argv[2])
