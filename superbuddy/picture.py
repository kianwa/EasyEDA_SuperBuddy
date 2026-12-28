"""Deterministic SVG previews of the checked design and DC screen. Illustration only, never evidence."""
from xml.sax.saxutils import escape, quoteattr

from . import VERSION
from .explain import STATE, UNIT, explain, ordered, step
from .intent import FIELDS


FONT = "'Noto Sans SC','PingFang SC','Microsoft YaHei','Source Han Sans SC',sans-serif"
NET = {"VLOAD":"#F4511E","PGND":"#1E88E5","TACH":"#43A047","PWM":"#8E24AA"}
ROLE = {"VLOAD":"供电","PGND":"回流","TACH":"测速","PWM":"调速"}
LAYER = {1:"第 1 层 · 顶层",15:"第 2 层 · 内层 1",16:"第 3 层 · 内层 2",2:"第 4 层 · 底层"}
TONE = {"candidate":"#0F9D74","rejected":"#D93025","clarify":"#D97706","scope":"#52607A"}
MARGIN = {"drop_mV":("压降","mV",1),"loss_W":("发热","W",2),"via_A":("过孔","A",2),
          "terminal_A":("端子","A",1),"peak_terminal_A":("峰值端子","A",1)}
INK, MUTED, PAPER, RULE = "#1B2434","#5F6B7A","#F7F9FC","#D8DEE9"
GOOD, BAD = ("#0F9D74","#E3F5EE"),("#D93025","#FCE9E7")


