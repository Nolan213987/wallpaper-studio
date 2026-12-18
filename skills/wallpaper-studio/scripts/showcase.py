"""Compose six shop previews from approved screen crops, without re-framing them."""
from functools import lru_cache
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

from devices import device
from branding import Branding, signature as brand_row


_LANCZOS = Image.Resampling.LANCZOS
_WHITE = (255, 255, 255)
_INK = (21, 25, 31)
_NAMES = ("cover", "phone", "collection", "studio", "fold", "desktop")


@lru_cache(maxsize=120)
def _font(size, weight, cjk):
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    chinese = {"regular": "msyh.ttc", "bold": "msyhbd.ttc", "light": "msyhl.ttc"}
    latin = {"regular": "segoeui.ttf", "bold": "segoeuib.ttf", "light": "segoeuil.ttf"}
    names = [fonts / (chinese if cjk else latin)[weight], fonts / "msyh.ttc"]
    if not cjk:
        names.extend(["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "DejaVuSans-Bold.ttf",
                      "LiberationSans-Bold.ttf"] if weight=="bold" else
                     ["/System/Library/Fonts/Supplemental/Arial.ttf", "DejaVuSans.ttf",
                      "LiberationSans-Regular.ttf"])
    names.extend(["/System/Library/Fonts/PingFang.ttc", "PingFang.ttc"])
    # Linux distributions ship Noto as collections or individual SC faces.
    for style in (("Bold", "Regular") if weight=="bold" else ("Regular",)):
        names.extend([f"/usr/share/fonts/opentype/noto/NotoSansCJK-{style}.ttc",
                      f"NotoSansCJK-{style}.ttc", f"NotoSansCJKsc-{style}.otf",
                      f"NotoSansSC-{style}.ttf", f"NotoSansSC-{style}.otf"])
    names.extend(["NotoSansSC-VariableFont_wght.ttf", "msyh.ttc"])
    for name in names:
        try:
            return ImageFont.truetype(str(name), size)
        except OSError:
            pass
    if not cjk:
        return ImageFont.load_default(size=size)
    raise RuntimeError("请安装微软雅黑、苹方或 Noto Sans CJK 中文字体。")


def _ink(im):
    lum = ImageStat.Stat(im.convert("L")).mean[0]
    return _INK if lum > 158 else _WHITE


def _toned(image, ink):
    """Gently clamp the contrast of a blurred backdrop for readable captions."""
    v = image.convert("L")
    amount = v.point([int(min(170, max(0, (t-86)*255/max(t, 1)))) for t in range(256)])
    if ink == _INK:
        amount = v.point([int(min(185, max(0, (182-t)*255/max(255-t, 1)))) for t in range(256)])
    result = image.copy()
    result.paste((10, 13, 19) if ink == _WHITE else (250, 249, 245), (0, 0, *image.size), amount)
    return result


