"""Wallpaper Studio CLI. All file operations stay local, with no replacement of existing runs."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

from framing import DEFAULT, PROFILE, guide, plan, read_image, render, subjects, valid_coords
from production import check, digest, pack, previews, record, sheet, write_json
from branding import arguments as brand_arguments, resolve as resolve_brand

FORMATS={".jpg",".jpeg",".png",".webp",".bmp",".tiff",".tif"}
ASPECT={"phone":(.36,.66),"tablet":(.72,1.42),"desktop":(1.30,2.5),"watch":(.65,1.1)}

def keys(data, allowed, hint):
    if not isinstance(data,dict) or set(data)-set(allowed):
        raise ValueError(f"{hint} 包含未知字段或类型错误，支持 {sorted(allowed)}")

def configure(path):
    cfg=json.loads(path.read_text(encoding="utf-8-sig")) if path else {}
    keys(cfg,{"focus","protect","matte","sizes","versions"},"配方")
    for field in ("sizes","versions"):
        keys(cfg.get(field,{}),DEFAULT,field)
    for kind,size in cfg.get("sizes",{}).items():
        if not isinstance(size,list) or len(size)!=2 or any(type(v)!=int or not 240<=v<=12000 for v in size):
            raise ValueError(kind+" 的宽高须为 240 到 12000 的整数")
        if not ASPECT[kind][0]<=size[0]/size[1]<=ASPECT[kind][1] or size[0]*size[1]>64_000_000:
            raise ValueError(kind+" 的输出比例或面积超出此类预设")
    for item in cfg.get("versions",{}).values():
        keys(item,{"focus","protect","source","method","extension","extension_crop","zoom"},"版本")
        if "extension_crop" in item:
            if "extension" not in item:
                raise ValueError("extension_crop 需要配合 extension 使用")
            valid_coords(item["extension_crop"],4)
        if "source" in item:
            if "extension" in item or item.get("method") not in ("recompose","outpaint","superres"):
                raise ValueError("独立原稿须标记 method 为 recompose、outpaint 或 superres，不能再指定 extension")
        elif "method" in item:
            raise ValueError("method 仅用于独立原稿")
    return cfg

def build(source, config, base, issue, args):
    cfg=configure(config)
    home=config.parent if config else source.parent
    original=read_image(source,cfg.get("matte"))
    fingerprint=digest(source)
    info=dict(issue=issue,title=args.title,draft=args.draft,
              ui=not args.no_ui,page_width=args.page_width,layout=args.layout)
    args.branding.record(info)
    m=dict(schema=1,info=info,source={"file":source.name,"size":list(original.size),
            "sha256":fingerprint},plans={},wallpapers={},pending=[],showcase=[],screens={})
    main=subjects(original,cfg)
    buyer=base/"wallpapers"
    proof=base/"review"
    for d in (buyer,proof): d.mkdir(parents=True,exist_ok=False)
    for kind,default in DEFAULT.items():
        opts=cfg.get("versions",{}).get(kind,{})
        size=cfg.get("sizes",{}).get(kind,default)
        img=original
        if "source" in opts:
            alt=(home/opts["source"]).resolve(strict=True)
            img=read_image(alt,cfg.get("matte"))
            focus,boxes=subjects(img,opts)
        elif "focus" in opts or "protect" in opts:
            merged={**cfg,**opts}
            if "protect" in opts and "focus" not in opts:
                merged.pop("focus",None)
            focus,boxes=subjects(img,merged)
        else:
            focus,boxes=main
        spec=plan(img.size,size,kind,focus,boxes,opts.get("zoom",1))
        m["plans"][kind]=spec
        if "source" in opts:
            spec["alternate"]={"file":alt.name,"sha256":digest(alt),"method":opts["method"]}
            spec["warnings"].append("使用独立原稿，核对与原设计一致性")
        bg=None
        if "extension" in opts:
            ext=(home/opts["extension"]).resolve(strict=True)
            # Reject transparent guides even if the original had a configured matte.
            bg=read_image(ext)
            if "extension_crop" in opts:
                area=tuple(round(v*bg.size[i%2]) for i,v in enumerate(opts["extension_crop"]))
                if min(area[2]-area[0],area[3]-area[1])<32:
                    raise ValueError("补画底图取景区域过小")
                bg=bg.crop(area)
            spec["extension"]={"file":ext.name,"size":list(bg.size),"sha256":digest(ext),
                               "crop":opts.get("extension_crop",[0,0,1,1])}
            spec["warnings"].append("补画合成，核对接缝、主体与边缘清晰度")
            if bg.width<size[0] or bg.height<size[1]:
                spec["warnings"].append("扩展区由较小底图放大，需核查细节")
        if spec["extend"] and bg is None:
            guide_dir=base/"extensions"
            guide_dir.mkdir(exist_ok=True)
            spec["guide_box_px"]=guide(img,spec,guide_dir/(kind+"-guide.png"))
            m["pending"].append(kind)
            if img is not original: img.close()
            continue
        export_size=tuple(size)
        if args.draft:
            scale=min(1.,1200/max(size))
            export_size=tuple(round(v*scale) for v in size)
        result=render(img,spec,export_size,bg)
        name=f"{issue}-{kind}-{result.width}x{result.height}.jpg"
        file=buyer/name
        with file.open("xb") as handle:
            result.save(handle,format="JPEG",quality=97,subsampling=0,icc_profile=PROFILE)
        result.close()
        if bg: bg.close()
        if img is not original: img.close()
        m["wallpapers"][kind]=record(file,base)
    original.close()
    if digest(source)!=fingerprint:
        raise ValueError("运行中输入文件发生变化，请重新取图")
    if m["pending"]:
        m["status"]="needs_extension"
        rows=[(k.title(),base/row["file"]) for k,row in m["wallpapers"].items()]
        rows += [(k.title()+"  /  extend",base/"extensions"/(k+"-guide.png")) for k in m["pending"]]
        sheet(rows,proof/"pending.jpg",4,(310,430))
    else:
        m["status"]="draft" if args.draft else "review"
        info["phone_size"]=m["wallpapers"]["phone"]["size"]
        previews(base,m,branding=args.branding)
    write_json(base/"manifest.json",m)
    if not m["pending"]: check(base)
    return dict(folder=base.name,status=m["status"],pending=m["pending"],
                warnings={k:v["warnings"] for k,v in m["plans"].items() if v["warnings"]})

def run_batch(args):
    args.branding=resolve_brand(args)
    files=[]
    for p in args.inputs:
        p=p.resolve(strict=True)
        if p.is_dir():
            files.extend(sorted((x for x in p.iterdir() if x.is_file() and x.suffix.lower() in FORMATS
                                 and x.resolve() not in args.branding.files),
                                key=lambda x:(x.name.casefold(),x.name)))
        else:
            files.append(p)
    files=list(dict.fromkeys(files))
    if not files: raise ValueError("没有可用图像")
    if args.config and len(files)!=1: raise ValueError("多图时使用 --configs 指定配方文件夹")
    if args.configs and not args.configs.is_dir(): raise ValueError("配方目录不存在")
    if args.configs and len({p.stem.casefold() for p in files})!=len(files):
        raise ValueError("批量配方按文件主名匹配，请避免同名")
    if not (args.issue.isascii() and args.issue.isdigit() and len(args.issue)<=8):
        raise ValueError("期号使用 1 到 8 位数字")
    if not (600<=args.page_width<=2400 and args.page_width%3==0):
        raise ValueError("展示宽度须在 600 到 2400 之间，且可被 3 整除")
    if len(args.title)>32:
        raise ValueError("标题请控制在 32 字以内")
    root=args.out.resolve()
    root.mkdir(parents=True,exist_ok=False)
    records=[]
    for i,path in enumerate(files):
        issue=str(int(args.issue)+i).zfill(len(args.issue))
        base=root/(issue+"-"+path.stem[:55].rstrip(" ."))
        try:
            cfg=args.config
            if args.configs:
                cfg=args.configs/(path.stem+".json")
                if not cfg.is_file():
                    raise ValueError("未找到同名配方 "+cfg.name)
            result=build(path,cfg,base,issue,args)
        except Exception as exc:
            result=dict(folder=base.name,status="error",message=str(exc))
        records.append(result)
        print(json.dumps(result,ensure_ascii=False),flush=True)
    write_json(root/"run.json",records)
    if any(r["status"]=="error" for r in records): return 1
    if any(r["status"]=="needs_extension" for r in records): return 2
    return 0

def main():
    parser=argparse.ArgumentParser(description="本地多端壁纸、样机、买家 ZIP 与验收")
    commands=parser.add_subparsers(dest="cmd",required=True)
    b=commands.add_parser("build",help="单图或文件夹生产，输出到全新运行目录")
    b.add_argument("inputs",nargs="+",type=Path)
    b.add_argument("--out",type=Path,required=True)
    b.add_argument("--issue",default="001")
    brand_arguments(b)
    b.add_argument("--layout",choices=("island","classic"),default="island",
                   help="默认海岛六页展示，可选 classic 旧版")
    b.add_argument("--title",default="")
    b.add_argument("--page-width",type=int,default=1179)
    b.add_argument("--draft",action="store_true",help="缩小预检，不可打包")
    b.add_argument("--no-ui",action="store_true")
    group=b.add_mutually_exclusive_group()
    group.add_argument("--config",type=Path,help="单图 JSON 配方")
    group.add_argument("--configs",type=Path,help="目录中每个输入对应一个同名 JSON")
    for cmd in ("pack","verify"):
        c=commands.add_parser(cmd,help="按单期目录打包" if cmd=="pack" else "复核文件和清单")
        c.add_argument("folder",type=Path,nargs="+")
        if cmd=="verify":
            c.add_argument("--require-zip",action="store_true",help="必须有四张纯壁纸的买家包")
            c.add_argument("--require-showcase-zip",action="store_true",help="必须有六张商品图的展示包")
    args=parser.parse_args()
    try:
        if args.cmd=="build": return run_batch(args)
        failed=False
        for base in args.folder:
            try:
                if args.cmd=="pack":
                    path=pack(base)
                    print(path)
                    print(path.with_name(path.name.replace("-wallpapers.zip","-showcase.zip")))
                else:
                    m=check(base,args.require_zip,args.require_showcase_zip)
                    print(f"OK {base} | {m['status']} | 4 wallpapers, 6 pages")
            except Exception as exc:
                print(f"ERROR {base} | {exc}",file=sys.stderr)
                failed=True
        return int(failed)
    except Exception as exc:
        print(f"ERROR {exc}",file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
