"""Bounded, dimensioned DC screen. Not a temperature solver or an ampacity table."""
import math

from .common import number, require, schema


LEFT, RIGHT = 130,1390
NECK = 125
RAILS = {"VLOAD":(180,15),"PGND":(440,16)}
_OPTIONS = (("slim",84,2),("medium",126,3),("wide",172,4))


def profile(data):
    schema(data, "basis layers copper_C hole_mil plating_um ring_outer_mil contact_each_mohm "
           "contact_continuous_A contact_peak_A via_peak_A via_imbalance max_loop_loss_W signal_V "
           "pwm_Hz pulses_per_rev controller io pwm_loss independent_cutoff")
    require(isinstance(data["basis"],str) and data["basis"].strip() and len(data["basis"])<=240,"basis required")
    require([r["id"] for r in data["layers"]]==[1,15,16,2],"four ordered copper layers required")
    prev = None
    for row in data["layers"]:
        schema(row,"id z_mm copper_um")
        require(type(row["id"]) is int,"invalid layer ID")
        z = number(row["z_mm"],0,4)
        half = number(row["copper_um"],9,140)/2000
        require(z==0 if prev is None else z-half>prev, "invalid layer depths or overlapping copper")
        prev = z+half
    number(data["copper_C"],20,180)
    number(data["plating_um"],5,70)
    number(data["via_imbalance"],1,4)
    require(data["hole_mil"]==12 and data["ring_outer_mil"]==28,"unsupported via footprint")
    for field in ("contact_each_mohm","contact_continuous_A","contact_peak_A","via_peak_A","max_loop_loss_W"):
        number(data[field],0.001,1000)
    require(data["contact_peak_A"]>=data["contact_continuous_A"],"contact ratings reversed")
    return data


def rail(data, net, width, count, amps):
    # Equivalent ladder: top in parallel with (two upper via banks + inner || lower path).
    stack = {r["id"]:r for r in data["layers"]}
    middle = RAILS[net][1]
    rho = 17.24*(1+0.00393*(data["copper_C"]-20))
    length = RIGHT-LEFT-2*NECK
    hole, plating = data["hole_mil"],data["plating_um"]
    area = math.pi*(hole*0.0254+plating/1000)*plating
    require(width>count*hole and count>=2,"invalid via bank")
    def copper(layer, distance, span):
        return rho*distance/(span*stack[layer]["copper_um"])
    def parallel(a,b):
        return a*b/(a+b)
    def solve(effective):
        # Penalize the full drill-row cross section, even for a non-conducting via.
        barrel = rho/(area*effective)
        upper = barrel*stack[middle]["z_mm"]
        lower = barrel*(stack[2]["z_mm"]-stack[middle]["z_mm"])
        lead = 2*copper(1,NECK-hole/2,min(140,width))+copper(1,hole,width-count*hole)
        sections = {k:copper(k,length-hole,width)+copper(k,hole,width-count*hole) for k in (1,middle,2)}
        bottom = sections[2]+2*lower
        inner = parallel(sections[middle],bottom)
        equivalent = parallel(sections[1],2*upper+inner)
        top_A = amps*equivalent/sections[1]
        inner_A = (amps-top_A)*inner/sections[middle]
        bottom_A = (amps-top_A)*inner/bottom
        split = {1:top_A,middle:inner_A,2:bottom_A}
        loss_mW = amps**2*lead+sum(i*i*sections[k] for k,i in split.items())
        loss_mW += 2*((amps-top_A)**2*upper+bottom_A**2*lower)
        require(math.isclose(sum(split.values()),amps,rel_tol=1e-9) and
                math.isclose(loss_mW,amps**2*(lead+equivalent),rel_tol=1e-9),"DC balance failed")
        peak = min(amps-top_A,(amps-top_A)*data["via_imbalance"]/effective)
        return dict(mohm=lead+equivalent,lead_mohm=lead,layer_A={str(k):v for k,v in split.items()},
                    peak_via_A=peak,peak_foil_A_per_mm=max(amps/min(140,width),amps/(width-count*hole))/0.0254,
                    main_length_mil=length,inner_layer=middle)
    return dict(net=net,nominal=solve(count),one_open_per_bank=solve(count-1))


