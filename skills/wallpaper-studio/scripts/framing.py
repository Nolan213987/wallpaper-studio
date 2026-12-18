"""Geometry, colour handling and alignment for Wallpaper Studio. No network access."""
from __future__ import annotations
from io import BytesIO
from math import isfinite
from pathlib import Path

from PIL import Image, ImageCms, ImageColor, ImageDraw, ImageFilter, ImageOps
import numpy as np

DEFAULT = {"phone": (3000, 6500), "tablet": (4096, 4096),
           "desktop": (5120, 2880), "watch": (1440, 1800)}
# Test common secondary viewports against the *same* sold file, with centered fill.
VIEWS = {
    "phone": {"phone": 9/19.5, "short_phone": 9/16, "long_phone": 9/21},
    "tablet": {"tablet": 4/3, "portrait_tablet": 3/4, "fold": 9/10, "cover": 3/4},
    "desktop": {"monitor": 16/9, "laptop": 16/10},
    "watch": {"watch": 4/5},
}
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
PROFILE = SRGB.tobytes()
LANCZOS = Image.Resampling.LANCZOS

def read_image(path, matte=None):
    """Normalise orientation, colour and transparency without retaining private metadata."""
    with Image.open(path) as im:
        if getattr(im, "n_frames", 1) != 1:
            raise ValueError("只支持静态单帧原稿")
        im = ImageOps.exif_transpose(im)
        if min(im.size) < 32:
            raise ValueError("原图过小，无法可靠构图")
        alpha = None
        if im.has_transparency_data:
            alpha = im.convert("RGBA").getchannel("A")
            if alpha.getextrema()[0] == 255:
                alpha = None
        if alpha is not None and not matte:
            raise ValueError("图像含透明区域，请用 matte 指定底色，例如 #f5f2ef")
        profile = im.info.get("icc_profile")
        if profile:
            mode = im if im.mode in ("RGB","L","CMYK","LAB") else im.convert("RGB")
            rgb = ImageCms.profileToProfile(mode, ImageCms.ImageCmsProfile(BytesIO(profile)),
                                            SRGB, outputMode="RGB")
        else:
            if im.mode.startswith(("I", "F")):
                raise ValueError("高位深灰度原稿请先转换为 sRGB")
            rgb = im.convert("RGB")
        if alpha is not None:
            bg = Image.new("RGB", rgb.size, ImageColor.getrgb(matte))
            bg.paste(rgb, mask=alpha)
            rgb = bg
        rgb.info.clear()
        return rgb

def valid_coords(value, n):
    if not isinstance(value, (tuple,list)) or len(value)!=n or not all(
        type(v) in (int,float) and isfinite(v) and 0<=v<=1 for v in value):
        raise ValueError(f"坐标须为 {n} 个 0 到 1 之间的数字")
    if n == 4 and (value[0]>=value[2] or value[1]>=value[3]):
        raise ValueError("主体框需使用左、上、右、下坐标且有正面积")
    return list(value)

def suggest(im):
    """Estimate a focus, never claim semantic recognition. No model downloads."""
    small = im.copy() if max(im.size) <= 320 else im.resize(
        tuple(max(2, round(v*320/max(im.size))) for v in im.size), LANCZOS)
    a = np.asarray(small, dtype=np.float32)
    b = np.asarray(small.filter(ImageFilter.GaussianBlur(max(1,min(small.size)/18))), dtype=np.float32)
    score = np.sqrt(((a-b)**2).sum(axis=2))
    y,x = np.indices(score.shape)
    x=(x+.5)/small.width
    y=(y+.5)/small.height
    score *= np.exp(-2*((x-.5)**2+(y-.5)**2))
    score = np.maximum(score-np.percentile(score,85),0)
    if score.sum() < 1:
        return [.5,.5]
    return [round(float((axis*score).sum()/score.sum()),5) for axis in (x,y)]

def subjects(im, opts):
    boxes = opts.get("protect", [])
    if not isinstance(boxes,list):
        raise ValueError("protect 必须为矩形列表")
    boxes = [valid_coords(b,4) for b in boxes]
    if boxes:
        center = [(min(b[j] for b in boxes)+max(b[j+2] for b in boxes))/2 for j in (0,1)]
    else:
        center = suggest(im)
    focus = valid_coords(opts.get("focus", center),2)
    return focus, boxes

def viewport(ratio, target):
    w,h = min(1., target/ratio), min(1.,ratio/target)
    return [(1-w)/2,(1-h)/2,(1+w)/2,(1+h)/2]

def safe_zone(kind, ratio):
    zones = [viewport(ratio, t) for t in VIEWS[kind].values()]
    x=max(v[0] for v in zones)
    y=max(v[1] for v in zones)
    return [x+.012*(1-2*x), y+.012*(1-2*y), 1-x-.012*(1-2*x), 1-y-.012*(1-2*y)]

def clamp(v, lo, hi):
    return max(lo, min(hi,v))

