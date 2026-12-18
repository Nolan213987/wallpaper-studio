"""Verified buyer delivery plus separate contact sheets and device previews."""
from __future__ import annotations
import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath

from PIL import Image, ImageDraw, ImageFont

from framing import DEFAULT, VIEWS, LANCZOS, crop_view, viewport

def digest(path):
    with Path(path).open("rb") as fh:
        return hashlib.file_digest(fh,"sha256").hexdigest()

def write_json(path, data):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False)

def record(path, base):
    with Image.open(path) as im:
        im.load()
        if im.format!="JPEG" or im.mode!="RGB" or im.getexif():
            raise ValueError(f"导出格式或元数据异常 {path.name}")
        return dict(file=path.relative_to(base).as_posix(),size=list(im.size),sha256=digest(path))

def sheet(rows, path, cols=3, cell=(350,432)):
    w,h=cell
    img=Image.new("RGB",(cols*w,((len(rows)+cols-1)//cols)*h),(238,238,236))
    d=ImageDraw.Draw(img)
    try:
        face=ImageFont.truetype("segoeui.ttf",17)
    except OSError:
        face=ImageFont.load_default(size=16)
    for i,(name,frame) in enumerate(rows):
        c=i%cols*w
        r=i//cols*h
        if isinstance(frame,Path):
            with Image.open(frame) as im:
                im.thumbnail((w-24,h-52),LANCZOS)
                if im.mode=="RGBA":
                    tile=Image.new("RGB",im.size,(193,194,197))
                    tile.paste(im,mask=im.getchannel("A"))
                else:
                    tile=im.convert("RGB")
        else:
            tile=frame.copy()
            tile.thumbnail((w-24,h-52),LANCZOS)
        img.paste(tile,(c+(w-tile.width)//2,r+(h-36-tile.height)//2))
        d.text((c+w/2,r+h-23),name,fill=(24,27,33),font=face,anchor="mm")
    img.save(path,quality=93,subsampling=0)

def previews(base, manifest, branding=None):
    """Re-open sold JPEGs. Build every mockup and footprint from their actual pixels."""
    from devices import RATIOS, clock_position
    island_layout=manifest["info"].get("layout")=="island"
    screens={}
    proof=[]
    details=[]
    clocks={}
    mapping={}
    for kind,row in manifest["wallpapers"].items():
        with Image.open(base/row["file"]) as im:
            im.load()
            plan=manifest["plans"][kind]
            x0,y0,x1,y1=plan["crop"]
            fx,fy=plan["focus"]
            def detail(label,x,y):
                side=min(312,im.width,im.height)
                left=max(0,min(im.width-side,round(im.width*x-side/2)))
                top=max(0,min(im.height-side,round(im.height*y-side/2)))
                details.append((kind.title()+" / "+label,im.crop((left,top,left+side,top+side))))
            detail("focus",(fx-x0)/(x1-x0),(fy-y0)/(y1-y0))
            if plan["extend"]:
                for label,pos in (("left",(-x0/(x1-x0),.5)), ("right",((1-x0)/(x1-x0),.5)),
                                  ("top",(.5,-y0/(y1-y0))), ("bottom",(.5,(1-y0)/(y1-y0)))):
                    if 0<pos[0]<1 and 0<pos[1]<1:
                        detail(label+" join",*pos)
            for key,ratio in VIEWS[kind].items():
                if key in RATIOS and abs(ratio-RATIOS[key])>1e-5:
                    raise ValueError("屏幕比例与样机不匹配 "+key)
                crop=crop_view(im,ratio,limit=max(1800,manifest["info"]["page_width"]*4//3))
                roi=viewport(im.width/im.height,ratio)
                mapping[key]={"kind":kind,"sha256":row["sha256"],"crop":roi,"ratio":ratio}
                if not island_layout and (key in RATIOS or key=="cover"):
                    screens[key]=crop
                if key=="cover":
                    continue
                # Keep the visual proof separate. The device render only receives unmarked crops.
                tile=crop.copy()
                tile.thumbnail((306,355),LANCZOS)
                pen=ImageDraw.Draw(tile)
                protected=[]
                for box in manifest["plans"][kind]["projected"]:
                    pts=[(v-roi[i%2])/(roi[i%2+2]-roi[i%2]) for i,v in enumerate(box)]
                    if min(pts)<-.001 or max(pts)>1.001:
                        raise ValueError(f"{key} 中存在被裁切的受保护主体")
                    pen.rectangle([round(x*tile.size[i%2]) for i,x in enumerate(pts)],outline="#1fffa1",width=2)
                    protected.append(pts)
                if key in RATIOS:
                    if island_layout and key in ("laptop","tablet","watch","monitor"):
                        clocks[key]=[.5,1.] if manifest["info"]["ui"] else None
                    else:
                        clocks[key]=clock_position(key,protected) if manifest["info"]["ui"] else None
                        if manifest["info"]["ui"] and clocks[key] is None and not (island_layout and key=="fold"):
                            plan["warnings"].append(f"{key} 时钟无安全位置，已隐藏")
                proof.append((key.replace("_"," ").title(), tile))
    sheet(details,base/"review"/"details.jpg",cols=3 if len(details)>4 else 4,cell=(342,370))
    sheet(proof,base/"review"/"fit.jpg",cell=(330,410))
    manifest["info"]["clocks"]=clocks
    manifest["screens"]=mapping
    if island_layout:
        from island import get_frames, draw_pages
        frames,sources=get_frames(base,manifest)
        (base/"showcase").mkdir()
        paths,hashes=draw_pages(frames,manifest,sources,base/"showcase",branding=branding)
        manifest["island"]={"wide":sources["wide"],"clean_cover_background_sha256":hashes}
    else:
        from showcase import render_pages
        paths=render_pages(screens,manifest["info"],base/"showcase",branding=branding)
    manifest["showcase"]=[record(p,base) for p in paths]
    sheet([(p.stem,p) for p in paths],base/"review"/"showcase.jpg")
    sheet([(k.title()+"  "+" x ".join(map(str,row["size"])),base/row["file"])
           for k,row in manifest["wallpapers"].items()],base/"review"/"wallpapers.jpg",4,(320,450))

def package_name(m):
    return m["info"]["issue"]+"-wallpapers.zip"

def showcase_name(m):
    return m["info"]["issue"]+"-showcase.zip"

def _check_zip(path, folder, expected):
    if path.is_symlink() or not path.is_file():
        raise ValueError("压缩包缺失或路径异常 "+path.name)
    try:
        with zipfile.ZipFile(path) as archive:
            if len(archive.infolist())!=len(expected) or set(archive.namelist())!=set(expected):
                raise ValueError("压缩包条目异常 "+path.name)
            for name,sha in expected.items():
                if archive.getinfo(name).file_size!=(folder/name).stat().st_size:
                    raise ValueError("包内文件大小异常 "+name)
                # Reading to EOF also validates the member's CRC.
                with archive.open(name) as handle:
                    if hashlib.file_digest(handle,"sha256").hexdigest()!=sha:
                        raise ValueError("包内文件与已检查图片不符 "+name)
    except zipfile.BadZipFile as exc:
        raise ValueError("压缩包结构或 CRC 异常 "+path.name) from exc

def check(base, require_zip=False, require_showcase_zip=False):
    base=Path(base)
    m=json.loads((base/"manifest.json").read_text(encoding="utf-8"))
    if m.get("status") not in ("review","draft") or set(m["wallpapers"])!=set(DEFAULT):
        raise ValueError("仍有待补画或缺失的壁纸，不能打包")
    if len(m["showcase"])!=6 or set(m["screens"])!={k for d in VIEWS.values() for k in d}:
        raise ValueError("样机映射或展示图数量不完整")
    def validate(row, sub, size):
        p=PurePosixPath(row["file"])
        if len(p.parts)!=2 or p.parts[0]!=sub or not p.name.endswith(".jpg") or "\\" in p.name or ":" in p.name:
            raise ValueError("清单路径无效")
        local=base/sub/p.name
        if local.is_symlink() or local.resolve().parent!=base.resolve()/sub:
            raise ValueError("不接受指向外部的链接")
        if row["size"]!=list(size) or row!=record(local,base):
            raise ValueError("文件与清单不符，请重新生成 "+p.name)
        return p.name
    entries={}
    for kind,row in m["wallpapers"].items():
        target=m["plans"][kind]["size"]
        name=validate(row,"wallpapers",row["size"] if m["info"]["draft"] else target)
        if kind not in name or name in entries:
            raise ValueError("买家文件名重复或类别错误")
        entries[name]=row["sha256"]
        with Image.open(base/row["file"]) as im:
            if not im.info.get("icc_profile"):
                raise ValueError("缺少色彩配置")
        for key,ratio in VIEWS[kind].items():
            link=m["screens"][key]
            if link["sha256"]!=row["sha256"] or link["kind"]!=kind or link["ratio"]!=ratio:
                raise ValueError(f"{key} 与交付版本不一致")
            if link["crop"]!=viewport(row["size"][0]/row["size"][1],ratio):
                raise ValueError("取景记录异常")
    w=m["info"]["page_width"]
    pages={validate(row,"showcase",(w,w*4//3)):row["sha256"] for row in m["showcase"]}
    if len(pages)!=6:
        raise ValueError("展示页重复")
    for folder,names in [("wallpapers",set(entries)),("showcase",set(pages))]:
        if set(p.name for p in (base/folder).iterdir())!=names:
            raise ValueError("发现遗漏或额外文件 "+folder)
    if not m["info"]["issue"].isascii() or not m["info"]["issue"].isdigit():
        raise ValueError("期号无效")
    for path,folder,expected,required in (
        (base/package_name(m),base/"wallpapers",entries,require_zip),
        (base/showcase_name(m),base/"showcase",pages,require_showcase_zip),
    ):
        if not (required or path.exists() or path.is_symlink()):
            continue
        if m["info"]["draft"] or m["status"]!="review":
            raise ValueError("样张不可交付")
        _check_zip(path,folder,expected)
    return m

def pack(base):
    base=Path(base)
    m=check(base)
    if m["info"]["draft"] or m["status"]!="review":
        raise ValueError("不能将预览样张打包")
    buyer=base/package_name(m)
    for path,rows in ((buyer,m["wallpapers"].values()),(base/showcase_name(m),m["showcase"])):
        if path.exists():
            continue
        with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_STORED) as z:
            for row in rows:
                source=base/row["file"]
                z.write(source,arcname=source.name)
    check(base,require_zip=True,require_showcase_zip=True)
    return buyer
