#!/usr/bin/env python3
"""Render brand assets locally with Pillow, Noto Sans SC and Chromium. Maintainers only."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from superbuddy import VERSION  # noqa: E402
from superbuddy.common import read  # noqa: E402
from superbuddy.dc import screen  # noqa: E402

ASSETS = ROOT/"docs/assets"
BROWSERS = ("chromium", "chromium-browser", "google-chrome", "msedge",
            "C:/Program Files/Google/Chrome/Application/chrome.exe",
            "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
FONTS = ("C:/Windows/Fonts/NotoSansSC-VF.ttf","/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
         "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc","/Library/Fonts/NotoSansSC-VF.ttf")


def logo_image(browser):
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)/"mark.png"
        subprocess.run([browser, "--headless=new", "--no-first-run", "--disable-background-networking",
                        "--hide-scrollbars", "--disable-gpu", "--default-background-color=00000000",
                        "--force-device-scale-factor=2", "--window-size=1024,1024",
                        f"--user-data-dir={tmp}", f"--screenshot={out}", (ASSETS/"logo.svg").as_uri()],
                       check=True, timeout=60, capture_output=True)
        with Image.open(out) as art:
            if art.size != (2048,2048) or art.mode != "RGBA" or art.getextrema()[3] != (0,255):
                sys.exit("Unexpected raster or missing transparency; check the browser and SVG.")
            return art.copy()


def badge(name,value,colour):
    span = lambda t: 14+sum(12 if ord(c)>0x2E7F else 7 for c in t)
    a,b = span(name),span(value)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{a+b}" height="22" role="img"><title>{name}: {value}</title>'
            f'<clipPath id="r"><rect width="{a+b}" height="22" rx="4"/></clipPath><g clip-path="url(#r)">'
            f'<rect width="{a}" height="22" fill="#4B5563"/><rect x="{a}" width="{b}" height="22" fill="{colour}"/></g>'
            f"<g fill=\"#fff\" font-family=\"'Noto Sans SC','PingFang SC','Microsoft YaHei',Verdana,sans-serif\" "
            f'font-size="12" text-anchor="middle"><text x="{a/2}" y="15.5">{name}</text>'
            f'<text x="{a+b/2}" y="15.5" font-weight="600">{value}</text></g></svg>\n')


def typeface(font_path,size,weight):
    font = ImageFont.truetype(font_path,2*size)
    try:
        font.set_variation_by_axes([weight])
    except (OSError,AttributeError):
        pass
    return font


def poster(art,height,font_path):
    """Compose at twice the final size; keep the wordmark and copy independent of the icon."""
    def face(size,weight):
        return typeface(font_path,size,weight)
    glow = Image.new("L",(320,height//4))
    glow.putdata([round(255*max(0,1-((x-264)/190)**2-((y-64)/149)**2)**2)
                  for y in range(glow.height) for x in range(glow.width)])
    card = Image.composite(Image.new("RGB",glow.size,"#086361"),Image.new("RGB",glow.size,"#0b1d30"),glow)
    card = card.resize((2560,2*height),Image.Resampling.BICUBIC)
    pen = ImageDraw.Draw(card,"RGBA")

    def route(points,colour):
        pen.line([(x*2,y*2) for x,y in points],fill=colour,width=7,joint="curve")
        x,y = points[-1]
        pen.ellipse((x*2-14,y*2-14,x*2+14,y*2+14),fill="#103744",outline=colour,width=7)

    for x in range(788,1280,30):
        for y in range(12,height,30):
            pen.ellipse((2*x-2,2*y-2,2*x+2,2*y+2),fill="#a3fff83f")
    for i in range(3):
        y = 44+24*i
        route([(520+42*i,-4),(592+21*i,68-21*i),(732+16*i,68-21*i),(782+16*i,118-21*i)],
              "#28546a" if i==0 else "#194357")
        route([(1284,50+i*30),(1180+i*24,50+i*30),(1140+i*24,90+i*30)],"#288788")
        route([(1284,height-y),(1160-13*i,height-y),(1110-13*i,height-y-50)],"#277078")
    route([(-4,height-51),(272,height-51),(308,height-15)],"#194158")
    route([(-4,height-81),(170,height-81)],"#276070")
    route([(572,height+5),(674,height-97),(794,height-97),(870,height-173)],"#277078")
    route([(614,height+5),(689,height-70),(818,height-70),(885,height-137)],"#2c8883")

    mark = art.resize((860,860),Image.Resampling.LANCZOS)
    shadow = mark.getchannel("A").filter(ImageFilter.GaussianBlur(24)).point(lambda a:a//2)
    card.paste("#041222",(1614,height-390,2474,height+470),shadow)
    card.paste(mark,(1614,height-421),mark)
    y = height//2
    route([(74,y-145),(95,y-145),(110,y-160),(129,y-160)],"#58efda")
    pen.text((308,height-309),"AI AGENT SKILL   /   嘉立创 EDA 专业版",fill="#72f5df",font=face(22,700),anchor="lm")
    x = 138
    wordmark = face(63,900)
    for word,colour in (("EasyEDA","#f8fcff"),("_","#51efd7"),("SuperBuddy","#ffda32")):
        pen.text((x,height-60),word,fill=colour,font=wordmark,anchor="ls")
        x += pen.textlength(word,font=wordmark)
    pen.text((142,height+125),"0基础经验，许愿式硬件开发",font=face(48,800),fill="#f8fcff",anchor="ls")
    pen.text((146,height+253),"多层板设计    /    大电流供回路核算    /    工程复验",
             font=face(24,500),fill="#bbd4df",anchor="ls")
    return card.resize((1280,height),Image.Resampling.LANCZOS)


def comparison(font_path):
    """Vary only the declared return bank and label the two actual solver outputs."""
    data = read(ROOT/"examples/distribution.json")
    bank = data["return"]["series"][1]
    card = Image.new("RGB",(2080,780),"#0b2032")
    pen = ImageDraw.Draw(card)
    pale,white,gold,mint = "#aed1db","#f5fbff","#ffd656","#5af2cd"

    def text(x,y,value,size,colour,weight=600):
        pen.text((x*2,y*2),value,font=typeface(font_path,size,weight),fill=colour,anchor="lm")

    text(42,51,"回流孔阵  /  每组有一个孔不导通",29,white,800)
    text(717,51,"直流估算   ·   非实测",22,pale)
    for x,name in [(42,"孔阵"),(315,"单孔峰值"),(554,"供回总压降"),(817,"初筛")]:
        text(x,119,name,21,pale)
    for y,count in [(180,4),(270,6)]:
        bank["count"] = count
        result = screen(data)
        amps = result["rails"][data["return"]["net"]][1]["max_via_peak_A"]
        colour = gold if result["findings"] else mint
        pen.line((84,2*y-78,1996,2*y-78),"#24465a",3)
        text(42,y,f"{count} 孔",23,white)
        for i in range(count):
            x = 249+55*i
            pen.ellipse((x-20,2*y-20,x+20,2*y+20),outline="#7292a5" if not i else colour,width=8)
            if not i:
                pen.line((x-15,2*y+15,x+15,2*y-15),pale,4)
        text(315,y,f"{amps:.2f} A",32,colour,800)
        text(554,y,f"{result['one_open_per_bank']['drop_mV']:.2f} mV",30,white,700)
        text(817,y,"单孔超限" if result["findings"] else "仍待复核",26,colour,700)
    pen.rectangle((0,628,2080,780),fill="#103449")
    text(42,350,f"连续 {data['continuous_A']} A   /   峰值 {data['peak_A']} A   /   单孔限值 {bank['limit_peak_A']} A"
                f"   /   回路预算 {data['max_drop_mV']} mV",23,pale)
    return card.resize((1560,585),Image.Resampling.LANCZOS)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--font",type=Path,help="Noto Sans SC (or another OFL CJK font) for the two bitmap posters")
    cli.add_argument("--browser",type=Path,help="Path to a local Chromium, Chrome or Edge binary")
    cli.add_argument("--keep-logo",action="store_true",help="rebuild posters without changing the installed icon")
    args = cli.parse_args()
    font = args.font or next((Path(f) for f in FONTS if Path(f).is_file()),None)
    if not font or not font.is_file():
        sys.exit("HOLD: no CJK font found; pass --font")
    assets = ASSETS
    (assets/"badges").mkdir(parents=True,exist_ok=True)
    if args.keep_logo:
        with Image.open(assets/"logo.png") as logo:
            art = logo.convert("RGBA")
    else:
        browser = args.browser or next(filter(None,map(shutil.which,BROWSERS)),None)
        if not browser:
            sys.exit("HOLD: no Chromium found; pass --browser")
        master = logo_image(browser)
        for path,size in ((assets/"logo.png",1024),(ROOT/"connector/logo.png",512)):
            master.resize((size,size),Image.Resampling.LANCZOS).save(path,optimize=True)
        art = master.resize((1024,1024),Image.Resampling.LANCZOS)
    poster(art,640,str(font)).save(assets/"social-preview.png",optimize=True)
    poster(art,540,str(font)).save(assets/"store-banner.jpg",quality=93,subsampling=0,optimize=True)
    comparison(str(font)).save(assets/"distribution.png",optimize=True)
    for name,(left,right,colour) in dict(version=("版本","v"+VERSION,"#2563EB"),license=("许可","MIT","#2563EB"),
                                         python=("Python","3.10+","#2563EB"),
                                         easyeda=("嘉立创 EDA 专业版","V4.1.60+","#0F9D74"),
                                         track=("赛道","AI Agent Skill","#D97706")).items():
        (assets/"badges"/(name+".svg")).write_text(badge(left,right,colour),encoding="utf8",newline="\n")
    print("rebuilt",sorted(p.relative_to(ROOT).as_posix() for p in assets.rglob("*") if p.is_file() and "cases" not in p.parts))


if __name__=="__main__":
    main()