def n(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def tag(name,body=None,**attrs):
    text = "".join(f" {k.replace('_','-')}={quoteattr(v if isinstance(v,str) else n(v))}" for k,v in attrs.items())
    return f"<{name}{text}/>" if body is None else f"<{name}{text}>{body}</{name}>"


def label(x,y,text,size=20,fill=INK,weight=400,anchor="start",**extra):
    return tag("text",escape(text),x=x,y=y,font_size=size,fill=fill,font_weight=weight,text_anchor=anchor,**extra)


def poly(points,**attrs):
    return tag("polygon",points=" ".join(f"{n(x)},{n(y)}" for x,y in points),**attrs)


def frame(w,h,parts,title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f"font-family={quoteattr(FONT)} role=\"img\"><title>{escape(title)}</title>"
            +tag("rect",width=w,height=h,rx=24,fill=PAPER,stroke=RULE,stroke_width=2)+"".join(parts)+"</svg>\n")


def wrap(text,limit,rows):
    """Break by estimated width: CJK glyphs are one em, Latin about 0.58 em."""
    out,row,used = [],"",0.0
    for ch in text:
        width = 1.0 if ord(ch)>0x2E7F else 0.3 if ch==" " else 0.58
        if used+width>limit and row:
            # Prefer a clause boundary, then a space, then a hard break between glyphs.
            cut = max(row.rfind(mark) for mark in ",;，。、；")+1
            if cut<=len(row)*0.55:
                cut = row.rfind(" ")+1 if ch.isascii() and row[-1].isascii() else 0
            if cut>len(row)*0.5:
                out.append(row[:cut].rstrip())
                row = row[cut:].lstrip()
                used = sum(1.0 if ord(c)>0x2E7F else 0.3 if c==" " else 0.58 for c in row)
            else:
                out.append(row)
                row,used = "",0.0
        if row or ch!=" ":
            row += ch
            used += width
    out.append(row)
    if len(out)>rows:
        out = out[:rows]
        out[-1] = out[-1][:-1]+"…"
    return out


def mark(x,y,ok,size=9):
    if ok:
        return tag("path",d=f"M{n(x-size)} {n(y)} L{n(x-size*0.3)} {n(y+size*0.7)} L{n(x+size)} {n(y-size*0.7)}",
                   fill="none",stroke=GOOD[0],stroke_width=3.2,stroke_linecap="round",stroke_linejoin="round")
    return tag("path",d=f"M{n(x-size*0.8)} {n(y-size*0.8)} L{n(x+size*0.8)} {n(y+size*0.8)} "
               f"M{n(x+size*0.8)} {n(y-size*0.8)} L{n(x-size*0.8)} {n(y+size*0.8)}",
               fill="none",stroke=BAD[0],stroke_width=3.2,stroke_linecap="round")


def pads(design):
    for part in design["parts"]:
        px,py,_ = design["pcb"]["place"][part["id"]]
        for pin,dx,dy,w,h in part["footprint"]["pads"]:
            yield part["pins"][pin],px+dx,py+dy,w,h


def plate(design,layer,x0,y0,s):
    """One copper layer, drawn as the editor shows it: origin bottom-left, y up."""
    w,h = design["board"]["width"],design["board"]["height"]
    X,Y = (lambda x:x0+x*s),(lambda y:y0+(h-y)*s)
    out = [tag("rect",x=x0,y=y0,width=w*s,height=h*s,rx=5,fill="#0B1220",stroke="#C026D3",stroke_width=2)]
    names = []
    for t in design["pcb"]["tracks"]:
        if t["layer"]!=layer:
            continue
        (ax,ay),(bx,by) = t["points"]
        width = max(t["width"]*s,2.2)
        out.append(tag("line",x1=X(ax),y1=Y(ay),x2=X(bx),y2=Y(by),stroke=NET[t["net"]],stroke_width=width,
                       stroke_linecap="round" if layer!=1 else "butt"))
        wide = width>=16
        names.append(label(X((ax+bx)/2),Y((ay+by)/2)+(5 if wide else -8),
                           f"{t['net']} {ROLE[t['net']]} · {t['width']:g} mil",13,
                           "#FFFFFF" if wide else "#D5DCE8",600,"middle"))
    if layer==1:
        for net,x,y,pw,ph in pads(design):
            out.append(tag("rect",x=X(x-pw/2),y=Y(y+ph/2),width=pw*s,height=ph*s,rx=2,fill="#FFC107",
                           stroke=NET[net],stroke_width=1.5))
        for ref,(px,_,_) in design["pcb"]["place"].items():
            out.append(label(X(px),y0+h*s-9,ref,13,"#FFC107",700,"middle"))
    for v in design["pcb"]["vias"]:
        x,y = v["at"]
        out.append(tag("circle",cx=X(x),cy=Y(y),r=v["diameter"]/2*s,fill="#E5E7EB"))
        out.append(tag("circle",cx=X(x),cy=Y(y),r=v["drill"]/2*s,fill="#0B1220"))
    return out+names


def stack(design,copper,ox,oy,s,gap):
    """Exploded oblique view: upper plates are drawn last, vias pass through all four."""
    w,h = design["board"]["width"],design["board"]["height"]
    order = (1,15,16,2)
    def at(x,y,i):
        return ox+(x+0.42*y)*s,oy+i*gap+(h-y)*0.4*s
    out = []
    for i in reversed(range(4)):
        layer = order[i]
        out.append(poly([at(0,0,i),at(w,0,i),at(w,h,i),at(0,h,i)],fill="#10243E",fill_opacity=0.93,
                        stroke="#7C93B8",stroke_width=1.5,stroke_linejoin="round"))
        for t in design["pcb"]["tracks"]:
            if t["layer"]==layer:
                (ax,ay),(bx,by) = t["points"]
                half = max(t["width"],26)/2
                out.append(poly([at(ax,ay-half,i),at(bx,by-half,i),at(bx,by+half,i),at(ax,ay+half,i)],fill=NET[t["net"]]))
        if layer==1:
            for net,x,y,pw,ph in pads(design):
                out.append(poly([at(x-pw/2,y-ph/2,i),at(x+pw/2,y-ph/2,i),at(x+pw/2,y+ph/2,i),at(x-pw/2,y+ph/2,i)],
                                fill="#FFC107"))
        for v in design["pcb"]["vias"]:
            x,y = at(*v["at"],i)
            out.append(tag("ellipse",cx=x,cy=y,rx=v["diameter"]/2*s,ry=v["diameter"]/2*s*0.45,fill="#E5E7EB"))
            if i<3:
                out.append(tag("line",x1=x,y1=y,x2=x,y2=y+gap,stroke="#E5E7EB",stroke_width=max(v["drill"]*s*0.5,1.2),
                               stroke_opacity=0.75))
        nets = sorted({t["net"] for t in design["pcb"]["tracks"] if t["layer"]==layer},key=list(NET).index)
        tx,ty = at(w,h/2,i)
        out.append(label(tx+0.21*h*s+14,ty-3,f"{LAYER[layer]} · {copper[layer]:g} µm",16,INK,700))
        out.append(label(tx+0.21*h*s+14,ty+18," + ".join(ROLE[k] for k in nets),15,MUTED))
    return out


def legend(x,y):
    out = []
    for i,(net,color) in enumerate(NET.items()):
        out.append(tag("rect",x=x+i*150,y=y-13,width=26,height=14,rx=3,fill=color))
        out.append(label(x+i*150+34,y,f"{net} {ROLE[net]}",15,MUTED))
    out.append(tag("circle",cx=x+613,cy=y-6,r=8,fill="#E5E7EB",stroke=MUTED,stroke_width=1))
    out.append(tag("circle",cx=x+613,cy=y-6,r=3.2,fill="#0B1220"))
    out.append(label(x+628,y,"通孔",15,MUTED))
    out.append(tag("rect",x=x+690,y=y-13,width=20,height=14,rx=2,fill="#FFC107"))
    out.append(label(x+718,y,"焊线盘",15,MUTED))
    return out


def board(design,profile,choice,editable):
    copper = {r["id"]:r["copper_um"] for r in profile["layers"]}
    s = 0.26
    w,h = design["board"]["width"]*s,design["board"]["height"]*s
    out = [label(40,52,"四个铜层分别走了什么",28,INK,700),
           label(40,84,f"{choice['option']} 档 · 电源铜宽 {choice['width_mil']:g} mil · 每排 {choice['vias_per_bank']} 个通孔，"
                 f"共 {len(design['pcb']['vias'])} 个 · 板 {design['board']['width']:g} × {design['board']['height']:g} mil",17,MUTED)]
    for i,layer in enumerate((1,15,16,2)):
        x,y = 40+(i%2)*(w+50),112+(i//2)*(h+58)
        out.append(label(x,y+16,f"{LAYER[layer]}（铜厚 {copper[layer]:g} µm）",17,INK,600))
        out += plate(design,layer,x,y+26,s)
    y = 112+2*(h+58)+18
    out += legend(40,y)
    out.append(label(40,y+34,"来源：design.json，已与 candidate/ 里的 PCB 记录逐项核对。" if editable else
                     "来源：design.json。本次只有计划，没有生成工程文件。",15,MUTED))
    out.append(label(40,y+58,"这是工具画的示意图，不是嘉立创 EDA 截图。铺铜、叠层和原生 DRC 仍要在客户端完成。",15,MUTED))
    return frame(int(2*w+130),int(y+84),out,"四层铜路径预览")


def chips(x,y,margins,findings):
    out = []
    for i,(key,(name,unit,digits)) in enumerate(MARGIN.items()):
        ok = key not in findings
        ink,wash = GOOD if ok else BAD
        cx = x+i*132
        out.append(tag("rect",x=cx,y=y,width=124,height=30,rx=15,fill=wash))
        out.append(mark(cx+18,y+15,ok,6))
        out.append(label(cx+32,y+20,f"{name} {margins[key]:+.{digits}f} {unit}",13,ink,600))
    return out


def bars(power,x,y,width,pitch,detail):
    budget = power["candidates"][0]["drop_mV"]+power["candidates"][0]["margins"]["drop_mV"]
    top = max(budget,*(c["drop_mV"] for c in power["candidates"]))*1.12
    out = []
    for i,c in enumerate(power["candidates"]):
        cy = y+i*pitch
        chosen,fail = c["option"]==power["selected"],bool(c["findings"])
        color = BAD[0] if fail else GOOD[0] if chosen else "#8A9BB4"
        out.append(label(x,cy+19,c["option"],20,INK,700))
        if detail:
            out.append(label(x,cy+41,f"{c['width_mil']:g} mil × {c['vias_per_bank']} 孔/排",14,MUTED))
        left = x+(150 if detail else 96)
        out.append(tag("rect",x=left,y=cy+2,width=width,height=24,rx=6,fill="#E9EEF5"))
        out.append(tag("rect",x=left,y=cy+2,width=width*c["drop_mV"]/top,height=24,rx=6,fill=color))
        out.append(label(left+width+12,cy+20,f"{c['drop_mV']:.2f} mV",17,INK,600))
        out.append(label(left+width+(124 if detail else 118),cy+20,"不通过" if fail else "选中" if chosen else "可用",17,color,700))
        if detail:
            out += chips(left,cy+36,c["margins"],c["findings"])
    edge = x+(150 if detail else 96)+width*budget/top
    for i in range(len(power["candidates"])):
        out.append(tag("line",x1=edge,y1=y+i*pitch-6,x2=edge,y2=y+i*pitch+34,stroke=INK,stroke_width=2,
                       stroke_dasharray="6 5"))
    out.append(label(edge,y-18,f"预算 {budget:g} mV",14,INK,600,"middle"))
    return out


def chart(power,profile):
    out = [label(40,52,"三档铜路径与压降预算",28,INK,700),
           label(40,84,"条形是峰值电流下的供回路总压降。下面五项是各自的余量，负数或零就不通过。",17,MUTED)]
    out += bars(power,40,132,470,96,True)
    y = 132+3*96+6
    out.append(label(40,y,f"口径：{profile['copper_C']:g} °C 热铜、每排假设 1 个孔不导通、4 个接点各 "
                     f"{profile['contact_each_mohm']:g} mΩ、不均流系数 {profile['via_imbalance']:g}。",15,MUTED))
    out.append(label(40,y+24,"这是直流初筛，限值来自档案里的假设，不是温升、载流量或安全证明。",15,MUTED))
    return frame(920,int(y+50),out,"三档铜路径余量")


def summary(text,proposal,report,power,design,profile):
    state = report["state"]
    title,_ = STATE[state]
    if state=="candidate" and not report["editable"]:
        title = "只有方案，尚未建板"
    tone = TONE[state]
    out = [tag("path",d="M2 150 V26 A24 24 0 0 1 26 2 H934 A24 24 0 0 1 958 26 V150 Z",fill=tone),
           label(48,80,title,46,"#FFFFFF",700)]
    codes = ordered(state,report["findings"])
    if state=="candidate":
        choice = next(c for c in power["candidates"] if c["option"]==power["selected"])
        line = f"选中 {choice['option']} 档 · 峰值压降 {choice['drop_mV']:.2f} mV / 预算 {proposal['drop_mV']:g} mV"
    else:
        line = {"rejected":"三档都没有正余量","clarify":f"有 {len(codes)} 项要先说清","scope":"只给分阶段工作单"}[state]+" · 没有生成工程"
    out += [label(48,122,line,23,"#FFFFFF",500,fill_opacity=0.95),
            tag("rect",x=806,y=44,width=108,height=44,rx=22,fill="none",stroke="#FFFFFF",stroke_width=2.5),
            label(860,74,"HOLD",22,"#FFFFFF",700,"middle"),
            label(48,196,"你的原话",17,MUTED,600)]
    for i,row in enumerate(wrap(text,35.5,2)):
        out.append(label(48,230+i*34,row,24,INK,500))
    x = 48
    for key,short in zip(FIELDS,("供电","持续","峰值","压降预算")):
        value = proposal[key]
        if ("MODEL_MISMATCH_"+key in codes or "MISSING_"+key in codes or
                "CONFLICT_"+key in codes or key in report.get("model_conflicts",[])):
            value = None
        body = f"{short} {value:g} {UNIT[key]}" if value is not None else f"{short} ？"
        width = 30+sum(18 if ord(c)>0x2E7F else 11 for c in body)
        out.append(tag("rect",x=x,y=288,width=width,height=38,rx=19,fill="#EAF0F8" if value is not None else "#FDEFD3"))
        out.append(label(x+width/2,314,body,18,INK if value is not None else "#B45309",600,"middle"))
        x += width+12
    if state=="candidate":
        copper = {r["id"]:r["copper_um"] for r in profile["layers"]}
        out += stack(design,copper,56,356,0.25,62)
        facts = [f"电源铜宽 {choice['width_mil']:g} mil",f"通孔 {len(design['pcb']['vias'])} 个",
                 f"{sum(len(p['pins']) for p in design['parts'])} 个端子已逐脚核对" if report["editable"] else
                 "只有计划，未生成工程",f"还差 {len(codes)} 项证据"]
        for i,fact in enumerate(facts):
            out.append(tag("circle",cx=64+i*222,cy=657,r=5,fill=tone))
            out.append(label(78+i*222,663,fact,17,INK,600))
    elif state=="rejected":
        out += bars(power,48,372,400,60,False)
        out.append(label(48,578,f"不通过的原因（{len(codes)} 项）",17,MUTED,600))
        for i,code in enumerate(codes[:4]):
            out.append(mark(60+(i%2)*440,610+(i//2)*34,False,7))
            out.append(label(80+(i%2)*440,617+(i//2)*34,explain(code)[0],19,INK,600))
    else:
        for i,code in enumerate(codes[:3]):
            name,why,todo = explain(code)
            y = 366+i*98
            out.append(tag("circle",cx=62,cy=y+14,r=13,fill=tone))
            out.append(label(62,y+20,str(i+1),16,"#FFFFFF",700,"middle"))
            out.append(label(88,y+21,name,22,INK,700))
            out.append(label(88,y+47,wrap(why,50,1)[0],16,MUTED))
            out.append(label(88,y+72,wrap("要做的事："+todo,50,1)[0],16,INK,500))
        if len(codes)>3:
            out.append(label(88,366+3*98+2,f"另有 {len(codes)-3} 项，逐条解释见 REVIEW_HOLD.md",16,MUTED))
    out += [tag("line",x1=48,y1=682,x2=912,y2=682,stroke=RULE,stroke_width=1.5),
            label(48,706,"下一步："+wrap(step(report),40,1)[0],16,MUTED),
            label(912,706,f"v{VERSION} · {report['revision'][:10]}",14,"#8A94A6",400,"end")]
    return frame(960,720,out,"EasyEDA_SuperBuddy 结论卡："+title)


def previews(text,proposal,report,power,design,profile):
    files = {"preview/summary.svg":summary(text,proposal,report,power,design,profile)}
    if power:
        files["preview/power.svg"] = chart(power,profile)
    if design:
        choice = next(c for c in power["candidates"] if c["option"]==power["selected"])
        files["preview/board.svg"] = board(design,profile,choice,report["editable"])
    return files
