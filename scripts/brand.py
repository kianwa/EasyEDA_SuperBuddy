#!/usr/bin/env python3
"""Maintainer tool: rebuild the mascot logo, badges and promotional images. Needs Pillow and Noto Sans SC.

The mascot is an original capybara drawn for this project: caramel fur, a lightning-bolt tuft for high
current and a check badge for evidence. It is not derived from any existing character. If
docs/assets/logo-master.png exists it is used as the logo; otherwise the capybara is drawn from the shape list.
Run from anywhere: python -B scripts/brand.py [--font /path/to/NotoSansSC-VF.ttf]
"""
import argparse
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from superbuddy import VERSION  # noqa: E402

NAVY, NIGHT, EDGE, COPPER, TEAL, SPARK = "#17335F","#0B1A33","#2C4C80","#FF9F1C","#19C39A","#FFD23F"
FUR, SHADE, MUZZLE, NOSE, INK, BLUSH, WHITE = "#C8894A","#9C6532","#EFC690","#5A381F","#2A190E","#E79A7C","#FFFFFF"
TILE = 112


def arc(cx,cy,rx,ry,start,end,steps=12):
    return [(round(cx+rx*math.cos(math.radians(start+(end-start)*i/steps)),1),
             round(cy+ry*math.sin(math.radians(start+(end-start)*i/steps)),1)) for i in range(steps+1)]


BOLT = ((286,34),(226,118),(262,118),(244,178),(308,94),(270,94))
# Geometry on a 512 grid, back to front: (kind, colour, data[, width]).
LOGO = (
    [("stroke",EDGE,pts,7) for pts in (((34,150),(84,150),(112,122)),((478,214),(440,214),(418,192)),((56,456),(118,456)))] +
    [("oval",EDGE,(x,y,12,12)) for x,y in ((34,150),(478,214),(56,456))] +
    [("oval",NIGHT,(x,y,5,5)) for x,y in ((34,150),(478,214),(56,456))] +
    [("oval",FUR,(cx,158,32,28)) for cx in (138,374)] + [("oval",SHADE,(cx,160,16,14)) for cx in (138,374)] +
    [("round",FUR,(104,140,408,456,118)),("round",MUZZLE,(124,292,388,446,78))] +
    [("oval",NOSE,(x,328,10,7)) for x in (228,284)] +
    [("stroke",INK,((256,344),(256,362)),8),
     ("stroke",INK,arc(240,362,16,13,170,0)+arc(272,362,16,13,180,10)[1:],8)] +
    [("stroke",INK,pts,13) for pts in (((150,246),(190,246)),((322,246),(362,246)))] +
    [("oval",BLUSH,(x,296,26,14)) for x in (140,372)] +
    [("stroke",NIGHT,BOLT+BOLT[:2],12),("shape",SPARK,BOLT),
     ("oval",NIGHT,(402,408,64,64)),("oval",TEAL,(402,408,53,53)),("stroke",WHITE,((376,408),(395,427),(430,389)),16)])
FONTS = ("C:/Windows/Fonts/NotoSansSC-VF.ttf","/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
         "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc","/Library/Fonts/NotoSansSC-VF.ttf")


MASTER = ROOT/"docs/assets/logo-master.png"


def logo_image(size,scale=4):
    from PIL import Image, ImageDraw
    if MASTER.is_file():
        # A supplied square master replaces the drawn fallback. Only the corners are rounded here.
        art = Image.open(MASTER).convert("RGBA")
        edge = min(art.size)
        left,top = (art.width-edge)//2,(art.height-edge)//2
        art = art.crop((left,top,left+edge,top+edge)).resize((size*scale,size*scale),Image.LANCZOS)
        mask = Image.new("L",art.size,0)
        ImageDraw.Draw(mask).rounded_rectangle((0,0,art.width-1,art.height-1),radius=TILE*size*scale/512,fill=255)
        art.putalpha(mask)
        return art.resize((size,size),Image.LANCZOS)
    k = size*scale/512
    big = size*scale
    ramp = Image.new("RGB",(1,big))
    a,b = (tuple(int(c[i:i+2],16) for i in (1,3,5)) for c in (NAVY,NIGHT))
    ramp.putdata([tuple(round(a[j]+(b[j]-a[j])*y/(big-1)) for j in range(3)) for y in range(big)])
    mask = Image.new("L",(big,big),0)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,big-1,big-1),radius=TILE*k,fill=255)
    art = Image.new("RGBA",(big,big),(0,0,0,0))
    art.paste(ramp.resize((big,big)),(0,0),mask)
    pen = ImageDraw.Draw(art)
    pen.rounded_rectangle((2*k,2*k,big-1-2*k,big-1-2*k),radius=(TILE-2)*k,outline=EDGE,width=round(6*k))
    for kind,colour,data,*extra in LOGO:
        if kind=="round":
            pen.rounded_rectangle(tuple(v*k for v in data[:4]),radius=data[4]*k,fill=colour)
        elif kind=="oval":
            cx,cy,rx,ry = (v*k for v in data)
            pen.ellipse((cx-rx,cy-ry,cx+rx,cy+ry),fill=colour)
        elif kind=="stroke":
            w = extra[0]*k
            pen.line([(x*k,y*k) for x,y in data],fill=colour,width=round(w),joint="curve")
            for x,y in data:
                pen.ellipse((x*k-w/2,y*k-w/2,x*k+w/2,y*k+w/2),fill=colour)
        else:
            pen.polygon([(x*k,y*k) for x,y in data],fill=colour)
    return art.resize((size,size),Image.LANCZOS)