def plan(size, target, kind, focus, boxes, zoom=1.):
    if type(zoom) not in (int,float) or not 1<=zoom<=8:
        raise ValueError("zoom 需要在 1 到 8 之间")
    ratio = target[0]/target[1]
    safe = safe_zone(kind,ratio)
    c = viewport(size[0]/size[1], ratio)
    spans = [c[2]-c[0], c[3]-c[1]]
    points = boxes + [focus+focus]
    lo = [min(p[j] for p in points) for j in (0,1)]
    hi = [max(p[j+2] for p in points) for j in (0,1)]
    factor = max(1./zoom, *((hi[j]-lo[j])/((safe[j+2]-safe[j])*spans[j]) for j in (0,1)))
    anchor = [.5, {"phone":.56, "tablet":.52, "desktop":.52, "watch":.57}[kind]]
    start=[]
    for j in (0,1):
        n=spans[j]*factor
        spans[j]=n
        left=hi[j]-safe[j+2]*n
        right=lo[j]-safe[j]*n
        best=clamp(focus[j]-anchor[j]*n, min(0.,1-n), max(0.,1-n))
        # Move the subject below the clock if this costs no extra canvas.
        if j==1 and boxes and kind in ("phone","watch"):
            clock_limit=lo[j]-(.33 if kind=="watch" else .25)*n
            if max(0.,left)<=min(1-n,clock_limit,right):
                best=min(best,clock_limit)
        start.append(clamp(best,left,right))
    ends=[start[j]+spans[j] for j in (0,1)]
    crop=[round(x,9) for x in start+ends]
    pad=[max(0,-crop[0]),max(0,-crop[1]),max(0,crop[2]-1),max(0,crop[3]-1)]
    needed=any(p>1e-7 for p in pad)
    projection=[[round((n-start[j%2])/spans[j%2],7) for j,n in enumerate(b)] for b in boxes]
    overlap = [(min(1,ends[j])-max(0,start[j]))/spans[j] for j in (0,1)]
    factor_px = max(target[i]/(size[i]*spans[i]) for i in (0,1))
    warnings=[]
    if not boxes: warnings.append("未提供主体框，须目检自动取景")
    if factor_px > 1.001:
        warnings.append(f"线性重采样放大 {factor_px:.2f} 倍，请核查实际细节")
    if needed and overlap[0]*overlap[1]<.5:
        warnings.append("扩展面积超过一半，检查主体占比与重复纹理")
    if kind in ("phone","watch") and any(b[1]<.25 and b[3]>.065 and b[2]>.18 and b[0]<.82 for b in projection):
        warnings.append("主体与模拟时钟可能重叠，检查样机")
    return dict(size=list(target), source_size=list(size), focus=focus, protect=boxes, projected=projection,
                requested_zoom=zoom,
                crop=crop, safe=[round(n,7) for n in safe],
                add_source_px=[round(pad[j]*size[j%2],2) for j in range(4)],
                extend=needed, new_area=round(1-overlap[0]*overlap[1],5),
                scale=round(factor_px,4), warnings=warnings)

def placement(im, spec, size):
    """Visible portion of the original and its position on the target canvas."""
    r=spec["crop"]
    source=[clamp(v,0.,1.)*im.size[j%2] for j,v in enumerate(r)]
    dest=[round((clamp(v,0.,1.)-r[j%2])*size[j%2]/(r[j%2+2]-r[j%2])) for j,v in enumerate(r)]
    return tuple(source),tuple(dest)

def render(im, spec, size, extension=None):
    source, dest=placement(im,spec,size)
    w,h=dest[2]-dest[0],dest[3]-dest[1]
    if min(w,h)<1:
        raise ValueError("可用画面不足")
    layer=im.resize((w,h),LANCZOS,box=source)
    if not spec["extend"]:
        if extension is not None:
            raise ValueError("此构图无需补画，不能指定 extension")
        return layer
    if extension is None:
        raise ValueError("缺少补画底图")
    if abs(extension.width*size[1]/(extension.height*size[0])-1)>.012:
        raise ValueError("补画底图宽高比与取景计划不符，需重新对齐")
    bg=ImageOps.fit(extension,size,method=LANCZOS)
    # Feather only edges adjoining newly generated material. Interior uses original pixels.
    fade=min(32, max(2, round(min(w,h)*.012)))
    mask=Image.new("L",(w,h),255)
    pen=ImageDraw.Draw(mask)
    for i in range(fade):
        a=round(255*i/fade)
        if dest[0]>0: pen.line((i,0,i,h-1),fill=a)
        if dest[2]<size[0]: pen.line((w-1-i,0,w-1-i,h-1),fill=a)
        if dest[1]>0: pen.line((0,i,w-1,i),fill=a)
        if dest[3]<size[1]: pen.line((0,h-1-i,w-1,h-1-i),fill=a)
    bg.paste(layer,dest[:2],mask)
    return bg

def guide(im,spec,path):
    """A transparent canvas for a separate editor. Never used as a finished wallpaper."""
    size=spec["size"]
    size=tuple(max(1,round(v*1800/max(size))) for v in size)
    src,dst=placement(im,spec,size)
    canvas=Image.new("RGBA",size,(0,0,0,0))
    canvas.paste(im.resize((dst[2]-dst[0],dst[3]-dst[1]),LANCZOS,box=src),dst[:2])
    canvas.save(path,icc_profile=PROFILE)
    return list(dst)

def crop_view(im, ratio, limit=1800):
    r=viewport(im.width/im.height, ratio)
    box=tuple(v*im.size[i%2] for i,v in enumerate(r))
    w,h=box[2]-box[0],box[3]-box[1]
    k=min(1,limit/max(w,h))
    return im.resize((max(1,round(k*w)),max(1,round(k*h))), LANCZOS, box=box)
