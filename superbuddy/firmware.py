"""Generate a traceable, inert boundary contract, not a controller or a BSP."""
import csv
import re

from .common import canonical, digest, number, require, schema, unique, write


def contract(profile, pins, revision, project_hash):
    require(profile["pwm_loss"]=="unknown_fan_response" and profile["independent_cutoff"]=="external_required",
            "no verified shutdown semantics")
    for k in ("pwm_Hz","pulses_per_rev"):
        require(type(profile[k]) is int,"integer timing field")
    number(profile["pwm_Hz"],1,1000000)
    number(profile["pulses_per_rev"],1,100)
    number(profile["signal_V"],1,5)
    check_id = lambda s: isinstance(s,str) and re.fullmatch("[A-Z][A-Z0-9_-]{0,47}",s)
    require(check_id(profile["controller"]),"controller identity required")
    states = {"PWM":("open_drain","high_Z"),"TACH":("input","input")}
    rows = unique((v["role"],v) for v in profile["io"])
    require(rows.keys()==states.keys(),"missing signal role")
    claims = set()
    for role,row in rows.items():
        schema(row,"role socket pin peer net direction reset mux resources")
        require(row["socket"]=="J1" and row["peer"]=="J2" and row["net"]==role and
                (row["direction"],row["reset"])==states[role] and check_id(row["mux"]),"IO role mismatch")
        require(isinstance(row["pin"],str) and all(pins.get(port+"."+row["pin"])==role for port in ("J1","J2")),
                "stale board pin: "+role)
        require(type(row["resources"]) is list and row["resources"], "exclusive resources missing")
        for item in row["resources"]:
            require(check_id(item) and item not in claims, "invalid or shared peripheral: "+str(item))
            claims.add(item)
    return dict(status="HOLD",scope="external controller interface, not an MCU pinout",revision=revision,
                project_sha256=project_hash,controller=profile["controller"],channels=rows,
                signal_V=profile["signal_V"],pwm_Hz=profile["pwm_Hz"],pulses_per_rev=profile["pulses_per_rev"],
                pin_nets=pins,variant=profile["basis"],active_polarity="TBD",thresholds_V={"VIH_min":None,"VIL_max":None},
                clock_Hz=None,capture_edge="TBD",fault_latch="TBD",reset_authority="TBD",
                power_good="NOT_ROUTED",interlock=profile["independent_cutoff"],adc="NOT_ROUTED",
                boot_debug="external controller: confirm before integration",charger="NOT_ROUTED",
                startup_risk=profile["pwm_loss"],
                reset_policy="release PWM, monitor TACH, independent cutoff required; high-Z may run fan at full speed",
                pending=["confirm pin mux and timer clock from datasheet","check pull-ups, thresholds and transients",
                         "validate missed tach / timer rollover / loss of PWM","independent kill path and restart interlock",
                         "confirm cut-off and watchdog times on isolated bench"])


def export(root, spec):
    fw = root/"firmware"
    fw.mkdir()
    write(fw/"interface.json",spec)
    with (fw/"signals.csv").open("x",encoding="utf8",newline="") as f:
        w = csv.writer(f)
        w.writerow(["role","socket","pin","peer","net","direction","reset","mux","exclusive_resources"])
        for v in spec["channels"].values():
            w.writerow([v[k] for k in ["role","socket","pin","peer","net","direction","reset","mux"]]+
                       [";".join(v["resources"])])
    values = {"PWM_CONNECTOR_PIN":int(spec["channels"]["PWM"]["pin"]),
              "TACH_CONNECTOR_PIN":int(spec["channels"]["TACH"]["pin"]),
              "PWM_TARGET_HZ":spec["pwm_Hz"],"PULSES_PER_REV":spec["pulses_per_rev"]}
    label = digest(canonical(spec))
    note = ("// HOLD: external connector IDs, NOT MCU GPIOs. No output enable or register writes.\n"
            "// Contract SHA256: "+label+"\n")
    with (fw/"board_contract.h").open("x",encoding="ascii",newline="\n") as f:
        f.write(note+"#ifndef SB_BOARD_CONTRACT_H\n#define SB_BOARD_CONTRACT_H\n")
        for key,n in values.items():
            f.write(f"#define SB_{key} {n}U\n")
        f.write("#endif\n")
    with (fw/"board_contract.rs").open("x",encoding="ascii",newline="\n") as f:
        f.write(note+"#![no_std]\n")
        for key,n in values.items():
            f.write(f"pub const SB_{key}: u32 = {n};\n")
    with (fw/"README.md").open("x",encoding="utf8",newline="\n") as f:
        f.write("# 固件交接 / HOLD\n\n仅外部控制器插口契约，脚号不是 MCU 管脚号。以 interface.json 中的工程摘要为准。\n"
                "PWM 是开漏输出，复位时高阻**不等于停机**。测速按 60 × 脉冲频率 / 每转脉冲数换算；"
                "无脉冲不能直接判为静止。先核两侧电平、上拉、复用、定时器资源、掉电反灌及独立关断，"
                "再定义超时、看门狗和重启许可。在隔离模拟器中验证复位、超时和异常输入。未生成驱动或烧录程序。\n")