def _studio(w, h, p, mobile):
    """A matte plinth and a leaning phone. All positions use a 1200 × 1600 layout."""
    rng = np.random.default_rng(4021)
    yy, xx = np.ogrid[:h, :w]
    x = xx.astype("float32") * (1200/w)
    y = yy.astype("float32") * (1600/h)

    def noise(scale):
        arr = rng.normal(0, 1, (max(2, p(1600/scale)), max(2, p(1200/scale)))).astype("float32")
        return np.asarray(Image.fromarray(arr).resize((w, h), Image.Resampling.BICUBIC))

    def soft(t):
        return np.clip(t, 0., 1.)

    grain = noise(1.15)
    coarse = noise(13)
    pores = noise(3.6)
    stone = noise(80)*3.5 + coarse*4.0 + pores*5.5 + grain*6 - np.maximum(-pores-1, 0)*19
    edge = 807 - x*.172 + coarse*.92 + grain*.9
    base = 1342 - x*.186 + coarse*.76 + grain*.68
    back = np.maximum(475 - .167*x, .47*x - 170) + coarse*.7 + grain*.8
    # A soft beam from the upper left; muted blue-grey floor and warm stone.
    light = soft((x*.38 + y - 210) / 450)
    v = 208 - 22*x/1200 - light*18 + grain*1.15
    v = np.where(y>back, 240 - x*.022 + stone, v)
    v = np.where(y>edge, 161 - x*.041 + .86*stone, v)
    v = np.where(y>base, 215 - .034*x + grain*1.6 - 62*np.exp(-np.maximum(y-base, 0)/53), v)
    # Slab bevel and a soft-edged shadow reaching along the ground.
    v += 8*np.exp(-np.abs(y-edge)/3)
    v -= 40*soft((x-308)/500)*soft((1396-y-.154*(x-586))/20)*soft((y-base)/7)
    v -= 46*soft((x-500)/320)*soft((y-base)/7)*np.exp(-np.abs(y-1376+.157*(x-590))/29)
    neutral = (y>back) & (y<=base)
    rgb = np.stack([v+np.where(neutral, 4, -5), v, v+np.where(neutral, -6, 7)], axis=2)
    canvas = Image.fromarray(np.uint8(np.clip(rgb, 0, 255)))

    # Inverse homography maps the complete flat screen to the glass quadrilateral.
    dst = [(p(a), p(b)) for a, b in [(247, 283), (786, 211), (935, 1325), (361, 1418)]]
    src = [(0, 0), (mobile.width, 0), mobile.size, (0, mobile.height)]
    rows, uv = [], []
    for (a,b), (u,v) in zip(dst, src):
        rows += [[a,b,1,0,0,0,-a*u,-b*u], [0,0,0,a,b,1,-a*v,-b*v]]
        uv += [u,v]
    warped = mobile.transform((w,h), Image.Transform.PERSPECTIVE, np.linalg.solve(rows,uv),
                              Image.Resampling.BICUBIC)
    alpha = warped.getchannel("A")
    for dx, dy, blur, strength in [(51,18,42,100), (17,12,13,125)]:
        shade = alpha.filter(ImageFilter.GaussianBlur(p(blur))).point(lambda z: int(z*strength/255))
        canvas.paste((20, 22, 30), (p(dx), p(dy), p(dx)+w, p(dy)+h), shade)
    ground = Image.new("L", (w, h))
    ImageDraw.Draw(ground).line([(p(436),p(1409)), (p(873),p(1339))], fill=245, width=p(17))
    canvas.paste((8,11,20), (0,0,w,h), ground.filter(ImageFilter.GaussianBlur(p(8))))
    # A shallow metallic left edge behind the front glass.
    edge = np.interp(y.ravel(), [0,282,311,359,407,485,1241,1340,1398,1600],
                     [133,210,252,204,248,158,181,214,96,65]).astype("uint8")
    metal = Image.fromarray(edge[:,None]).resize((w,h)).convert("RGB")
    canvas.paste(metal, (-p(10),-p(4)), alpha)
    canvas.paste(warped, (0,0), alpha)
    return canvas


