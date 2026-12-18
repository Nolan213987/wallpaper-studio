"""Isolated regression suite using synthetic wallpaper and a local test portrait."""
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
import zipfile

from PIL import Image, ImageDraw
from framing import DEFAULT, VIEWS, plan, read_image, render, viewport, placement, subjects
from production import check, digest, pack

CLI=Path(__file__).resolve().with_name("studio.py")

class TestStudio(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="ws-test-")
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.image=self.base/"测试 图片.png"
        im=Image.new("RGB",(1280,720),"#24568c")
        ImageDraw.Draw(im).ellipse((591,319,689,418),fill="#ffe488")
        im.save(self.image)
        self.opts={"sizes":{"phone":[360,780],"tablet":[640,640],"desktop":[960,540],"watch":[320,400]},
                   "protect":[[.458,.44,.542,.59]],"focus":[.5,.52]}

    def cli(self,*args,code=0):
        run=subprocess.run([sys.executable,"-B",str(CLI),*map(str,args)],
                         env={**os.environ,"PYTHONIOENCODING":"utf-8"},capture_output=True,encoding="utf-8")
        self.assertEqual(run.returncode,code,run.stdout+run.stderr)
        return run.stdout

    def generate(self,name,opts,*args,code=0):
        dst=self.base/name
        path=dst.with_suffix(".json")
        path.write_text(json.dumps(opts),encoding="utf-8-sig")
        self.cli("build",self.image,"--out",dst,"--config",path,"--page-width",600,*args,code=code)
        return dst/("001-"+self.image.stem)

    def test_random_protected_rectangles(self):
        rng=random.Random(1729)
        for i in range(500):
            w,h=rng.randint(300,4500),rng.randint(300,4500)
            x,y=rng.uniform(.005,.85),rng.uniform(.005,.85)
            boxes=[[x,y,x+.11,y+.1]]
            if i%2==0: boxes.append([.7,.5,.89,.7])
            kind=list(DEFAULT)[i%4]
            a,b=DEFAULT[kind]
            r=plan((w,h),(a,b),kind,[x+.05,y+.05],boxes,zoom=rng.uniform(1,2.1))
            left,top,right,bottom=r["crop"]
            self.assertAlmostEqual((right-left)*w/((bottom-top)*h),a/b,places=6)
            for ratio in VIEWS[kind].values():
                zone=viewport(a/b,ratio)
                for box in r["projected"]:
                    for j in range(2):
                        self.assertGreaterEqual(box[j],zone[j]-1e-6)
                        self.assertLessEqual(box[j+2],zone[j+2]+1e-6)

    def test_orientation_alpha_and_coordinates(self):
        path=self.base/"rot.jpg"
        exif=Image.Exif()
        exif[274]=6
        Image.new("RGB",(900,400),"#192939").save(path,exif=exif)
        im=read_image(path)
        self.assertEqual(im.size,(400,900))
        self.assertFalse(im.getexif())
        path=self.base/"transparent.png"
        Image.new("RGBA",(300,300),(10,4,30,0)).save(path)
        with self.assertRaises(ValueError): read_image(path)
        self.assertEqual(read_image(path,"#ffffff").getpixel((1,1)),(255,255,255))
        for opts in ({"protect":[[.7,0,.2,1]]},{"focus":[2,0]},{"focus":[float("nan"),.5]}):
            with self.assertRaises(ValueError): subjects(im,opts)

    def test_clock_clearance(self):
        from devices import clock_position
        self.assertEqual(clock_position("phone",[[.3,.4,.8,.6]]),[.5,1.])
        self.assertNotEqual(clock_position("phone",[[.35,.09,.56,.23]])[0],.5)
        self.assertIsNone(clock_position("watch",[[0.,.06,1.,.36]]))

    def test_deliverables_and_tamper(self):
        before=digest(self.image)
        base=self.generate("normal",self.opts)
        self.assertEqual(digest(self.image),before)
        self.cli("build",self.image,"--out",base.parent,code=1)
        z=pack(base)
        self.cli("verify",base,"--require-zip","--require-showcase-zip")
        with zipfile.ZipFile(z) as archive:
            self.assertEqual(len(archive.namelist()),4)
            self.assertTrue(all("/" not in n and n.endswith(".jpg") for n in archive.namelist()))
        m=check(base,True)
        previews=base/"001-showcase.zip"
        with zipfile.ZipFile(previews) as archive:
            self.assertEqual(len(archive.namelist()),6)
            self.assertCountEqual(archive.namelist(),[Path(v["file"]).name for v in m["showcase"]])
            self.assertIsNone(archive.testzip())
        self.assertEqual(m["info"]["phone_size"],[360,780])
        self.assertTrue((base/"review"/"details.jpg").is_file())
        self.assertEqual(m["screens"]["tablet"]["sha256"],m["screens"]["fold"]["sha256"])
        self.assertTrue(all(p["size"]==[600,800] for p in m["showcase"]))
        self.assertEqual(m["info"]["brand"],"")
        self.assertNotIn("avatar_sha256",m["info"])
        self.assertEqual([Path(p["file"]).stem for p in m["showcase"]],
                         ["01-cover","02-phone","03-wide","04-fold-pair","05-collection","06-desktop"])
        self.assertEqual(m["info"]["page_clocks"]["5"],{k:[.5,1.] for k in ("laptop","tablet","watch","phone")})
        self.assertEqual(m["info"]["page_clocks"]["6"],{"monitor":[.5,1.]})
        hashes=m["island"]["clean_cover_background_sha256"]
        self.assertEqual((len(hashes),len(set(hashes))),(5,1))
        self.assert_brand_variants(base,m)
        packaged=previews.read_bytes()
        with zipfile.ZipFile(previews,"a") as archive:
            archive.writestr("unexpected.txt",b"extra")
        self.cli("verify",base,"--require-zip","--require-showcase-zip",code=1)
        previews.write_bytes(packaged)
        with (base/m["wallpapers"]["phone"]["file"]).open("ab") as f: f.write(b"changed")
        with self.assertRaises(ValueError): pack(base)

    def assert_brand_variants(self,base,plain):
        # Use the unbranded run as baseline. ICC profiles may contain different creation times.
        def pixels(folder,manifest):
            result={}
            for key,row in manifest["wallpapers"].items():
                with Image.open(folder/row["file"]) as image:
                    result[key]=(image.size,hashlib.sha256(image.convert("RGB").tobytes()).digest())
            return result

        expected=pixels(base,plain)
        avatar=self.base/"头像 图案.png"
        Image.new("RGB",(160,120),"#ff0055").save(avatar)
        fingerprint=digest(avatar)
        variants={"plain":[v["sha256"] for v in plain["showcase"]]}
        for mode,portrait,name in [("face",True,""),("text",False,"云朵 Studio"),("both",True,"云朵 Studio")]:
            flags=["--avatar",avatar] if portrait else []
            if name:
                flags.extend(["--brand",name])
            folder=self.generate(mode,self.opts,*flags)
            m=check(folder)
            self.assertEqual(m["info"]["brand"],name)
            if portrait:
                self.assertEqual(m["info"]["avatar_sha256"],fingerprint)
            else:
                self.assertNotIn("avatar_sha256",m["info"])
            for row in m["showcase"][:2]:
                # The synthetic portrait is the only magenta element on these blue pages.
                with Image.open(folder/row["file"]) as image:
                    band=image.crop((0,image.height*4//5,image.width,image.height))
                    red,green,blue=band.split()
                    mask=red.point(lambda x: 255 if x>200 else 0)
                    mask.paste(0,mask=green.point(lambda x: 255 if x>60 else 0))
                    bounds=mask.getbbox()
                    self.assertEqual(bool(bounds),portrait)
                    if portrait:
                        disc=mask.crop(bounds)
                        self.assertLessEqual(abs(disc.width-disc.height),2)
                        area=disc.histogram()[255]/(disc.width*disc.height)
                        self.assertTrue(.65<area<.90,area)
            self.assertEqual(pixels(folder,m),expected,mode)
            variants[mode]=[v["sha256"] for v in m["showcase"]]
        self.assertEqual(digest(avatar),fingerprint)
        for page in (0,1):
            self.assertEqual(len({v[page] for v in variants.values()}),4)
        for page in (2,3,4):
            self.assertEqual(len({v[page] for v in variants.values()}),1)
        self.assertEqual(variants["plain"][5],variants["face"][5])
        self.assertEqual(variants["text"][5],variants["both"][5])
        self.assertNotEqual(variants["plain"][5],variants["text"][5])

    def test_profile_is_opt_in(self):
        from argparse import ArgumentParser
        from branding import arguments, resolve
        parser=ArgumentParser()
        arguments(parser)
        profile=self.base/"personal.json"
        profile.write_text(json.dumps(dict(brand="Sample",avatar="portrait.png",
                                            tagline="Studio",wordmark="logo.png")),encoding="utf8")
        Image.new("RGB",(250,180),"#abeeea").save(self.base/"portrait.png")
        im=Image.new("RGBA",(90,36))
        ImageDraw.Draw(im).rectangle((5,5,74,28),fill="white")
        im.save(self.base/"logo.png")
        def use(*flags):
            return resolve(parser.parse_args(["--profile",str(profile),*flags]))
        saved=use()
        self.assertEqual(saved.avatar.size,(180,180))
        self.assertEqual(saved.avatar.getpixel((0,0))[3],0)
        self.assertIsNotNone(saved.wordmark)
        self.assertFalse(use("--unbranded"))
        self.assertFalse(use("--no-brand","--no-avatar"))
        custom=use("--brand","日光","--no-avatar")
        self.assertEqual((custom.brand,custom.tagline,custom.avatar,custom.wordmark),("日光","",None,None))
        info={}
        saved.record(info)
        resolve(parser.parse_args([])).record(info)
        self.assertEqual(info,{"brand":""})
        with self.assertRaises(ValueError):
            use("--avatar",str(self.base/"missing.png"))

    def test_classic_layout(self):
        m=check(self.generate("classic",self.opts,"--layout","classic"))
        self.assertEqual(m["info"]["layout"],"classic")
        self.assertNotIn("avatar_sha256",m["info"])
        self.assertEqual(len(m["showcase"]),6)

    def test_draft_batch_and_error_isolation(self):
        folder=self.base/"inputs"
        folder.mkdir()
        for i,size in enumerate([(840,450),(450,840),(540,540)]):
            Image.new("RGB",size,("#203448","#f5dec9","#e95c39")[i]).save(folder/f"{i}.png")
        (folder/"9.png").write_bytes(b"not an image")
        out=self.base/"batch"
        self.cli("build",folder,"--out",out,"--draft","--issue","098","--no-ui","--page-width",600,code=1)
        rows=json.loads((out/"run.json").read_text(encoding="utf8"))
        self.assertEqual([i["status"] for i in rows],["draft","draft","draft","error"])
        self.assertEqual(rows[2]["folder"],"100-2")
        for item in rows[:3]:
            m=check(out/item["folder"])
            self.assertTrue(all(c is None for group in m["info"]["page_clocks"].values() for c in group.values()))
            with self.assertRaises(ValueError): pack(out/item["folder"])
        self.assertFalse(list(out.rglob("*.zip")))

    def test_extension_and_recomposition(self):
        self.opts["protect"]=[[.13,.4,.26,.64],[.75,.4,.86,.64]]
        base=self.generate("partial",self.opts,code=2)
        with self.assertRaises(ValueError): pack(base)
        data=json.loads((base/"manifest.json").read_text(encoding="utf-8"))
        self.assertIn("phone",data["pending"])
        overrides={}
        im=read_image(self.image)
        for key in data["pending"]:
            spec=data["plans"][key]
            wh=spec["size"]
            with Image.open(base/"extensions"/(key+"-guide.png")) as guide:
                self.assertEqual(guide.getchannel("A").getextrema(),(0,255))
            bg=Image.new("RGB",wh,(34,83,138))
            with self.assertRaises(ValueError): render(im,spec,wh,Image.new("RGB",(30,90)))
            frame=render(im,spec,wh,bg)
            src,dst=placement(im,spec,wh)
            w,h=dst[2]-dst[0],dst[3]-dst[1]
            expected=im.resize((w,h),Image.Resampling.LANCZOS,box=src)
            self.assertEqual(frame.getpixel((dst[0]+w//2,dst[1]+h//2)),expected.getpixel((w//2,h//2)))
            canvas=Image.new("RGB",(wh[0]*2,wh[1]),"magenta")
            canvas.paste(bg,(wh[0]//2,0))
            canvas.save(self.base/(key+".png"))
            overrides[key]={"extension":key+".png","extension_crop":[.25,0,.75,1]}
        overrides["watch"]={"source":self.image.name,"method":"recompose","protect":[[.46,.45,.54,.57]],"zoom":1.5}
        done=self.generate("final",{**self.opts,"versions":overrides})
        self.assertTrue(pack(done).is_file())
        self.assertTrue(check(done,True)["plans"]["phone"]["extension"])

if __name__=="__main__":
    unittest.main(verbosity=2)
