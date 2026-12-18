"""A separate, non-destructive set of six island-style preview pages.
python -B island.py EXISTING_EPISODE --out NEW_FOLDER
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageStat

from devices import _metal, clock_position, device
from framing import LANCZOS, crop_view, viewport
from branding import Branding, arguments as brand_arguments, resolve as resolve_brand, signature, stand_mark
from production import check, record, sheet, write_json
from showcase import _font

NAMES = ("cover","phone","wide","fold-pair","collection","desktop")
PAPER = (254,254,251)
DARK = (20,28,40)

def get_frames(base, data):
    frames, sources = {}, {}
    for kind,row in data["wallpapers"].items():
        with Image.open(base/row["file"]) as im:
            for name,info in data["screens"].items():
                if info["kind"] != kind or name in ("short_phone","long_phone","portrait_tablet"):
                    continue
                frames[name]=crop_view(im,info["ratio"],limit=max(2000, data["info"]["page_width"]*4//3))
                sources[name]=dict(info)
            if kind=="tablet":
                # Use the slightly narrower view only when it clears the marked subjects.
                for ratio in (11/16,3/4):
                    box=viewport(im.width/im.height,ratio)
                    protected=[[(v-box[i%2])/(box[2+i%2]-box[i%2]) for i,v in enumerate(b)]
                               for b in data["plans"][kind]["projected"]]
                    if all(min(b)>=-.001 and max(b)<=1.001 for b in protected):
                        break
                else:
                    raise ValueError("宽屏会截断保护框")
                frames["wide"]=crop_view(im,ratio,limit=2100)
                sources["wide"]=dict(kind=kind,sha256=row["sha256"],crop=box,ratio=ratio,
                                     clock=clock_position("fold",protected) if data["info"]["ui"] else None)
    return frames,sources

def silver_box(width):
    w=width
    h=round(w*.455)
    case=Image.new("RGBA",(w,h+round(.04*w)))
    pen=ImageDraw.Draw(case)
    pen.rounded_rectangle((.07*w,h-.02*w,.93*w,h+.031*w),round(.02*w),(48,53,61))
    pen.rounded_rectangle((.075*w,h,.925*w,h+.013*w),round(.006*w),(132,137,143))
    mask=Image.new("L",(w,h))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),round(w*.032),255)
    body=_metal(w,h,[(0,111),(.015,222),(.036,249),(.085,186),(.21,208),(.82,232),
                     (.94,243),(.97,201),(.988,238),(1,124)],True)
    case.paste(body,(0,0),mask)
    for x in (.158,.236):
        pen.rounded_rectangle((x*w,.735*h,(x+.014)*w,.827*h),width*.007,(40,43,47))
    pen.rounded_rectangle((.31*w,.767*h,.435*w,.795*h),width*.004,(38,40,44))
    pen.ellipse((.846*w,.757*h,.858*w,.783*h),PAPER)
    return case

def badges(width):
    w=width*3
    dots=Image.new("RGBA",(w,w))
    d=ImageDraw.Draw(dots)
    d.ellipse((1,1,w-1,w-1),fill=(*PAPER,242))
    result=[]
    for i,(left,top,right,bot) in enumerate(((.34,.18,.66,.81),(.27,.19,.73,.81),(.15,.27,.85,.68),(.29,.27,.71,.73))):
        img=dots.copy()
        dd=ImageDraw.Draw(img)
        dd.rounded_rectangle((left*w,top*w,right*w,bot*w),round(w*(.10 if i==3 else .043)),
                             outline=DARK,width=round(.038*w))
        if i==2:
            dd.line((.5*w,.68*w,.5*w,.77*w),fill=DARK,width=round(.036*w))
            dd.line((.35*w,.77*w,.65*w,.77*w),fill=DARK,width=round(.037*w))
        elif i==3:
            for y in (.166,.705):
                dd.rounded_rectangle((.385*w,y*w,.615*w,(y+.125)*w),round(.029*w),fill=DARK)
            dd.line([(.5*w,.36*w),(.5*w,.51*w),(.59*w,.56*w)],fill=DARK,width=round(.029*w))
        else:
            dd.line((.43*w,.738*w,.57*w,.738*w),fill=DARK,width=round(.023*w))
        result.append(img.resize((width,width),LANCZOS))
    return result

def draw_pages(frames, data, sources, out, branding=None):
    from island_devices import wide_layer, pair_layer
    info=data["info"]
    goal=info["page_width"]
    w=max(1500,goal)
    h=w*4//3
    def s(n): return round(n*w/1200)
    issue=info["issue"]
    clocks=info["clocks"]
    ui=info["ui"]
    if branding is None:
        branding=Branding()
    branding.record(info)
    info["layout"]="island"
    info["page_clocks"]={"3":{"wide":sources["wide"]["clock"]},"4":{"phone":clocks["phone"]}}
    # Only the clean, unbranded base enters this blur. No colour remap or extra zoom.
    cover=frames["cover"].resize((w,h),LANCZOS)
    backdrop=cover.resize((360,480),LANCZOS).filter(ImageFilter.GaussianBlur(16.8)).resize((w,h),Image.Resampling.BICUBIC)
    pages=[]
    hashes=[]

    def start():
        base=backdrop.copy()
        hashes.append(hashlib.sha256(base.tobytes()).hexdigest())
        return base

    def caption_ink(x0,y0,x1,y1):
        # Sample one block before any lines are painted, so its type stays consistent.
        patch=page.crop(tuple(s(v) for v in (x0,y0,x1,y1))).resize((32,16),Image.Resampling.BOX)
        luma=sorted(patch.convert("L").tobytes())
        if luma[len(luma)//8]<124 or luma[len(luma)//2]<165:
            return PAPER
        r,g,b=ImageStat.Stat(patch).mean[:3]
        return (51,35,32) if r>b+6 else DARK

    def text(x,y,string,size,limit,weight="regular",left=False,ink=PAPER):
        if not string: return
        f=_font(s(size),weight,not string.isascii())
        if f.getlength(string)>s(limit):
            f=_font(max(1,int(s(size)*s(limit)/f.getlength(string))),weight,not string.isascii())
        a,b,c,d=f.getbbox(string)
        pad=max(5,s(size*.42))
        mask=Image.new("L",(c-a+2*pad,d-b+2*pad))
        ImageDraw.Draw(mask).text((pad-a,pad-b),string,fill=255,font=f)
        px=s(x)-pad-(0 if left else (c-a)//2)
        py=s(y)-pad-(d-b)//2
        if ink==PAPER:
            lum=ImageStat.Stat(page.crop((px+pad,py+pad,px+pad+c-a,py+pad+d-b)).convert("L")).mean[0]
            opacity=.91 if lum>150 else .52
            for blur,dy,op in ((.098,.061,opacity),(.023,.016,opacity*.38)):
                a2=mask.filter(ImageFilter.GaussianBlur(max(.6,s(size*blur)))).point(lambda v: round(op*v))
                page.paste((13,24,41),(px,py+s(size*dy),px+mask.width,py+s(size*dy)+mask.height),a2)
        page.paste(ink,(px,py,px+mask.width,py+mask.height),mask)

    def floating(layer,cx,top,shadow=True):
        px,py=s(cx)-layer.width//2,s(top)
        if px<0 or py<0 or px+layer.width>w or py+layer.height>h:
            raise ValueError("设备出界")
        if shadow:
            mask=Image.new("L",(w,h))
            mask.paste(layer.getchannel("A"),(px,py))
            for blur,dy,op in ((24,19,.24),(6,5,.15)):
                v=mask.filter(ImageFilter.GaussianBlur(s(blur))).point(lambda z:round(z*op))
                page.paste((5,14,27),(0,s(dy),w,h+s(dy)),v)
        page.paste(layer,(px,py),layer)

    def show(name,width,cx,top):
        number=len(pages)+1
        clock=clocks[name]
        if number in (5,6):
            clock=[.5,1.] if ui else None
            if name!="phone": clocks[name]=clock
        info["page_clocks"].setdefault(str(number),{})[name]=clock
        floating(device(name,frames[name],s(width),ui=ui,clock=clock),cx,top)

    def footer(small=False):
        if not branding:
            return
        cx,cy,radius=(948,1454,164) if small else (600,1517,212)
        ink=caption_ink(cx-radius,cy-19,cx+radius,cy+19)
        row=signature(branding,small,s,_font,ink)
        if branding.brand and ink==PAPER:
            pad=s(10)
            mask=Image.new("L",(row.width+2*pad,row.height+2*pad))
            mask.paste(row.getchannel("A"),(pad,pad))
            shadow=Image.new("RGBA",mask.size,(24,15,20))
            shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(s(2 if small else 3))).point(lambda v: round(.68*v)))
            floating(shadow,cx,cy+1.5-shadow.height*600/w,False)
        floating(row,cx,cy-row.height*600/w,False)

    def finish():
        if info["draft"]:
            pen=ImageDraw.Draw(page)
            pen.rounded_rectangle((s(28),s(34),s(166),s(95)),radius=s(10),fill=(254,224,160))
            text(97,64,"样张",34,114,"bold",ink=DARK)
        i=len(pages)
        export=page.resize((goal,goal*4//3),LANCZOS) if w!=goal else page
        path=out/f"{i+1:02d}-{NAMES[i]}.jpg"
        with path.open("xb") as fh:
            export.save(fh,format="JPEG",quality=96,subsampling=0)
        pages.append(path)

    page=cover.copy()
    head=caption_ink(402,77,854,147)
    text(479,112,issue,83,166,"bold",ink=head)
    ImageDraw.Draw(page).line((s(576),s(79),s(576),s(144)),fill=head,width=s(4))
    text(599,95,"WALLPAPER SERIES",23,257,left=True,ink=head)
    text(599,129,"MULTI-DEVICE EDITION",22,260,left=True,ink=head)
    footer()
    finish()

    page=start()
    show("phone",640,409,138)
    head=caption_ink(790,494,1100,637)
    text(947,524,"一套四张壁纸",49,335,"bold",ink=head)
    text(947,610,"适配多种屏幕",49,335,"bold",ink=head)
    group=caption_ink(818,915,1063,1061)
    text(940,952,"#"+issue,84,322,ink=group)
    text(940,1043,"WALLPAPER SET",27,310,"bold",ink=group)
    for index,icon in enumerate(badges(s(64))):
        floating(icon,811+86*index,1092,False)
    details=caption_ink(783,1217,1118,1375)
    text(783,1238,"手机壁纸分辨率",29,308,"bold",True,details)
    sw,sh=info["phone_size"]
    text(783,1301,f"{sw} × {sh}",51,338,"bold",True,details)
    text(783,1359,"显示范围随屏幕比例而变",26,331,"regular",True,details)
    footer(small=True)
    finish()

    page=start()
    text(600,244,"宽屏手机",94,985,ink=caption_ink(403,192,797,291))
    layer=wide_layer(frames["wide"],w,ui=ui,clock=sources["wide"]["clock"])
    page.paste(layer,(0,0),layer)
    finish()

    page=start()
    text(600,212,"折叠屏",94,930,ink=caption_ink(457,162,743,262))
    layer=pair_layer(frames["phone"],frames["fold"],w,ui=ui,clock=clocks["phone"])
    page.paste(layer,(0,0),layer)
    finish()

    page=start()
    show("laptop",1100,600,142)
    show("tablet",562,345,887)
    show("watch",112,790,1104)
    show("phone",180,1036,923)
    text(600,1395,"适配多种设备",92,1100,ink=caption_ink(317,1349,883,1441))
    finish()

    page=start()
    text(600,282,"原创持续更新",94,1060,ink=caption_ink(314,235,886,329))
    show("monitor",1040,600,411)
    sticker=stand_mark(branding,s,_font)
    if sticker is not None:
        floating(sticker,600,1095-sticker.height*600/w,False)
    floating(silver_box(s(278)),933,1050)
    finish()
    if len(set(hashes))!=1 or len(hashes)!=5:
        raise RuntimeError("背景不一致")
    return pages, hashes

def generate(episode,dest,branding=None):
    data=check(episode)
    frames, sources=get_frames(episode,data)
    dest.mkdir(exist_ok=False,parents=True)
    pages, hashes=draw_pages(frames,data,sources,dest,branding=branding)
    review=dest/"review"
    review.mkdir()
    sheet([(f"{i:02d}",p) for i,p in enumerate(pages,1)],review/"showcase.jpg",cell=(430,590))
    files=[record(p,dest) for p in pages]
    assert len(files)==6 and all(3*f["size"][1]==4*f["size"][0] for f in files)
    write_json(review/"layout.json",dict(layout="island",edition=data["info"],screens=sources,
               clean_cover_background_sha256=hashes,showcase=files))
    print(review/"showcase.jpg")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description="从已验收的单期文件夹生成海岛风格六页展示图，不改原文件")
    parser.add_argument("episode",type=Path)
    parser.add_argument("--out",required=True,type=Path)
    brand_arguments(parser)
    args=parser.parse_args()
    generate(args.episode,args.out,resolve_brand(args))