def render_pages(screens, info, out_dir, branding=None) -> list[Path]:
    """Write six 3:4 JPEGs. The caller owns all screen crops and the clean originals."""
    out = Path(out_dir)
    out.mkdir(exist_ok=True, parents=True)
    paths = [out / f"{n:02d}-{name}.jpg" for n, name in enumerate(_NAMES, 1)]
    for path in paths:
        if path.exists():
            raise FileExistsError(path)
    target = int(info.get("page_width", 1179))
    if target < 300 or target % 3:
        raise ValueError("展示页宽度必须为至少 300 的 3 的倍数")
    w = max(1200, target)
    h = w*4//3
    def p(z):
        return round(z*w/1200)

    issue = str(info.get("issue", "001"))
    if branding is None:
        branding=Branding()
    branding.record(info)
    brand=branding.brand
    title = " ".join(str(info.get("title") or "").split())
    ui = info.get("ui", True)
    clocks = info.get("clocks", {})
    cover = screens["cover"].convert("RGB").resize((w,h), _LANCZOS)
    # The blur belongs exclusively to the promotional background.
    blur = cover.resize((240,320), _LANCZOS).filter(ImageFilter.GaussianBlur(14))
    ink = _ink(blur)
    backdrop = _toned(blur, ink).resize((w,h), Image.Resampling.BICUBIC)

    def text(x, y, value, size, limit, weight="regular", align="center", color=None):
        if not value:
            return
        draw = ImageDraw.Draw(page)
        cjk = not value.isascii()
        face = _font(p(size), weight, cjk)
        width = draw.textlength(value, font=face)
        if width > p(limit):
            face = _font(max(1, int(p(size)*p(limit)/width)), weight, cjk)
        l,t,r,b = draw.textbbox((0,0), value, font=face)
        left = p(x) - (l if align=="left" else (r+l)/2)
        draw.text((round(left), round(p(y)-(t+b)/2)), value, fill=color or ink, font=face)

    def draw_device(kind, width, x, y, bottom=False):
        sample = device(kind, screens[kind], p(width), ui=ui, clock=clocks.get(kind,(.5,1.)))
        top = int(p(y) - sample.height) if bottom else p(y)
        left = round(p(x) - sample.width/2)
        if left < 0 or top < 0 or top+sample.height > h or left+sample.width > w:
            raise ValueError(f"{kind} 样机超出展示画布")
        padding = p(85)
        a = Image.new("L", (sample.width+2*padding, sample.height+2*padding))
        a.paste(sample.getchannel("A"), (padding, padding))
        for radius, offset, opacity in [(31,25,72), (8,8,45)]:
            shadow = a.filter(ImageFilter.GaussianBlur(p(radius))).point(lambda z: int(z*opacity/255))
            origin = left-padding, top-padding+p(offset)
            box = (*origin, origin[0]+a.width, origin[1]+a.height)
            page.paste((5,8,12), box, shadow)
        page.paste(sample, (left, top), sample.getchannel("A"))

    def finish(n):
        if info.get("draft"):
            ImageDraw.Draw(page).rounded_rectangle((p(32),p(32),p(180),p(98)), p(9), fill=(255,219,126))
            text(106,65,"样张",35,120,"bold",color=_INK)
        export = page if w==target else page.resize((target,target*4//3), _LANCZOS)
        with paths[n-1].open("xb") as fh:
            export.save(fh, format="JPEG", quality=96, subsampling=0)

    def signature(y):
        parts = [v for v in (brand or title, "Nº "+issue) if v]
        text(600,y,"   /   ".join(parts),30,970)

    def footer(x,y,small,color):
        row=brand_row(branding,small,p,_font,color)
        if row is not None:
            page.paste(row,(p(x)-row.width//2,p(y)-row.height//2),row)

    # 01. Keep the original cover unobscured outside the two short label zones.
    page = cover.copy()
    for at_top in (True, False):
        if not at_top and not branding:
            continue
        region = page.crop((p(100),p(30 if at_top else 1430),p(1100),p(200 if at_top else 1590)))
        fg = _ink(region)
        tone = (6,10,20) if fg==_WHITE else (253,252,248)
        mask = Image.new("L",(1,p(286)))
        mask.putdata([round(120*(1-i/mask.height)**1.4) for i in range(mask.height)])
        if not at_top:
            mask = mask.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        y0 = 0 if at_top else h-mask.height
        page.paste(tone,(0,y0,w,y0+mask.height),mask.resize((w,mask.height)))
        if at_top:
            text(451,113,issue,85,212,"bold",color=fg)
            ImageDraw.Draw(page).line((p(577),p(76),p(577),p(150)), fill=fg, width=p(3))
            text(607,93,title or "WALLPAPER",33,429,"regular","left",fg)
            text(607,138,"WALLPAPER" if title else "COLLECTION",23,429,"regular","left",fg)
        else:
            footer(600,1515,False,fg)
    finish(1)

    # 02. Use the resolution of the delivery file, never the mockup resolution.
    page = backdrop.copy()
    draw_device("phone",646,411,131)
    text(795,402,"#"+issue,58,336,"light","left")
    text(795,505,"手机锁屏" if ui and clocks.get("phone",True) else "手机壁纸",69,333,"regular","left")
    if title:
        text(795,598,title,36,335,"regular","left")
    ImageDraw.Draw(page).line((p(795),p(999),p(1118),p(999)),fill=ink,width=p(2))
    text(795,1061,"壁纸尺寸  /  px",32,330,"regular","left")
    sw, sh = info["phone_size"]
    text(795,1140,f"{sw} × {sh}",51,337,"bold","left")
    footer(957,1404,True,ink)
    finish(2)

    # 03. One independent, preflighted crop per visible screen.
    page = backdrop.copy()
    draw_device("laptop",1092,600,118)
    draw_device("tablet",559,348,1240,True)
    draw_device("watch",129,792,1240,True)
    draw_device("phone",195,1033,1240,True)
    text(600,1387,"多设备预览",72,1080)
    signature(1502)
    finish(3)

    # 04. Simulated studio scene, with a complete perspective-projected handset.
    page = _studio(w,h,p,device("phone",screens["phone"],p(720),ui=ui,clock=clocks.get("phone",(.5,1.))))
    finish(4)

    # 05. Open folding display.
    page = backdrop.copy()
    text(600,192,"折叠屏",78,1000)
    draw_device("fold",939,600,303)
    signature(1474)
    finish(5)

    # 06. A clean, neutral monitor avoids implying a particular product model.
    page = backdrop.copy()
    text(600,245,"电脑桌面",78,1000)
    draw_device("monitor",1052,600,398)
    signature(1368)
    finish(6)
    return paths
