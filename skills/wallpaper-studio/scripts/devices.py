"""Original, front-facing device mockups. Input is the complete, already framed screen."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat


RATIOS = {"phone": 9 / 19.5, "tablet": 4 / 3, "laptop": 16 / 10,
          "fold": 9 / 10, "watch": 4 / 5, "monitor": 16 / 9}

# All geometry is in 1/1000 of the device width. Viewport is (x, y, width, radius).
_VIEW = {"phone": (39, 32, 922, 133), "tablet": (18, 18, 964, 22),
         "fold": (18, 18, 964, 32), "watch": (60, 370, 816, 225),
         "monitor": (12, 12, 976, 2), "laptop": (86, 12, 828, 12)}
_HEIGHT = {"phone": 2062, "tablet": 759, "fold": 1107, "watch": 1760,
           "laptop": 595, "monitor": 754}
_STEEL = [(0, 120), (.018, 250), (.06, 150), (.18, 239), (.34, 110),
          (.51, 202), (.74, 119), (.88, 244), (.98, 164), (1, 81)]
_CHROME = [(0, 94), (.045, 206), (.1, 254), (.18, 185), (.38, 235),
           (.61, 193), (.84, 230), (.93, 108), (.98, 210), (1, 93)]
_BLACK = (8, 9, 12)


def _metal(w, h, stops, horizontal):
    """A cool neutral ramp, keeping narrow specular reflections crisp."""
    x, values = zip(*stops)
    g = np.interp(np.linspace(0, 1, w if horizontal else h), x, values)
    rgb = np.clip(np.stack([g - 2, g, g + 3], axis=1), 0, 255).astype('uint8')
    strip = rgb[None, :, :] if horizontal else rgb[:, None, :]
    return Image.fromarray(strip).resize((w, h), Image.Resampling.NEAREST)


class _Body:
    def __init__(self, width, kind):
        self.s = width / 1000
        self.im = Image.new("RGBA", (width, round(_HEIGHT[kind] * self.s)))

    def area(self, coords):
        return tuple(round(c * self.s) for c in coords)

    def shape(self, coords, radius, paint, across=False):
        x, y, right, bottom = self.area(coords)
        w, h = right - x, bottom - y
        if min(w, h) < 1:
            return
        r = round(radius * self.s)
        box = (x, y, right - 1, bottom - 1)
        if isinstance(paint, tuple):
            ImageDraw.Draw(self.im).rounded_rectangle(box, radius=r, fill=paint)
            return
        fill = _metal(w, h, paint, across) if isinstance(paint, list) else paint
        mask = Image.new("L", (w, h))
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
        self.im.paste(fill, (x, y), mask)

    def rim(self, bounds, radius, layers):
        x, y, right, bottom = bounds
        for inset, paint, *direction in layers:
            self.shape((x + inset, y + inset, right - inset, bottom - inset),
                       max(0, radius - inset), paint, *direction)

    def phone(self):
        for x, y, depth in ((0, 357, 86), (0, 553, 151), (0, 746, 151), (986, 541, 239)):
            self.rim((x, y, x + 14, y + depth), 6, [(0, (75, 76, 75)), (1, _CHROME, True)])
        self.rim((7, 0, 993, 2062), 164, [
            (0, (62, 63, 62)), (1.6, _STEEL), (5, _CHROME, True),
            (8, _STEEL), (11, (48, 49, 49)), (13, _BLACK)])
        for x in (8, 982):
            for y in (240, 1822):
                self.shape((x, y, x + 10, y + 6), 0, (100, 101, 101))
        self.shape((412, 13, 588, 18), 2, (36, 38, 39))

    def tablet(self):
        self.rim((0, 0, 1000, 759), 39, [(0, _STEEL), (3, (53, 54, 56)), (5, _BLACK)])
        self.shape((496, 5, 504, 13), 4, (27, 31, 42))

    def fold(self):
        self.rim((0, 0, 1000, 1107), 48, [(0, _STEEL), (3, _CHROME, True), (5, _BLACK)])
        for y in (0, 1102):
            self.shape((490, y, 510, y + 5), 2, (51, 52, 57))

    def watch(self):
        strap = [(0, 181), (.035, 234), (.14, 242), (.4, 237), (.86, 228),
                 (.975, 223), (1, 175)]
        self.shape((123, 0, 813, 1760), 92, strap, True)
        self.shape((94, 240, 842, 1520), 85, strap, True)
        self.shape((894, 546, 998, 759), 43, _CHROME, True)
        for y in range(564, 744, 8):
            self.shape((960, y, 996, y + 3), 2, (111, 112, 115))
        self.shape((925, 870, 965, 1130), 19, _STEEL)
        self.rim((0, 310, 936, 1450), 280, [
            (0, (105, 109, 114)), (3, _STEEL), (9, _CHROME, True),
            (24, _STEEL), (28, (87, 89, 91)), (32, (22, 23, 24)), (36, _BLACK)])

    def monitor(self):
        self.shape((373, 522, 627, 744), 5,
                   [(0, 93), (.25, 154), (.44, 210), (.77, 224), (.94, 209), (1, 168)])
        self.shape((372, 738, 628, 754), 3,
                   [(0, 134), (.08, 192), (.25, 239), (.35, 218), (.81, 194), (1, 99)])
        self.rim((0, 0, 1000, 578), 11, [(0, _STEEL), (1.5, (41, 41, 43)), (3, _BLACK)])

    def laptop(self):
        self.rim((74, 0, 926, 558), 23, [(0, _STEEL), (2, (46, 46, 46)), (3, _BLACK)])
        self.shape((75, 531, 925, 557), 0,
                   [(0, 10), (.45, 13), (.64, 26), (.89, 21), (1, 7)])
        for x in (53, 878):
            self.shape((x, 584, x + 69, 595), 6, (46, 46, 49))
        self.shape((0, 552, 1000, 591), 18,
                   [(0, 241), (.49, 207), (.71, 153), (.89, 125), (1, 95)])
        self.shape((0, 552, 1000, 572), 3,
                   [(0, 135), (.006, 239), (.015, 168), (.04, 200), (.41, 228),
                    (.79, 210), (.95, 188), (.984, 160), (.995, 234), (1, 128)], True)
        self.shape((0, 552, 1000, 553.5), 1, (243, 244, 245))
        self.shape((424, 552, 576, 563), 6,
                   [(0, 116), (.08, 229), (.65, 251), (.93, 227), (1, 95)], True)


@lru_cache(maxsize=48)
def _font(size, bold):
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    names = ([fonts / "seguisb.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]
             if bold else [fonts / "segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"])
    for path in names:
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def _ink(im, coords):
    tile = im.crop(coords).convert("L").resize((32, 16), Image.Resampling.BOX)
    return (18, 21, 26) if ImageStat.Stat(tile).mean[0] > 153 else (255, 255, 255)


def _status(draw, x, y, size, ink):
    """Signal, wireless network and battery. Total width about six units."""
    for i in range(4):
        left = x + size * .37 * i
        draw.rounded_rectangle((left, y - size * (.27 + .24 * i),
                                left + size * .26, y), size * .08, fill=ink)
    cx = x + size * 2.66
    for k in (.61, .98):
        r = size * k
        draw.arc((cx - r, y - r, cx + r, y + r), 222, 318,
                 fill=ink, width=max(1, round(.18 * size)))
    r = .23 * size
    draw.pieslice((cx - r, y - r, cx + r, y + r), 218, 322, fill=ink)
    bx = x + 3.90 * size
    draw.rounded_rectangle((bx, y - size, bx + 2 * size, y), .18 * size,
                           outline=ink, width=max(1, round(.1 * size)))
    draw.rectangle((bx + .19 * size, y - .8 * size, bx + 1.75 * size, y - .2 * size), ink)
    draw.rectangle((bx + 2.09 * size, y - .7 * size, bx + 2.18 * size, y - .3 * size), ink)


def clock_position(kind, boxes):
    """Pick a simulated clock layout that clears every protected rectangle."""
    half, top, bottom = {
        "phone": (.315,.085,.245), "watch": (.310,.075,.323),
        "fold": (.195,.09,.232), "tablet": (.149,.085,.225),
        "laptop": (.129,.085,.227), "monitor": (.121,.085,.227),
    }[kind]
    small = .56 if kind in ("phone","watch") else .84
    for pos,scale in ((.5,1.),(.5,small),(.755,small),(.245,small)):
        right,left=pos+half*scale,pos-half*scale
        y=top+(bottom-top)*scale+.012
        if all(x1<left or x0>right or y1<top or y0>y for x0,y0,x1,y1 in boxes):
            return [pos,scale]
    return None


def _ui(screen, kind, clock):
    w, h = screen.size
    phone = kind == "phone"
    watch = kind == "watch"
    # Layout uses actual visible glyph height, independent of installed font metrics.
    date_y, date_h, time_y, time_h = {
        "phone": (.100, .023, .148, .081),
        "tablet": (.099, .023, .138, .073),
        "fold": (.104, .023, .145, .076),
        "watch": (.088, .055, .174, .135),
        "monitor": (.099, .023, .14, .075),
        "laptop": (.099, .023, .14, .075),
    }[kind]
    center, scale = clock or (.5,1.)
    time_y = date_y + (time_y-date_y)*scale
    date_h *= scale
    time_h *= scale
    layer = Image.new("RGBA", (w, round(.37 * h)))
    draw = ImageDraw.Draw(layer)
    half=(.29 if phone or watch else .17)*scale
    fg = _ink(screen, (w*(center-half),date_y*h,w*(center+half),(time_y+time_h)*h))

    def text(value, top, height, bold=False, center=.5, color=fg):
        trial = _font(100, bold).getbbox(value)
        size = round(height * h * 100 / max(trial[3] - trial[1], 1))
        font = _font(max(5, size), bold)
        x0, y0, x1, _ = font.getbbox(value)
        draw.text((w * center - (x0 + x1) / 2, top * h - y0), value, font=font, fill=color)

    if clock:
        text("WED 20" if watch else "Wednesday, May 20", date_y, date_h, bold=True, center=center)
        text("13:14", time_y, time_h, bold=watch, center=center)
    if kind in ("phone", "tablet", "fold"):
        scale = (.030 if phone else .0125) * w
        x, y = (w * .715, w * .083) if phone else (w * .882, w * .024)
        _status(draw, x, y, scale, _ink(screen, (x, y - scale, x + 6.2 * scale, y)))
        if phone:
            text("5G", .024, .014, True, .162, _ink(screen, (.12*w, .023*h, .2*w, .04*h)))
    # An opposite-value halo preserves legibility over detailed photographs.
    alpha = layer.getchannel("A").filter(ImageFilter.GaussianBlur(max(.8, h * .0022)))
    shade = (0, 0, 0) if fg[0] > 128 else (255, 255, 255)
    screen.paste(shade, (0, 0, *layer.size), alpha.point(lambda n: n * .52))
    screen.paste(layer, (0, 0), layer)
    if kind in ("tablet", "fold"):
        ink = _ink(screen, (.39 * w, .975 * h, .61 * w, h))
        ImageDraw.Draw(screen).rounded_rectangle((.39*w, .983*h, .61*w, .989*h),
                                                 .003*h, fill=ink)


def device(kind, wallpaper, width, ui=True, clock=(.5,1.)):
    """Return a transparent RGBA mockup. The source image is never modified or re-cropped."""
    if kind not in RATIOS or not isinstance(width, int) or width < 1:
        raise ValueError("Expected a supported device kind and positive integer width")
    # Draw small devices at a higher resolution for antialiasing and readable type.
    body = _Body(max(800, min(width * 2, 1900), width), kind)
    getattr(body, kind)()
    x, y, sw, radius = _VIEW[kind]
    viewport = (x, y, x + sw, y + sw / RATIOS[kind])
    l, t, r, b = body.area(viewport)
    screen = wallpaper.resize((r - l, b - t), Image.Resampling.LANCZOS).convert("RGB")
    if ui:
        _ui(screen, kind, clock)
    if kind == "fold":
        w, h = screen.size
        band = round(w * .034)
        light = _metal(band, 1, [(0, 120), (.36, 47), (.51, 52), (.76, 200), (1, 120)], True)
        mask = _metal(band, 1, [(0, 2), (.38, 16), (.66, 16), (1, 2)], True)
        screen.paste(light.resize((band, h)), ((w - band) // 2, 0),
                     mask.getchannel("R").resize((band, h)))
    body.shape(viewport, radius, screen)
    if kind == "phone":
        body.shape((365, 56, 635, 135), 40, (3, 3, 4))
        body.shape((569, 74, 612, 117), 22, (11, 11, 17))
        body.shape((581, 84, 601, 104), 10, (19, 22, 39))
        body.shape((585, 86, 593, 92), 3, (40, 44, 74))
    elif kind == "laptop":
        body.shape((455, 5, 545, 29), 5, _BLACK)
        body.shape((497, 14, 503, 20), 3, (27, 31, 42))
    return body.im.resize((width, max(1, round(width * _HEIGHT[kind] / 1000))),
                          Image.Resampling.LANCZOS)
