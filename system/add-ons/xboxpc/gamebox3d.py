#!/usr/bin/env python3
"""A 3D game case for Batocera's Xbox PC list, drawn from a game's cover.

Black case: the Xbox PC logo in a header with a thin green line under it,
the cover in a thin black frame, and on the spine the stacked logo, a
green divider and the game's name. Turned so the spine shows, with a
gloss and a floor shadow, on a see-through background.

  gamebox3d.py <cover image> <game name> <output.png>

Needs Pillow (Python's picture library). Exit code 3 when it's missing.
"""
import glob
import os
import sys

FILES = os.environ.get("XBOXPC_HOME", "/userdata/system/add-ons/xboxpc")
GREEN = (16, 124, 16)
HB, LINE, MARGIN = 96, 6, 6   # header height, green line, cover frame
FW, SW = 600, 86               # front width, spine width
# the front fits Microsoft's tall covers (2:3) exactly, so the whole cover shows
FH = HB + LINE + 2 * MARGIN + round((FW - 2 * MARGIN) * 3 / 2)


def font(size):
    from PIL import ImageFont
    names = ("DejaVuSans-Bold", "LiberationSans-Bold", "NotoSans-Bold", "FreeSansBold", "Ubuntu-B")
    found = []
    for pattern in ("/usr/share/fonts/**/*.ttf", "/usr/share/fonts/**/*.otf", "/userdata/system/.fonts/**/*.ttf"):
        found += glob.glob(pattern, recursive=True)
    for want in names:
        for f in found:
            if os.path.basename(f).startswith(want):
                return ImageFont.truetype(f, size)
    bold = [f for f in found if "bold" in f.lower() and "italic" not in f.lower() and "oblique" not in f.lower()]
    if bold or found:
        return ImageFont.truetype((bold or found)[0], size)
    return ImageFont.load_default()


def perspective_coeffs(dst, src):
    # solve the 8 perspective coefficients without numpy (Gaussian elimination)
    rows = []
    for (x, y), (X, Y) in zip(dst, src):
        rows.append([x, y, 1, 0, 0, 0, -X * x, -X * y, X])
        rows.append([0, 0, 0, x, y, 1, -Y * x, -Y * y, Y])
    n = 8
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(rows[r][i]))
        rows[i], rows[piv] = rows[piv], rows[i]
        for r in range(n):
            if r != i:
                f = rows[r][i] / rows[i][i]
                rows[r] = [a - f * b for a, b in zip(rows[r], rows[i])]
    return [rows[i][8] / rows[i][i] for i in range(n)]


