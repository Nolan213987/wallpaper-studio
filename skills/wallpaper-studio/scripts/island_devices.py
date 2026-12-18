"""Transparent mockup layers for the hinged phone and dual-screen spreads."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from devices import _CHROME, _STEEL, _font, _ink, _metal, _status, _ui


_GRAPHITE = [(0, 26), (.025, 95), (.1, 36), (.51, 15), (.91, 45), (.98, 96), (1, 27)]
_DARK = (9, 10, 13)
_L = Image.Resampling.LANCZOS


def _box(dst, bounds, radii, paint, across=False):
    """Geometry is specified at reference size and rendered at double resolution."""
    x, y, r, b = (round(n * 2) for n in bounds)
    w, h = r - x, b - y
    shape = Image.new("L", (w, h))
    d = ImageDraw.Draw(shape)
    left, right = radii if isinstance(radii, tuple) else (radii, radii)
    d.rounded_rectangle((0, 0, w-1, h-1), round(right * 2), fill=255)
    if left < right:
        d.rounded_rectangle((0, 0, w//2, h-1), round(left * 2), fill=255)
    if isinstance(paint, list):
        paint = _metal(w, h, paint, across)
    dst.paste(paint, (x, y, r, b), shape)


def _place(page, pane, corners):
    """Solve output-to-source homography for the four outside case corners."""
    pts = np.asarray(corners, float) * (page.width / 1179)
    low, high = np.floor(pts.min(axis=0)).astype(int), np.ceil(pts.max(axis=0)).astype(int)
    rows, values = [], []
    for (x, y), (u, v) in zip(pts - low, [(0, 0), (pane.width, 0), pane.size, (0, pane.height)]):
        rows += [[x, y, 1, 0, 0, 0, -u*x, -u*y], [0, 0, 0, x, y, 1, -v*x, -v*y]]
        values += [u, v]
    coeffs = np.linalg.solve(rows, values)
    tile = pane.transform(tuple(high - low), Image.Transform.PERSPECTIVE, tuple(coeffs),
                          Image.Resampling.BICUBIC)
    page.alpha_composite(tile, tuple(low))


def _finish(layer, width):
    result = Image.new("RGBA", layer.size)
    s = layer.width / 1179
    silhouette = layer.getchannel("A")
    for dy, sigma, opacity in [(16, 21, .22), (4, 5, .25)]:
        shadow = Image.new("RGBA", layer.size, (11, 12, 21, 0))
        shadow.putalpha(silhouette.filter(ImageFilter.GaussianBlur(sigma*s)).point(lambda n: n*opacity))
        result.alpha_composite(shadow, (0, round(dy*s)))
    result.alpha_composite(layer)
    return result.resize((width, round(width*4/3)), _L)


def _wide_ui(im, clock):
    if not clock:
        return
    w, h = im.size
    center, scale = clock
    ink = _ink(im, (.32*w, .075*h, .68*w, .213*h))
    layer = Image.new("RGBA", (w, round(.3*h)))
    d = ImageDraw.Draw(layer)
    for value, dy, width in [("Wednesday, May 20", 0, .364), ("13:14", .046, .38)]:
        unit = _font(100, False).getlength(value)
        font = _font(max(5, round(width * w * scale * 100 / unit)), False)
        d.text((center*w, (.09 + dy*scale)*h), value, ink, font=font, anchor="mt")
    if center < .65:
        cx, cy, r = .90*w, .154*h, .043*w
        sig = _ink(im, (cx-r, cy-r, cx+r, cy+r))
        d.arc((cx-r, cy-r, cx+r, cy+r), 145, 395, fill=sig, width=round(.006*w))
        for a in (52, 71, 90, 109, 128):
            x, y = cx+r*math.cos(math.radians(a)), cy+r*math.sin(math.radians(a))
            d.ellipse((x-5, y-5, x+5, y+5), fill=sig)
        for mult in (.62, .39, .18):
            r0 = mult*r
            d.arc((cx-r0, cy+8-r0, cx+r0, cy+8+r0), 222, 318, fill=sig, width=7)
    shade = (0, 0, 0) if ink[0] > 128 else (255, 255, 255)
    im.paste(shade, (0, 0, *layer.size), layer.getchannel("A").filter(
             ImageFilter.GaussianBlur(4)).point(lambda a: a*.5))
    im.paste(layer, (0, 0), layer)


def wide_layer(screen, width, ui=True, clock=(.5, 1.)):
    """Wide front screen. A 3:4 fallback gets a shorter chassis to preserve the framing."""
    page = Image.new("RGBA", (2358, 3144))
    dy = round((1020 - 701 * screen.height / screen.width) / 2)
    for x in (578, 695):
        _box(page, (x, 406+dy, x+98, 417+dy), 5, _CHROME)
    _box(page, (980, 712, 990, 763), 5, _CHROME, True)
    _box(page, (222, 421+dy, 253, 1467-dy), 10, _CHROME, True)
    _box(page, (229, 425+dy, 248, 1463-dy), 7, _STEEL)
    for inset, color, direction in [(0, _GRAPHITE, False), (2, _STEEL, False),
                                    (5, _CHROME, True), (8, (66, 65, 62), False),
                                    (10, _DARK, False)]:
        _box(page, (238+inset, 410+inset+dy, 985-inset, 1478-inset-dy),
             (max(5, 12-inset), 110-inset), color, direction)
    view = screen.resize((1402, 2040-4*dy), _L).convert("RGB")
    if ui:
        _wide_ui(view, clock)
    _box(page, (260, 435+dy, 961, 1455-dy), (12, 88), view)
    for r, color in [(28, (21, 22, 25)), (26, (4, 4, 6)), (15, (9, 10, 15)),
                     (8, (15, 17, 25)), (4, (23, 25, 35))]:
        _box(page, (890-r, 506+dy-r, 890+r, 506+dy+r), r, color)
    _box(page, (888, 500+dy, 891, 503+dy), 1.5, (54, 58, 81))
    return _finish(page, width)


def _icon(number):
    """Neutral, original home-screen glyphs drawn on the same 100-unit grid."""
    colors = ("#28bd79", "#f9f7f2", "#282939", "#f89b38", "#f9faf7", "#9262df",
              "#eb6372", "#242637", "#30be86", "#4b9aec", "#f14666", "#498ac8",
              "#f4f3f1", "#faf9fa", "#f5ce6a")
    icon = Image.new("RGBA", (100,100))
    d = ImageDraw.Draw(icon)
    d.rounded_rectangle((0,0,99,99), 24, fill=colors[number])
    white, dark = "#ffffff", "#2c3450"
    if number == 0:
        d.rounded_rectangle((16,30,59,70),9,fill=white)
        d.polygon([(64,42),(83,29),(83,71),(64,58)],fill=white)
    elif number == 1:
        d.text((50,10),"MAY",font=_font(19,True),fill="#b83748",anchor="mt")
        d.text((50,33),"20",font=_font(54,False),fill=dark,anchor="mt")
    elif number == 2:
        d.ellipse((9,9,91,91),fill=white)
        d.line([(50,17),(50,50),(71,60)],fill=dark,width=6)
        d.line((50,50,35,79),fill="#d73f42",width=3)
    elif number == 3:
        d.polygon([(14,45),(50,15),(86,45),(76,45),(76,78),(24,78),(24,45)],fill=white)
        d.rectangle((43,54,57,78),fill=colors[number])
    elif number == 4:
        for y, color in zip([24,47,70],["#3ca978","#d56a45","#627ac4"]):
            d.ellipse((16,y,26,y+10),fill=color)
            d.line((37,y+5,84,y+5),fill=dark,width=4)
    elif number == 5:
        for i in (10,23):
            d.arc((i,i,100-i,100-i),125,415,fill=white,width=5)
        d.ellipse((42,40,58,56),fill=white)
        d.rounded_rectangle((42,60,58,90),6,fill=white)
    elif number == 6:
        d.line([(8,52),(29,52),(41,25),(57,77),(68,50),(92,50)], fill=white,width=7)
    elif number == 7:
        for y,c in [(20,"#f2b247"),(33,"#4cbdcd"),(46,"#d47472")]:
            d.rounded_rectangle((16,y,84,y+32),6,fill=c)
    elif number == 8:
        d.ellipse((14,20,86,72),fill=white)
        d.polygon([(26,59),(21,82),(52,64)],fill=white)
    elif number == 9:
        d.ellipse((12,12,88,88),outline=white,width=4)
        d.polygon([(29,75),(43,40),(74,24),(58,56)],fill=white)
    elif number == 10:
        d.line([(39,66),(39,30),(76,20),(76,59)],fill=white,width=8)
        for x,y in [(28,69),(65,62)]:
            d.ellipse((x-13,y-10,x+12,y+11),fill=white)
    elif number == 11:
        d.rounded_rectangle((12,26,88,76),6,fill=white)
        d.line([(12,30),(50,56),(88,30)],fill=colors[number],width=4)
    elif number == 12:
        d.rounded_rectangle((15,26,49,70),5,fill="#5491dc")
        d.rounded_rectangle((15,34,85,76),7,fill="#68b6f0")
    elif number == 13:
        for i,c in enumerate(["#edba28","#df6672","#ae68c4","#5e91c7","#48bd7c","#b2d259"]):
            x,y=50+21*math.cos(i*math.pi/3),50+21*math.sin(i*math.pi/3)
            d.ellipse((x-14,y-14,x+14,y+14),fill=c)
    else:
        d.rounded_rectangle((18,20,82,83),6,fill=white)
        for y in (38,50,62):
            d.line((26,y,72,y),fill=dark,width=3)
    return icon


def _desktop(im):
    w,h=im.size
    overlay=Image.new("RGBA",im.size)
    d=ImageDraw.Draw(overlay)
    ink=_ink(im,(0,0,w,h*.04))
    d.text((.022*w,.011*h),"13:14   Wed May 20",font=_font(15,True),fill=ink)
    _status(d,.875*w,.024*h,.016*w,ink)
    d.rounded_rectangle((.16*w,.865*h,.84*w,.971*h),40,fill=(224,228,242,126))
    labels=("Video","Calendar","Clock","Home","Lists","Audio","Pulse","Wallet")
    for i in range(15):
        if i<8:
            x,y=(.17+i%4*.22)*w,(.113+(i//4)*.141)*h
            d.text((x,y+.045*h),labels[i],font=_font(18,False),anchor="mt",
                   fill=_ink(im,(x-48,y+56,x+48,y+87)))
        else:
            x,y=(.213+(i-8)*.0955)*w,.919*h
        size=round(w*(.072 if i<8 else .078))
        overlay.alpha_composite(_icon(i).resize((size,size),_L), (round(x-size/2),round(y-size/2)))
    im.paste(overlay,(0,0),overlay)


def pair_layer(outer, inner, width, ui=True, clock=(.5, 1.)):
    """Display pre-framed 9:19.5 and 9:10 screens on hinged graphite bodies."""
    wide=max(1179, min(1768, width*2), width)
    page=Image.new("RGBA",(wide,round(wide*4/3)))
    left=Image.new("RGBA",(772,1532))
    _box(left,(0,4,66,764),13,_GRAPHITE,True)
    _box(left,(10,5,29,762),5,_GRAPHITE)
    _box(left,(24,3,43,763),5,_GRAPHITE,True)
    _box(left,(31,0,386,766),(7,27),_GRAPHITE)
    _box(left,(35,0,384,756),(6,24),_DARK)
    lock=outer.resize((660,1430),_L).convert("RGB")
    if ui:
        _ui(lock,"phone",clock)
    _box(left,(45,15,375,730),(13,20),lock)
    _place(page,left,[(18,442),(345,421),(450,1179),(111,1223)])

    right=Image.new("RGBA",(1292,1452))
    _box(right,(0,0,646,726),27,_GRAPHITE)
    _box(right,(1,0,638,716),23,(18,19,21))
    _box(right,(2,1,638,714),22,_DARK)
    desk=inner.resize((1224,1360),_L).convert("RGB")
    if ui:
        _desktop(desk)
    _box(right,(12,11,624,691),17,desk)
    _box(right,(304,1,328,7),2,(29,30,32))
    _box(right,(304,712,328,724),2,_GRAPHITE,True)
    _place(page,right,[(566,351),(1159,363),(1070,1118),(456,1080)])
    return _finish(page,width)
