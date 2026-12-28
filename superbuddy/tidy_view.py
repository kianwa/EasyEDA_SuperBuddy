"""Paired views on the same scale; never an editor screenshot or a manufacturing plot."""
from .picture import frame, label, n, tag


def panel(spec,left,caption,metrics,accent):
    width,height = spec["window_mm"]
    scale = min(512/width,324/height)
    x0,y0 = left+280-width*scale/2,286-height*scale/2

    def pt(x,y):
        return x0+x*scale,y0+y*scale

    def box(x,y,w,h,fill,**extra):
        a,b = pt(x,y)
        return tag("rect",x=a,y=b,width=w*scale,height=h*scale,fill=fill,**extra)

    drawing = [tag("rect",x=left,y=54,width=560,height=500,rx=18,fill="#10283A"),
               label(left+24,97,caption,23,"#FFFFFF",700),
               label(left+536,95,f"L{spec['layer']}   /   mm",16,"#A8CAD6",500,"end"),
               box(0,0,width,height,"#123F4A",rx=12,stroke="#42828B",stroke_width=1.5)]
    blocked,labels = [],[]
    for x,y,u,v in spec["keepouts"]:
        drawing.append(box(x,y,u-x,v-y,"#173242",stroke="#FFBD75",stroke_dasharray="5 4"))
        blocked.append((*pt(x,y),*pt(u,v)))
    for key,route in sorted(spec["routes"].items()):
        color = "#FFD075" if route["kind"]=="protected" else accent
        path = " ".join(n(a)+","+n(b) for a,b in (pt(*p) for p in route["points"]))
        drawing.append(tag("polyline",points=path,fill="none",stroke=color,stroke_linecap="round",
                           stroke_linejoin="round",stroke_width=scale*route["width_mm"]))
        radius = scale*route["width_mm"]/2
        for p,q in zip(route["points"],route["points"][1:]):
            (a,b),(c,d) = pt(*p),pt(*q)
            blocked.append((min(a,c)-radius,min(b,d)-radius,max(a,c)+radius,max(b,d)+radius))
    for key,p in sorted(spec["parts"].items()):
        x,y = p["at"]
        w,h = p["size"]
        blocked.append((*pt(x-w/2,y-h/2),*pt(x+w/2,y+h/2)))
        drawing.append(box(x-w/2,y-h/2,w,h,"#0D2435",rx=3,stroke="#8BB2B9",stroke_width=1.1))
        for _,(dx,dy,d) in sorted(p["pads"].items()):
            a,b = pt(x+dx,y+dy)
            drawing.append(tag("circle",cx=a,cy=b,r=scale*d/2,fill="#F5D591"))
        labels.append((key,*pt(x,y),h*scale/2))
    # This is an annotated preview, not silkscreen. Omit a label rather than covering a pad.
    for key,a,b,dy in labels:
        half = 3+sum(5 if ch.isascii() else 7 for ch in key)
        for y in (b+dy+14,b-dy-6):
            if y<122 or y>451 or a-half<left+10 or a+half>left+550:
                continue
            if all(a+half<x or a-half>u or y+3<t or y-12>v for x,t,u,v in blocked):
                drawing.append(label(a,y,key,13,"#D3EFEF",500,"middle"))
                blocked.append((a-half,y-12,a+half,y+3))
                break
    for i,(title,value) in enumerate([("走线 / mm",f"{metrics['length_mm']:.2f}"),
                                      ("转折",str(metrics["bends"])),
                                      ("最大偏位 / mm",f"{metrics['alignment_mm']:.2f}")]):
        x = left+28+i*178
        drawing.extend([label(x,488,title,16,"#ABCDD7",500),label(x,530,value,32,accent,700)])
    return drawing


def comparison(before,after,report):
    drawing = [label(24,34,"同一窗口   /   摆件与布线",21,"#10283A",700),
               label(1164,34,"局部几何示意    ·    HOLD",17,"#576D7D",600,"end")]
    drawing.extend(panel(before,24,"01    原始方案",report["before"],"#FDAB70"))
    drawing.extend(panel(after,604,"02    "+("保留原案" if report["state"]=="unchanged" else "建议方案"),
                         report["after"],"#5DE2C1"))
    drawing.append(label(24,588,"金色线为保护路径，虚线框为禁区。只比较声明的几何，不是原生 DRC 或生产图。",17,"#465E70"))
    return frame(1188,612,drawing,"摆件与布线 · 原案和候选等比例对比")


def review(spec,report):
    rows = ["# 局部摆件与走线 / HOLD","",
            "保留原案。" if report["state"]=="unchanged" else "仅供复核的局部候选，没有更改 EDA 文件。",
            "","同一层、同一窗口、同一线宽和间距。比较结果见 `comparison.svg`；逐网指标见 `metrics.json`。",
            "","| 指标 | 原案 | 建议 |","|---|---:|---:|"]
    for key,text in [("length_mm","中心线总长 mm"),("extra_mm","超出无障碍八向最短路 mm"),
                     ("alignment_mm","最大偏位 mm"),("pitch_error_mm","最大节距偏差 mm"),
                     ("bends","转折"),("tight","直角或更急"),
                     ("short","短于 "+str(spec["short_mm"])+" mm"),("segments","线段")]:
        rows.append(f"| {text} | {report['before'][key]} | {report['after'][key]} |")
    rows.extend(["","候选位号与网络（不含未变项）：","",
                 "    移动："+"、".join(report["moved"] or ["无"]),
                 "    走线："+"、".join(report["rerouted"] or ["无"]),"","未采用的受阻方案：",""])
    reasons = ["    "+k+" / "+v["blocked"] for k,v in report["trials"].items() if "blocked" in v]
    rows.extend(reasons or ["未记录受阻方案。"])
    rows.extend(["","## 下一步","",
                 "核对真实焊盘、禁区与参考面。关键回路、差分、时序和功率铜不能按普通信号整理。",
                 "另行授权后方可在副本实施。保存重开后重测连接、飞线、铜区、回流、DRC 和丝印。",
                 "本次未执行编辑器写入、工厂 DFM 或实物验证。",""])
    return "\n".join(rows)