def make(cover_path, title, out_path):
    from PIL import Image, ImageDraw, ImageFilter, ImageChops

    logo = Image.open(os.path.join(FILES, "xboxpc.png")).convert("RGBA")
    stacked = Image.open(os.path.join(FILES, "xboxpc-stacked.png")).convert("RGBA")
    cover = Image.open(cover_path).convert("RGB")

    # front: header, green line, cover (cropped to fill, centred)
    front = Image.new("RGB", (FW, FH), (8, 8, 9))
    fd = ImageDraw.Draw(front)
    lg = logo.copy()
    lg.thumbnail((FW - 200, HB - 28), Image.LANCZOS)
    front.paste(lg, ((FW - lg.width) // 2, (HB - lg.height) // 2), lg)
    fd.rectangle([0, HB, FW, HB + LINE], fill=GREEN)
    cw, ch = FW - 2 * MARGIN, FH - HB - LINE - 2 * MARGIN
    scale = max(cw / cover.width, ch / cover.height)
    c = cover.resize((max(cw, int(cover.width * scale)), max(ch, int(cover.height * scale))), Image.LANCZOS)
    # a cover taller than the front loses its bottom, not its top, where
    # titles and logos usually are; a wider one is trimmed evenly at the sides
    left, top = (c.width - cw) // 2, 0
    front.paste(c.crop((left, top, left + cw, top + ch)), (MARGIN, HB + LINE + MARGIN))
    fd.rectangle([MARGIN, HB + LINE + MARGIN, FW - MARGIN - 1, FH - MARGIN - 1], outline=(30, 30, 32), width=2)

    # spine, drawn lying down, then stood up: stacked logo upright at the top
    # the spine lies along x here (x = top to bottom once stood up): a header
    # as tall as the front's, the green line at the same height, then the name
    sp = Image.new("RGB", (FH, SW), (10, 10, 11))
    sd = ImageDraw.Draw(sp)
    mark = stacked.rotate(90, expand=True)
    mark.thumbnail((HB - 16, SW - 18), Image.LANCZOS)
    sp.paste(mark, ((HB - mark.width) // 2, (SW - mark.height) // 2), mark)
    sd.rectangle([HB, 0, HB + LINE - 1, SW], fill=GREEN)
    divider = HB + LINE
    name = " ".join("  ".join(title.upper().split()))
    f = font(30)
    room = FH - divider - 48
    while f.size > 14 and sd.textlength(name, font=f) > room:
        f = font(f.size - 2)
    if sd.textlength(name, font=f) > room:
        while name and sd.textlength(name + "…", font=f) > room:
            name = name[:-1]
        name = name.rstrip() + "…"
    sd.text((divider + 34, SW / 2), name, font=f, fill=(235, 235, 235), anchor="lm")
    spine = sp.rotate(-90, expand=True)

    H = FH * 1000 / 850                      # the front's left edge on the canvas
    CW, CH = 900, int(70 + H + 110)
    FQ = [(250, 70), (800, 125), (800, 125 + H * 0.88), (250, 70 + H)]
    SQ = [(150, 100), (250, 70), (250, 70 + H), (150, 100 + H * 0.935)]

    def warp(im, quad):
        w, h = im.size
        co = perspective_coeffs(quad, [(0, 0), (w, 0), (w, h), (0, h)])
        return im.convert("RGBA").transform((CW, CH), Image.PERSPECTIVE, tuple(co), Image.BICUBIC)

    canvas = Image.new("RGBA", (CW, CH))
    shadow = Image.new("L", (CW, CH))
    b = 70 + H
    ImageDraw.Draw(shadow).polygon([(150, b - 35), (250, b), (800, 125 + H * 0.88), (860, b - 30), (300, b + 40)], fill=150)
    shadow = shadow.filter(ImageFilter.GaussianBlur(22))
    canvas.paste(Image.new("RGBA", (CW, CH), (0, 0, 0, 255)), (0, 0), shadow)
    s = warp(spine, SQ)
    r, g, b, a = s.split()
    dim = lambda ch: ch.point(lambda v: int(v * 0.72))
    canvas.alpha_composite(Image.merge("RGBA", (dim(r), dim(g), dim(b), a)))
    fr = warp(front, FQ)
    canvas.alpha_composite(fr)

    # gloss across the front: two soft diagonal bands
    gloss = Image.new("L", (CW, CH))
    gd = ImageDraw.Draw(gloss)
    for centre, width, strength in ((760, 170, 40), (1010, 40, 26)):
        for k in range(-width, width + 1, 4):
            v = int(strength * (1 - abs(k) / width))
            c0 = centre + k
            # line where x*0.9 + y*0.55 == c0
            gd.line([(c0 / 0.9, 0), (0, c0 / 0.55)], fill=v, width=5)
    gloss = gloss.filter(ImageFilter.GaussianBlur(6))
    gloss = ImageChops.multiply(gloss, fr.split()[3])
    canvas.alpha_composite(Image.merge("RGBA", (Image.new("L", (CW, CH), 255),) * 3 + (gloss,)))
    ImageDraw.Draw(canvas).line([(250, 70), (250, 70 + H)], fill=(70, 70, 75, 255), width=2)

    canvas = canvas.resize((CW * 2 // 3, CH * 2 // 3), Image.LANCZOS)
    tmp = out_path + ".tmp.png"
    canvas.save(tmp, optimize=True)
    os.replace(tmp, out_path)


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("need Pillow")
        return 3
    make(sys.argv[1], sys.argv[2], sys.argv[3])
    return 0


if __name__ == "__main__":
    sys.exit(main())