def compare(goal, data):
    profile(data)
    amps, peak = goal["continuous_A"],goal["peak_A"]
    number(amps,0.01,100)
    number(peak,amps,150)
    number(goal["drop_mV"],0.1,2000)
    number(goal["voltage_V"],1,48)
    require(goal["drop_mV"]<goal["voltage_V"]*1000,"invalid voltage budget")
    results = []
    for name,width,count in _OPTIONS:
        paths = [rail(data,net,width,count,peak) for net in RAILS]
        # There are two interfaces on the supply, and two on its return.
        contacts = 4*data["contact_each_mohm"]
        worst = contacts+sum(p["one_open_per_bank"]["mohm"] for p in paths)
        via = max(p[c]["peak_via_A"] for p in paths for c in ("nominal","one_open_per_bank"))
        margins = dict(drop_mV=goal["drop_mV"]-worst*peak,
                       loss_W=data["max_loop_loss_W"]-amps**2*worst/1000,
                       via_A=data["via_peak_A"]-via,terminal_A=data["contact_continuous_A"]-amps,
                       peak_terminal_A=data["contact_peak_A"]-peak)
        results.append(dict(option=name,width_mil=width,vias_per_bank=count,paths=paths,
                            contacts_mohm=contacts,loop_mohm=worst,drop_mV=worst*peak,
                            loss_W=amps**2*worst/1000,peak_loss_W=peak**2*worst/1000,margins=margins,
                            findings=[k for k,v in margins.items() if v<=1e-9]))
    usable = [x for x in results if not x["findings"]]
    return dict(status="HOLD",candidates=results,selected=usable[0]["option"] if usable else None,
                scope="DC ladder, same geometry, hot copper, one nonconducting via per bank; no thermal proof",
                unresolved=["actual stack and plating","contact data","protection and fuse coordination",
                            "PWM loss state and tach voltage","spreading, Kelvin and transient response",
                            "copper temperature and current sharing measurement"])


def geometry(choice, data):
    """Both headers are synthetic wire lands. No invented catalog identity or undocumented MCU."""
    require((choice["option"],choice["width_mil"],choice["vias_per_bank"]) in _OPTIONS,"unrecognized option")
    pins = {"1":"PGND","2":"VLOAD","3":"TACH","4":"PWM"}
    positions = {"1":440,"2":180,"3":690,"4":840}
    offsets = {"1":-45,"2":-15,"3":15,"4":45}
    lands = [[p,0,positions[p]-500,120 if p in ("1","2") else 50,140 if p in ("1","2") else 50] for p in pins]
    parts, tracks, vias = [],[],[]
    for ref,side,label in (("J1","R","EXTERNAL_CTRL"),("J2","L","FAN_PORT")):
        symbol = dict(name="SB_"+label,designator="J",pitch=30,pins=[f"{p}:{net}:P:{side}" for p,net in pins.items()])
        footprint = dict(name="SB_LANDS_4",designator="J",pads=lands,outline=[-70,-400,70,380])
        parts.append(dict(id=ref,name=label,value=label,symbol=symbol,footprint=footprint,pins=pins))
    wires = []
    for p,n in pins.items():
        y = positions[p]
        wire_y = 450+offsets[p]
        wires.append(dict(net=n,points=[[320,wire_y],[780,wire_y]],label=True))
        tracks.append(dict(net=n,layer=1,width=choice["width_mil"] if n in RAILS else 12,points=[[LEFT,y],[RIGHT,y]]))
        if n not in RAILS:
            continue
        a,b = LEFT+NECK,RIGHT-NECK
        for layer in (RAILS[n][1],2):
            tracks.append(dict(net=n,layer=layer,width=choice["width_mil"],points=[[a,y],[b,y]]))
        count = choice["vias_per_bank"]
        for x in (a,b):
            for i in range(count):
                vias.append(dict(net=n,at=[x,y+40*(i-(count-1)/2)],diameter=data["ring_outer_mil"],drill=data["hole_mil"]))
    wires[0]["points"].insert(1,[550,405])
    return dict(name="SuperBuddyLab",board=dict(width=1520,height=1000,layers=4),parts=parts,powers={"PGND":"down"},
                sch=dict(place=dict(J1=[300,450,0],J2=[800,450,0]),wires=wires,
                         flags=[dict(net="PGND",at=[550,405],kind="down")]),
                pcb=dict(place=dict(J1=[LEFT,500,0],J2=[RIGHT,500,0]),tracks=tracks,vias=vias))
