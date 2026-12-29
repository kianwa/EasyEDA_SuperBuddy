# 功能与输入格式

`buddy.py` 是 Skill 使用的本机工具。功能以输入和输出为界：工作单不等于工程，工程不等于产品。完整的 13 + 10 方向与覆盖状态见[主页](../README.md#能力地图)。

| 要做的事 | 命令 | 能力边界 |
|---|---|---|
| 环境与安装 | `doctor`、`selfcheck`、`deploy.py --check` | 本机资源、离线依赖、模拟回归与扩展归档；不替代真实客户端测试 |
| 需求分解 | `brief`、`tasks`、`run`、`demo` | 支持任意项目。宿主给出原文摘录；纯命令行只按提示定位方向，不自动写板 |
| 调整复核顺序 | `run --baseline ... --receipt ...`、`verify`、`context` | 绑定同项目代号与前版摘要；复核原话、记录、数值和工作单，不会继承前版授权 |
| 大电流 | `dc`、`run --dc` | 显式输入路径和单位，输出最坏工况及局部超限；[模型详解](workflow.md#多层与大电流) |
| 成本 | `cost`、`run --cost` | [合格交付口径](cost.md)，含起购量、备料、装配、良率与整批/单件限额。复算声明输入，不查实时价 |
| 摆件、走线与位号统计 | `inspect-layout` | [保存文件观察](layout.md#读取实际板)，不改板，不证明连通或可制造 |
| 局部几何优化 | `tidy`、`verify`、`context` | [单层窗口输入](layout.md#建立可优化窗口)，逐网比较，不含自动回写 |
| 生产文件预检 | `audit` | 嘉立创指定导出格式、单装配版本；结构与字段检查，不含制造几何全等价 |
| 读取编辑器 | `pack`、`observe`、`listen` | 可选只读扩展。安装已实测，客户端交互未实测；[接入说明](quick-start.md#安装连接器可选) |
| 模型实测 | `calibrate`、`scores` | 比较已审核本机模型的任务选择；[样本和判据](models.md) |
| 维护者测试 | `regression`、`fixture-brief`、`fixture-run`、`matrix`、`replay`、`curate` | [固定拓扑内部回归](regression.md)，保留历史可复现性，不作为普通设计入口 |

## 工作单

`brief` 给出 `superbuddy/project/1` 协议、任务编号和可摘录字段。UTF-8 原话不超过 8192 字节，长文本可用 `--text-file`。宿主可以不传提案，也可以重复 `--proposal` 提交至多八份独立提案。

```json
{
  "tasks": ["A01", "A07"],
  "quotes": {
    "use": "土壤湿度记录器",
    "interfaces": "通过蓝牙读取",
    "mechanical": "板框 35 x 28 mm"
  }
}
```

每段摘录都要在原话里逐字出现。字段可省略，不能提交命令、授权或结论。提案对同一字段摘录不同时，移除有争议的值并要求澄清。出现原文并不代表理解正确；完整约束仍由用户确认。

新项目会保留用途、负载、接口、电源与各电压轨、机械、环境、独立保护、工艺、固件资源、已有证据和验收方法。用 `brief` 的 `quote_fields` 取当前字段名。单项复核只问相关问题，不必先补整张新项目表。

```bash
python -B buddy.py run "设计一个电池供电的土壤湿度记录器，通过蓝牙读取，板框 35 x 28 mm。" --project sensor --proposal examples/host.json --out ../sensor-r1
```

先读 `REVIEW_HOLD.md`。`project.json` 留原话、提案与可选数值；`workflow.json` 列任务、覆盖边界和阶段，默认未执行；传 `--dc` 才有 `dc.json`，传 `--cost` 才有 `cost.json`。`quantity`、`budget` 是原话摘录，不能替代核定报价与约束。`receipt.json` 记录散列与结论，终端返回的 `receipt_sha256` 要另存。散列不是签名。

```bash
python -B buddy.py run "改版：要增加低电量提醒，原安装孔不动。" --project sensor --baseline ../sensor-r1 --receipt <前版摘要> --out ../sensor-r2
python -B buddy.py verify ../sensor-r2 --receipt <本版摘要> --baseline ../sensor-r1
python -B buddy.py context ../sensor-r2 --receipt <本版摘要> --baseline ../sensor-r1
```

改版只在同版本协议内运行。前版须是已核对的通用工作单目录，不是原生 EDA 工程目录。无 `--baseline` 时仅复验当前包，不得推断前版完好。

## 导出核对

需要已经合法取得的同一项目、同一版导出物。以下路径仅为例，`--out` 为可选的新文件。未传 `--pins` 或 `--board` 时只查能查的字段，明确报告缺口。

```bash
python -B buddy.py audit --sch ../exports/sch.net --pcb ../exports/pcb.net --bom ../exports/BOM.csv --pnp ../exports/PnP.csv --gerber ../exports/Gerber.zip --layers 4 --pins ../exports/intent.json --board ../exports/readback.json --out ../audit-r1.json
```

| 输入 | 约定与检查 |
|---|---|
| `--sch`、`--pcb` | JLCEDA 2.0.0 JSON。工程标识相同，原理图有 `Symbol`，PCB 不带；UID、器件、封装、C 编号、制造商料号、值及逐脚网络一致。需 `Convert to PCB` 和 `Add into BOM` 均为 `yes` |
| `--bom` | 含 `Designator`、`Quantity`、`Supplier Part`、`Manufacturer Part`、`Footprint`、`Value`。合并位号用英文逗号分隔，数量和展开后的位号相符 |
| `--pnp` | 含 `Designator`、`Device`、`Footprint`、`Value`、`Pins`（实体焊盘数）、`Layer`（T/B）、`Rotation`（度）、`Ref X/Y` 和 `Mid X/Y`（后缀 mm）。若另有 `Supplier Part` 或 `Manufacturer Part` 列也须匹配。两张表接受 UTF-8 或带 BOM 的 UTF-16、逗号或制表符分隔 |
| `--gerber`、`--layers` | ZIP 内存在 GTL、GBL、预期数目的 G1…Gn、GKO 和 DRL，逐项校验 CRC。仅结构，不解算图形或网表，不证明这些文件和工程是同版 |
| `--pins` | 独立的 `位号.脚号 → 网络` JSON 对象；仅明确 NC 才写空串。缺脚、歧义或错网不能通过。格式见[徽章脚表](../examples/badge-pins.json)，不要用待测网表反推预期 |
| `--board` | 独立的 PCB 回读 JSON，按位号索引；`x`、`y` 是与坐标表同原点的参考点（mil），`rot` 为度、`layer` 为 1/2，`pads` 为数组。逐个核对焊盘号和网名、数量、参考点（容差 0.001 mm）、面及角度；不比较焊盘轮廓 |

`Device` 默认逐字核对 BOM 制造商料号。唯一的别名形式是 `制造商料号_立创编号`，且须逐字等于**两份网表**同位号的 `DeviceName`。不截断型号、不忽略后缀，按此匹配的位号列在 `supplier_qualified_devices`。网表若提供 `DeviceName`，两边必须一致。

`smd_flag_review` 列出坐标表中 `SMD` 不是 `Yes` 的位号；无该列则为 `NOT_RUN`。这不是删件清单。逐个确认混合封装的贴片焊端、通孔固定脚、钢网和工厂焊接范围。坐标、网表一致不代表工厂已经接单或能全贴。

`PICKUP_CENTER_REVIEW:位号` 表示贴装中心 `Mid` 与封装参考点 `Ref` 不重合。偏心器件可能确实如此。逐项对照本体、吸取面和工厂预览，不把中心强行改到参考点；两点相同也不能证明吸嘴、极性或贴片机零度约定正确。

`--board` 不是原生 `.epcb2` 或连接器摘要。以下是一个位号的格式片段，核对时必须提供完整回读：

```json
{"C1":{"x":100,"y":-200,"rot":0,"layer":1,"pads":[["1",90,-200,[],"3V3"],["2",110,-200,[],"GND"]]}}
```

每个普通输入文件上限 32 MiB；Gerber 最多 512 个非空成员，解压总量不超过 128 MiB。未支持多装配变体、仅板上器件、无 C 编号或不同导出约定时，停止并单列差异，不删除记录来凑齐。公开案例不附完整工程，只有持有原始导出物的人能重跑这一组核对。

## 如何读结果

`0` 表示命令按约定完成（可能仍需澄清），`1` 表示有冲突、明确发现或模型评测未全过，`2` 表示输入、文件一致性或执行错误。`scores` 与 `replay` 只复核已有记录，退出 0 不代表所有回答正确。所有状态仍是 `HOLD`，以具体字段和未执行项为准。
