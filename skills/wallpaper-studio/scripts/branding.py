"""Opt-in signatures. Never load personal assets during unbranded builds."""
from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO
import hashlib
import json
import os
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

_L = Image.Resampling.LANCZOS


def arguments(parser):
    parser.add_argument("--profile", help="指定品牌 JSON 路径，personal 表示显式使用本机个人配置")
    avatar = parser.add_mutually_exclusive_group()
    avatar.add_argument("--avatar", type=Path, help="自选头像文件，自动居中圆裁")
    avatar.add_argument("--no-avatar", action="store_true", help="仅关闭头像")
    name = parser.add_mutually_exclusive_group()
    name.add_argument("--brand", help="签名文字，独立于头像")
    name.add_argument("--no-brand", action="store_true", help="仅关闭署名、附文和底座字标")
    parser.add_argument("--tagline", help="名称旁的可选附文")
    parser.add_argument("--unbranded", action="store_true", help="同时关闭头像和署名")


def _string(value, label):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(label+"必须是文字")
    value=" ".join(value.split())
    if len(value)>32:
        raise ValueError(label+"请控制在 32 个字符以内")
    return value


def _path(value, base):
    if not value:
        return None
    if not isinstance(value,(Path,str)):
        raise ValueError("图片路径必须是字符串")
    return (base/Path(value).expanduser()).resolve()


def _load(path, key):
    if not path.is_file():
        raise ValueError(f"找不到指定的 {key} 图片 {path.name}")
    raw=path.read_bytes()
    with Image.open(BytesIO(raw)) as im:
        if getattr(im,"n_frames",1)!=1:
            raise ValueError(f"{key} 仅支持单帧图片")
        im=ImageOps.exif_transpose(im).convert("RGBA")
        if not im.getchannel("A").getbbox():
            raise ValueError(f"{key} 图片全透明")
        if key=="avatar":
            side=min(1024,min(im.size))
            im=ImageOps.fit(im,(side,side),method=_L)
            mask=Image.new('L',(side*4,side*4))
            ImageDraw.Draw(mask).ellipse((0,0,mask.width-1,mask.height-1),fill=255)
            im.putalpha(ImageChops.multiply(im.getchannel("A"),mask.resize(im.size,_L)))
            if not im.getchannel("A").getbbox():
                raise ValueError("头像圆裁后为空")
        else:
            if im.getchannel("A").getextrema()[0]==255:
                raise ValueError(f"{key} 需使用透明背景的字标图片")
            im=im.crop(im.getbbox())
    return im,hashlib.sha256(raw).hexdigest()


@dataclass
class Branding:
    brand: str=""
    tagline: str=""
    avatar: Image.Image | None=None
    wordmark: Image.Image | None=None
    sticker: Image.Image | None=None
    hashes: dict=field(default_factory=dict)
    files: set=field(default_factory=set)

    def record(self, info):
        # Re-layout must not inherit any previous identity or personal image path.
        for k in ("avatar_sha256","wordmark_sha256","sticker_sha256","tagline"):
            info.pop(k,None)
        info["brand"]=self.brand
        if self.tagline:
            info["tagline"]=self.tagline
        info.update(self.hashes)

    def __bool__(self):
        return bool(self.brand or self.avatar is not None)


def resolve(args):
    if args.unbranded:
        # A portrait next to the batch input must never become its own wallpaper.
        return Branding(files={args.avatar.expanduser().resolve()} if args.avatar is not None else set())
    cfg={}
    base=Path.cwd()
    if args.profile:
        path=Path(args.profile).expanduser()
        if args.profile=="personal":
            path=Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")/"wallpaper-studio"/"profiles"/"personal.json"
        path=path.resolve(strict=True)
        cfg=json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(cfg,dict) or set(cfg)-{"brand","avatar","tagline","wordmark","sticker"}:
            raise ValueError("品牌配置仅接受 brand、avatar、tagline、wordmark 和 sticker")
        base=path.parent
    files={k:_path(cfg.get(k),base) for k in ("avatar","wordmark","sticker")}
    excluded={path for path in files.values() if path is not None}
    if args.avatar is not None:
        files["avatar"]=_path(args.avatar,Path.cwd())
        excluded.add(files["avatar"])
    if args.no_avatar:
        files["avatar"]=None
    name=_string(cfg.get("brand") if args.brand is None else args.brand,"署名")
    if args.no_brand:
        name=""
    if args.brand is not None or not name:
        # Changing the name also drops artwork and copy bound to the previous name.
        files["wordmark"]=files["sticker"]=None
    tag=cfg.get("tagline") if args.brand is None else None
    if args.tagline is not None:
        tag=args.tagline
    result=Branding(brand=name,tagline=_string(tag,"附文") if name else "",files=excluded)
    for key,path in files.items():
        if path is not None:
            image,result.hashes[key+"_sha256"]=_load(path,key)
            setattr(result,key,image)
    return result