def badge(name,value,colour):
    span = lambda t: 14+sum(12 if ord(c)>0x2E7F else 7 for c in t)
    a,b = span(name),span(value)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{a+b}" height="22" role="img"><title>{name}: {value}</title>'
            f'<clipPath id="r"><rect width="{a+b}" height="22" rx="4"/></clipPath><g clip-path="url(#r)">'
            f'<rect width="{a}" height="22" fill="#4B5563"/><rect x="{a}" width="{b}" height="22" fill="{colour}"/></g>'
            f"<g fill=\"#fff\" font-family=\"'Noto Sans SC','PingFang SC','Microsoft YaHei',Verdana,sans-serif\" "
            f'font-size="12" text-anchor="middle"><text x="{a/2}" y="15.5">{name}</text>'
            f'<text x="{a+b/2}" y="15.5" font-weight="600">{value}</text></g></svg>\n')


def poster(width,height,font_path):
    """Wide promotional card: logo, product name, promise and what it covers."""
    from PIL import Image, ImageDraw, ImageFont
    def face(size,weight):
        font = ImageFont.truetype(font_path,size)
        try:
            font.set_variation_by_axes([weight])
        except (OSError,AttributeError):
            pass
        return font
    rgb = lambda c: tuple(int(c[i:i+2],16) for i in (1,3,5))
    a,b = rgb(NAVY),rgb(NIGHT)
    card = Image.new("RGB",(width,height))
    card.putdata([tuple(round(a[j]+(b[j]-a[j])*y/(height-1)) for j in range(3)) for y in range(height) for _ in range(width)])
    pen = ImageDraw.Draw(card)
    # Quiet board texture: 45-degree routes ending in vias, kept behind the text.
    for x,y,run in ((width-470,height-52,300),(width-250,58,150),(40,height-46,210)):
        route = [(x,y),(x+run,y),(x+run+46,y-46),(x+run+46+run//2,y-46)]
        pen.line(route,fill=EDGE,width=7,joint="curve")
        for cx,cy in (route[0],route[-1]):
            pen.ellipse((cx-13,cy-13,cx+13,cy+13),fill=EDGE)
            pen.ellipse((cx-5,cy-5,cx+5,cy+5),fill=rgb(NIGHT))
    side = round(height*0.44)
    mark = logo_image(side)
    card.paste(mark,(72,(height-side)//2),mark)
    x = 72+side+52
    room = width-x-64
    def fit(text,size,weight,limit=room):
        while pen.textlength(text,font=face(size,weight))>limit:
            size -= 1
        return face(size,weight)
    words = ("AI Agent Skill","嘉立创 EDA 专业版","大电流多层","固件交接")
    size = round(height*0.043)
    while sum(pen.textlength(w,font=face(size,600))+36 for w in words)+16*(len(words)-1)>room:
        size -= 1
    rows = [("EasyEDA_SuperBuddy",fit("EasyEDA_SuperBuddy",round(height*0.118),800),"#FFFFFF",0.035),
            ("一句话需求 → 讲得清“能不能打”的板子候选",fit("一句话需求 → 讲得清“能不能打”的板子候选",round(height*0.066),600),"#DCE7FA",0.03),
            ("问清电流 · 算清供回路 · 出可编辑工程 · 交固件约束 · 证据不够就拒绝",
             fit("问清电流 · 算清供回路 · 出可编辑工程 · 交固件约束 · 证据不够就拒绝",round(height*0.041),400),"#A9BCDD",0.055)]
    pill = round(size*1.9)
    y = (height-sum(f.size*1.25+height*gap for _,f,_,gap in rows)-pill)/2
    for text,font,colour,gap in rows:
        pen.text((x,y),text,font=font,fill=colour)
        y += font.size*1.25+height*gap
    cx = x
    for word in words:
        font = face(size,600)
        w = pen.textlength(word,font=font)
        pen.rounded_rectangle((cx,y,cx+w+36,y+pill),radius=pill//2,outline=COPPER,width=3)
        pen.text((cx+18,y+pill/2),word,font=font,fill="#FFE2B8",anchor="lm")
        cx += w+52
    pen.text((width-60,height-44),f"v{VERSION} · MIT",font=face(round(height*0.036),500),fill="#8FA5CC",anchor="rm")
    return card


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--font",type=Path,help="Noto Sans SC (or another OFL CJK font) for the two bitmap posters")
    font = cli.parse_args().font or next((Path(f) for f in FONTS if Path(f).is_file()),None)
    if not font or not font.is_file():
        sys.exit("HOLD: no CJK font found; pass --font")
    assets = ROOT/"docs/assets"
    (assets/"badges").mkdir(parents=True,exist_ok=True)
    for path in (assets/"logo.png",ROOT/"connector/logo.png"):
        logo_image(512).save(path,optimize=True)
    poster(1280,640,str(font)).save(assets/"social-preview.png",optimize=True)
    poster(1280,540,str(font)).save(assets/"store-banner.jpg",quality=90,optimize=True)
    for name,(left,right,colour) in dict(version=("版本","v"+VERSION,"#2563EB"),license=("许可","MIT","#2563EB"),
                                         python=("Python","3.10+","#2563EB"),
                                         easyeda=("嘉立创 EDA 专业版","V4.1.60+","#0F9D74"),
                                         track=("赛道","AI Agent Skill","#D97706")).items():
        (assets/"badges"/(name+".svg")).write_text(badge(left,right,colour),encoding="utf8",newline="\n")
    print("rebuilt",sorted(p.relative_to(ROOT).as_posix() for p in assets.rglob("*") if p.is_file() and "cases" not in p.parts))


if __name__=="__main__":
    main()