def _fit(im,max_w,max_h):
    factor=min(max_w/im.width,max_h/im.height)
    return im.resize((max(1,round(im.width*factor)),max(1,round(im.height*factor))),_L)


def _label(value,color,font,bold):
    size=160
    face=font(size,"bold" if bold else "regular",not value.isascii())
    if bold and value.isascii():
        for name in ("seguibl.ttf","ariblk.ttf","Arial Black.ttf","DejaVuSans-Bold.ttf"):
            try:
                face=ImageFont.truetype(name,size)
                break
            except OSError:
                continue
    stroke=3 if bold else 0
    l,t,r,b=face.getbbox(value,stroke_width=stroke)
    canvas=Image.new("RGBA",(r-l+4,b-t+4))
    ImageDraw.Draw(canvas).text((2-l,2-t),value,font=face,fill=color,stroke_width=stroke,stroke_fill=color)
    if not canvas.getbbox():
        raise ValueError("署名没有可显示的字形，请检查字体或去除不可见字符")
    return canvas.crop(canvas.getbbox())


def _name(brand,font,color):
    if brand.wordmark is None:
        return _label(brand.brand,color,font,True)
    ink=Image.new("RGBA",brand.wordmark.size,color)
    ink.putalpha(brand.wordmark.getchannel("A"))
    return ink


def signature(brand,small,scale,font,ink):
    """Return a tightly fitted footer. Only visible elements consume space."""
    if not brand:
        return None
    diameter,gap,width,name_h,tag_h=(48,9,336,24,17) if small else (76,14,900,41,31)
    items=[]
    if brand.avatar is not None:
        items.append(brand.avatar.resize((scale(diameter),scale(diameter)),_L))
    if brand.brand:
        available=scale(width)-sum(x.width+scale(gap) for x in items)
        logo=_name(brand,font,ink)
        # Keep a single short label on narrow screens. Long names keep priority.
        if brand.tagline:
            tag=_label(brand.tagline.upper() if small else brand.tagline,ink,font,False)
            tag=_fit(tag,round(.62*available),scale(tag_h))
            label_width=available-tag.width-scale(gap)
            if label_width*logo.height/logo.width<scale(name_h*.75):
                # Stack when a long name would make either element unreadable.
                name=_fit(logo,available,scale(name_h))
                tag=_fit(tag,available,scale(tag_h*.84))
                block=Image.new("RGBA",(max(name.width,tag.width),name.height+tag.height+scale(5)))
                block.alpha_composite(name,((block.width-name.width)//2,0))
                block.alpha_composite(tag,((block.width-tag.width)//2,block.height-tag.height))
                items.append(block)
            else:
                items.extend((_fit(logo,label_width,scale(name_h)),tag))
        else:
            items.append(_fit(logo,available,scale(name_h)))
    row=Image.new("RGBA",(sum(x.width for x in items)+scale(gap)*(len(items)-1),max(x.height for x in items)))
    x=0
    for item in items:
        row.alpha_composite(item,(x,(row.height-item.height)//2))
        x+=item.width+scale(gap)
    return row


def stand_mark(brand,scale,font):
    if not brand.brand:
        return None
    if brand.sticker is not None:
        return _fit(brand.sticker,scale(183),scale(78))
    logo=_name(brand,font,(255,255,253))
    if brand.wordmark is None and len(brand.brand)>1 and logo.width>8*logo.height:
        mid=len(brand.brand)//2
        split=min((i for i,c in enumerate(brand.brand) if c==" " and abs(i-mid)<=len(brand.brand)/5),
                  key=lambda i:abs(i-mid),default=mid)
        lines=[_label(line.strip(),(255,255,253),font,True)
               for line in (brand.brand[:split],brand.brand[split:])]
        logo=Image.new("RGBA",(max(i.width for i in lines),sum(i.height for i in lines)+24))
        for line,top in zip(lines,(0,lines[0].height+24)):
            logo.alpha_composite(line,((logo.width-line.width)//2,top))
    logo=_fit(logo,600,205)
    alpha=Image.new("L",(logo.width+20,logo.height+20))
    alpha.paste(logo.getchannel("A"),(10,10))
    outlined=Image.new("RGBA",alpha.size,(15,16,19))
    outlined.putalpha(alpha.filter(ImageFilter.MaxFilter(13)))
    outlined.alpha_composite(logo,(10,10))
    tilted=outlined.rotate(3.5,expand=True,resample=Image.Resampling.BICUBIC)
    return _fit(tilted.crop(tilted.getbbox()),scale(205),scale(98))
