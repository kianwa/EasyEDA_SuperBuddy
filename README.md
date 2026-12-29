<h1 align="center">
  <img src="docs/assets/store-banner.jpg" width="100%" alt="EasyEDA_SuperBuddy · 0基础经验，许愿式硬件开发" />
</h1>

<p align="center">
  <a href="CHANGELOG.md"><img src="docs/assets/badges/version.svg" alt="v1.3.0" /></a>
  <a href="LICENSE"><img src="docs/assets/badges/license.svg" alt="MIT" /></a>
  <img src="docs/assets/badges/python.svg" alt="Python 3.10+" />
  <img src="docs/assets/badges/easyeda.svg" alt="只读扩展适用嘉立创 EDA 专业版 V4.1.60 及更新的 V4" />
  <img src="docs/assets/badges/track.svg" alt="AI Agent Skill" />
</p>

<p align="center">
  <a href="#三步开始">安装使用</a> ·
  <a href="#实机案例">双层徽章案例</a> ·
  <a href="#能力地图">能力地图</a> ·
  <a href="#开源共建理念">开源共建</a> ·
  <a href="docs/contribution-tasks.md">任务进度与贡献榜</a> ·
  <a href="docs/roadmap.md">开发路线图</a> ·
  <a href="docs/README.md">文档</a>
</p>

## 0基础经验，**许愿式硬件开发**。

> 我想做个放在花盆里的小设备，土干了就提醒我。手机能看，最好一个月不用充电。

**EasyEDA_SuperBuddy** 是给 Devin、Claude Code、Codex 等 AI 助手用的通用硬件开发 Skill。你只要说清想解决的问题，不必先选芯片、学会画板或决定用几层 PCB。

比如这个花盆，先要弄清**手机不在旁边时，还要不要马上收到提醒？** 答案会影响通信方式、待机功耗和电池选择。接下来，助手会和你一起列出方案、要查的器件资料、怎么验收，以及还有哪些地方不能确定。

已经有工程也能用。它尤其适合**多层板设计和大电流供电、回流核算**：不仅看线有没有连上，还会追问电流从哪一层回来，过孔和接点有没有成为瓶颈。

**第一次使用？** [三步开始](#三步开始) · [成本设计](#成本设计) · [摆件与布线](#摆件与布线) · [大电流算例](#大电流设计)

**想贡献？** [挑一个小任务](#参与开发) · [理解工作框架](#工作框架) · [提交第一个 PR](CONTRIBUTING.md)

<details>
<summary>展开 6 个需求示例，看第一步能拿到什么</summary>

| 你手上有什么 | 可以直接这样说 | 先拿到什么 |
|---|---|---|
| 一句话想法 | “我要做一枚会显示文字的徽章。” | 需求工作单、关键追问、可比较的方案 |
| 已经布好的板 | “检查六层板的回流路径，接口位置不能动。” | 固定区域、叠层与参考面复核清单 |
| 想把板子整理得更清楚 | “排齐这几路电阻，看看能不能少绕几道弯。” | 摆件与走线对比图、逐网变化、不能改的原因 |
| 有预算或想降本 | “功能不变，先做 20 件，看看哪里最值得省。” | 两种方案的总成本、交付单价、超限项和缺失的报价 |
| 电源设计数据 | “把回流、接点和少一个导通孔都算进去。” | 分段电阻、峰值压降、损耗和具体超限点 |
| 准备交厂的文件 | “查一下图纸、贴片表和制板文件是不是同一版。” | 逐脚与位号差异、文件结构核对、待验证项 |

</details>

## 三步开始

**1 · 复制这段话，发给 Devin、Claude Code 或 Codex。** 点代码框右上角的复制按钮，粘贴到能操作本机文件的 AI 助手聊天框里，不用自己敲命令。

```text
请帮我安装 EasyEDA_SuperBuddy：https://github.com/kianwa/EasyEDA_SuperBuddy
从这个仓库下载 main 分支到新的本地目录，先检查安装说明和安装脚本。
确认 Python 3.10 或更高版本可用后，按说明用 deploy.py --offline 只安装到当前助手。
如果已有版本，请保留并先问我。安装后运行 doctor 和 selfcheck，用中文告诉我结果和下一步。
不要打开或修改我的 EDA 工程。
```

助手不能联网？[点击下载最新版 ZIP](https://github.com/kianwa/EasyEDA_SuperBuddy/archive/refs/heads/main.zip)，解压后用助手打开包含 `deploy.py` 的文件夹，告诉它“请从当前文件夹离线安装 EasyEDA_SuperBuddy，只装到当前助手，保留已有版本并自检”。[查看 GitHub 仓库](https://github.com/kianwa/EasyEDA_SuperBuddy) · [安装帮助](docs/quick-start.md)

**2 · 安装成功后，新开一个会话。** 复制下面的例子试用，或换成自己的想法：

```text
使用 EasyEDA_SuperBuddy，帮我做一个电池供电的土壤湿度记录器，手机能通过蓝牙查看数据。
请先给我两种方案，告诉我最影响续航的因素，并生成第一份需求复核单。
```

**3 · 查看复核单，回答关键问题。** 请助手打开生成的 `REVIEW_HOLD.md`，核对它是否理解了你的需求。`HOLD` 表示待复核，不是安装失败。**生成工作单不会自动创建 PCB。** 确认条件并授权后，助手才能继续画图或改板。

<details>
<summary>自己运行命令，或先不安装试一遍</summary>

在解压目录运行。通用工作单、直流计算、文件核对只需 Python 3.10+；不需要 API Key 或额外模型。演示使用固定提案，不会打开编辑器。

```bash
python -B buddy.py selfcheck
python -B buddy.py demo --out ../sensor-demo
python -B buddy.py run "核对六层板的叠层、阻抗和回流" --project reader --out ../reader-r1
```

输出目录必须是工程和技能之外的新目录。安装时指定客户端，例如 `python -B deploy.py --offline --host devin`；也可选 `claude`、`codex` 或 `agents`。已有旧版先看[升级和备份](docs/quick-start.md#升级和卸载)。

命令行不带提案或模型只做规则提示。需要 AI 理解整段需求、比较方案时，让已加载 Skill 的宿主助手执行。[详细安装与使用](docs/quick-start.md) · [提案格式](examples/host.json)

</details>

## 开源共建理念

**让一个人踩过的坑，成为每个人下一次设计时都能用的检查。**

一张看不懂的安装提示、一颗极性相反的替代料、一次 DRC 没发现的装配问题，都值得贡献。你可以带来一个真实问题，也可以用自己的 AI 模型额度，把社区里已有的问题做成可复现的测试。贡献按解决的问题和证据评价，不按代码行数、模型品牌或消耗的 Token 排名。

贡献者的 AI 负责复现、修改和自测，维护者的 AI 独立复核。人负责决定哪些资料可以公开、哪些变化值得发布。**不用交出账号，不共享密钥，不把未经验证的推测写成工程结论。**

## 参与开发

[挑选任务](docs/contribution-tasks.md) → [交给 AI 执行](CONTRIBUTING.md) → [验证、提交和发布](docs/contribution-flow.md)

**不会写代码？把下面这段话发给能操作本地文件的 AI 助手。** 你只需使用自己的模型额度，选定方向、确认公开内容。不要把密钥发给任何人。

**代码贡献建议：** 使用 Codex 或 Claude 当前可用的最新稳定编程模型，推理强度选中等（Medium）或更高。复杂电路、算法与审查建议选高。模型推荐不代替测试，也不限制其他助手参与。

```text
请帮我给 https://github.com/kianwa/EasyEDA_SuperBuddy 做一次小贡献。
在完整源码运行 python -B -X utf8 taskboard.py --next --env 离线，查重后按卡片执行。
没有合适任务就做边界测试和问题复现，准备 Issue 草稿。逐项对照基线，不允许能力退化。
代码任务优先用当前可用的最新稳定 Codex 或 Claude 模型，中等或更高推理。不要擅自升级付费服务。
先读官方 main 的 CONTRIBUTING.md，按“AI 代办流程”执行。从未解决的问题中选一个适合我的离线任务，
查重、实现、补反例、运行全部检查。用中文向我展示改动和结果，失败不要提交。
我确认后再提交到个人分支、发起 PR，把验证收据交给维护者的 AI 复验。不要索取密钥。
```

**[打开新手贡献引导页](CONTRIBUTING.md)** · [查看待处理问题](https://github.com/kianwa/EasyEDA_SuperBuddy/issues)

不想自己选？让 AI 优先检查下面三个候选任务是否仍未解决。想指定任务，就在提示词最后加一句“先查 D01 是否可做”。

| 任务 | 第一个贡献 | 怎样算完成 |
|---|---|---|
| D01 · 不会编程 | 试一次新手安装指引 | 记录卡点，改完后在新目录复现成功 |
| T01 · 只需离线测试 | 模拟助手交接时资料丢失 | 能指出缺失文件，旧进度不被覆盖 |
| H01 · 有硬件经验 | 提供 USB-C 混装连接器反例 | 应焊的壳脚不漏报，纯贴片不误报 |

[贡献指南：本地运行、验收与 PR](CONTRIBUTING.md) · [能力现状、优先级与验证计划](docs/roadmap.md) · [查看 Issues](https://github.com/kianwa/EasyEDA_SuperBuddy/issues)

## 主分支新功能

以下两项请使用 `main` 源码，已有的 v1.3.0 Release 不含这些更新。

### 官方 CLI 兼容性

在桌面版执行设计前，运行 `python -B official_cli.py --online` 对照[官方指南与本机接口](docs/official-cli.md)。只查官网和本机帮助、桥接状态，不打开项目。无需安装客户端时，用 `--online --docs-only` 单查文档更新。

### 跨助手接力

在 Devin 做完选型，换 Claude Code 复核，再用 Codex 继续。三个助手指向同一项目工作目录，用 [项目记忆](docs/memory.md) 读取目标、决策依据、未解决问题和下一步。已跟踪的文件变化会提示复查；旧会话不能覆盖新进度。数据保存在本地，不需要云服务。

## 实机案例

### 把 256 颗灯排进一块双层板

> 想做一枚能显示文字的红色徽章。保留 USB-C 数据、六轴感应、三个按键和调试口，打样尽量省钱。

**R271 · 32 × 8 点阵 · 97.536 × 64.008 mm · 双层 · 标称 0.8 mm**

从空白原理图和空白 PCB 开始，在嘉立创 EDA 专业版 4.1.140 完成设计、保存重开和制板文件导出。下图由最终 Gerber 与钻孔文件生成，颜色用于区分图层，**不是实物照片**。

<a href="docs/assets/cases/badge-top.png"><img src="docs/assets/cases/badge-top.png" width="100%" alt="R271 正面制造图：上方 32×8 灯阵，下方双驱动、主控、USB-C、按键和调试口" /></a>

[正面放大](docs/assets/cases/badge-top.png) · [翻到背面看位号](docs/assets/cases/badge-bottom.png) · [看 EDA 原生布线](docs/assets/cases/badge-pcb.png) · [整页原理图](docs/assets/cases/badge-schematic.png)

**[下载 R271 可编辑工程与制板资料（ZIP）](https://github.com/kianwa/EasyEDA_SuperBuddy/releases/download/v1.3.0/SuperBuddy-Badge-R271-HOLD.zip)** · [全部附件与校验清单](https://github.com/kianwa/EasyEDA_SuperBuddy/releases/tag/v1.3.0)

解压后先读包内 README。工程包含原理图、PCB、Gerber、BOM、贴片坐标和像素映射，独立于 Skill 安装包。**仅供复核和送审，尚未打样。**

**先省哪一笔？** 试算 5 块，就要装 1,280 颗灯。按同日公开阶梯价，原 0402 红灯约 38.91 美元，换成基础库 0603 红灯约 7.55 美元，**只这一项相差 31.36 美元**。两款灯的脚号极性相反，必须重新接线。新板用两颗 TM1640、16 路限流和四路反相电平转换。全板 5 份净装料约 30.11 美元，不含损耗、板费、上料、贴装和测试等费用，亮度还待实测。

<details>
<summary>展开原理图、逐脚核对结果与 USB-C 混装风险</summary>

**从供电读到主控**　[查看原理图局部](docs/assets/cases/badge-control.png)

<a href="docs/assets/cases/badge-control.png"><img src="docs/assets/cases/badge-control.png" width="100%" alt="USB-C 入口、保护、3.3 V 稳压、显示软启动和 CH32V203C8T6 电路" /></a>

| 检查 | 同一版的结果 |
|---|---|
| 原理图 → PCB | 329 件、98 网，799 个逻辑脚逐脚差异 0，含 23 个明确不连接脚；801 个实体焊盘 |
| 布线 → 保存重开 | 1,362 段线、445 个过孔、5 个实填铜区；最终两轮原生 PCB DRC 0 项，飞线 0 |
| 制板 → 装配资料 | Gerber、钻孔、IPC-D-356A，23 组 BOM 对上 329 行顶面坐标；独立铜图反查未发现断路、短路或孤铜 |

**为什么不直接点下单？** J1 在坐标表中标为非贴片，却有 12 个表贴焊端和 4 个外壳槽，工厂必须确认两者都焊。第三轮本机 PCB DFM 仍报孔环危险，且客户端回到 1.6 mm、有铅工艺，不能代替本版的 0.8 mm 无铅审核。

<a href="docs/assets/cases/badge-usb.png"><img src="docs/assets/cases/badge-usb.png" width="100%" alt="J1 钢网与孔槽局部：12 个表贴焊端、4 个金属化外壳槽、2 个无铜定位孔" /></a>

</details>

**当前状态：HOLD，已备齐送审资料。** 工厂 PCB 审核、贴片匹配、下单、回板和点亮均未执行。回板后按[首件记录](docs/first-article.md)补实付、照片、点亮和测试结果。此案例不限定其他项目的器件、板层或预算。

[完整设计与三轮排错](docs/showcase.md) · [脱敏证据](evidence/badge.json) · [799 脚设计表](examples/badge-pins.json) · [复算 5 份材料](examples/badge-cost.json)

## 成本设计

**能用普通工艺满足需求，就不主动加价。** 先保住功能、安全、寿命、供回和制造条件，再比较交付同样数量合格品要花多少钱。拆开看料号和用量、起购与损耗、拼板、贴装面、测试与返工。打样和量产分开算。

例如，两层双面贴装和四层单面贴装都能满足要求时，哪个更省？在这份[合成报价](examples/cost.json)中，四层板费多 40 元，开机和贴装少 60 元。交付 20 件的总成本从 402 元降到 382 元。若四层方案的电气或工艺还没核实，就不参与排名。**这是算例，不是徽章报价。**

```bash
python -B buddy.py cost examples/cost.json
```

[成本原则与层数选择](docs/cost.md) · [把成本表随工作单保存和复验](docs/FEATURES.md#工作单)

## 摆件与布线

> 这四路电阻有点乱。两端接插件不动，参考线不能改。能不能排整齐一点，而且每条线都不比原来长？

<a href="docs/assets/layout.svg"><img src="docs/assets/layout.svg" width="100%" alt="合成案例：两端接口保持不动，电阻按列对齐，走线从 145.76 mm 减至 140.37 mm，转折从 25 处减至 8 处" /></a>

这是一个**独立的合成案例**。只整理走线能把 25 个转折减至 16 个。把允许移动的四颗电阻对齐，再按同一节奏出线，转折降到 **8 个**，8 条普通信号线各自都更短。线宽、间距规则和金色保护线不变。如果新路径碰到禁区，或者哪怕只有一条线绕远，程序也会拒绝那次调整。

```bash
python -B buddy.py tidy examples/layout.json --out ../layout-review
```

打开输出中的 `comparison.svg` 看同尺度对比，`REVIEW_HOLD.md` 会说明取舍。`tidy` 只为明确指定的**单层、两端普通信号**提出局部建议，不改 EDA 原件。多层回流、差分、调长、功率铜和散热孔有各自的约束，不能按“越少越好”处理。

**有现成的嘉立创工程？** `inspect-layout` 可以只读统计保存的 `.epcb2`。R271 的 8 行 LED 每行 32 颗，行内节距 2.9464 mm，最大偏位和节距误差均为 0。另标出 12 段短于 0.1 mm 的线和 15 个值得复看的转折。它们可能是必要的出脚或支路，不是自动删线清单。

[摆件与布线原则](docs/layout.md) · [完整算例](examples/layout.json) · [徽章只读统计](evidence/badge-layout.json)

## 大电流设计

### 供回总压降合格，为什么还要改板？

另一份独立的**合成配电算例**，不是徽章的额定值。连续 6 A、峰值 10 A，允许供电与回流合计压降 150 mV。固定铜温、接点和走线，只把回流孔阵从 4 孔改为 6 孔：

<img src="docs/assets/distribution.png" width="100%" alt="直流估算对比：4 孔时 104.07 mV、单孔 4.33 A 超限；6 孔时 101.86 mV、单孔 2.60 A" />

两种方案的压降都没超预算。但每组按一个孔不导通、其余孔不均流估算，4 孔方案中最重的一个孔要承受 **4.33 A**，超过算例给定的 3 A。改成 6 孔后降到 **2.60 A**。这只能说明算例中的瓶颈有所改善，不能据此给真实过孔定额。

```bash
python -B buddy.py dc examples/distribution.json
```

这条命令**预期返回 1**，报告 `GND/return: VIA_PEAK_LIMIT`。可换成自己项目的网络、铜条、孔阵与接点数据，不限定层数或板型。它不从任意铜皮自动提取几何，也不求温升。

[算例数据](examples/distribution.json) · [计算假设和复验方法](docs/workflow.md#多层与大电流)

## 工作框架

**Python + Rust：** Python 负责任务、工程规则和验收，JavaScript 适配 EDA。`tidy` 已支持[可选的 Rust 多线程焊盘间距检查](docs/roadmap.md#启用间距试点)，普通用户仍可直接运行 Python，无需编译。[后续迁移路线](docs/roadmap.md#python-与-rust-核心规划)

<img src="docs/assets/framework.svg" width="100%" alt="用户目标和工程证据进入 AI 提案与项目工作单。经授权的 EDA 操作和本地独立验证分开，最终交付带复核边界的结果。" />

**换项目，检查重点跟着变。** 改版先核对不能移动的接口；首板异常先找日志和波形；只查生产包，就先要同版文件。带上前版收据时，保留旧的复核重点，不照搬参数或权限。

**换模型，用实际表现选提示。** 宿主模型可直接提交原文摘录。本机模型可用 8 个跨项目问题比较 3 种提示。只有不丢掉原来答对的题、又修正了错误，才切换策略。本次 Qwen 从 0/8 提升到 4/8；SmolLM2 的替代策略虽然答对 3/8，却丢了原来答对的一题，因此保留 1/8 的基准策略。漏项和未测方向优先复核。

这些分数只测**任务分类**，不是设计成功率。程序不自动训练、不改电气限值，也不把判断权交给得分最高的模型。[模型记录与复现](docs/models.md)

## 能力地图

对照[官方灵感库](https://oshwhub.com/article/article_lmecuseu)的 13 项 AI Agent 方向和 10 项工具方向。`python -B buddy.py tasks` 可查全部任务，`tasks A04` 可查单项。**12 项部分支持**，仍需人工或其他工具；**11 项处于规划阶段**，能列出需要的证据，尚不支持自动求解。表中的“已验证”只指列出的具体步骤。

<details>
<summary>展开 23 项能力、已验证范围与缺口</summary>

### 13 项 AI Agent 方向

| 编号 | 能力 | 当前可以做到哪里 |
|---|---|---|
| A01 | 许愿式硬件开发 | 部分 · 通用工作单已验证，徽章实机跑到导出；不保证任意电路一键建板 |
| A02 | AI 辅助工程改版 | 部分 · 前版收据和复核范围可追溯；不自动改写原板 |
| A03 | Layout 工程师 AI 助手 | 部分 · 徽章分批布线、避槽和铺铜有实机记录；支持离线摆件与走线比较，不自动重布整板 |
| A04 | 电源设计 AI 助手 | 部分 · 供回直流、接点和孔阵初筛已验证；不求环路稳定性 |
| A05 | AI 辅助电路仿真 | 规划 · SPICE 模型校验、扫参与波形判定 |
| A06 | AI 辅助 DFM 检查 | 部分 · 同版导出物预检；案例另跑本机 PCB DFM，工厂 PCB/SMT 未做 |
| A07 | 嵌入式开发 AI 助手 | 部分 · 引脚和复位约束交接；不自动生成完整 BSP 或烧录 |
| A08 | 窄域量产级板卡端到端自动设计 | 规划 · 工艺窗口、试产与良率闭环 |
| A09 | 跨手册语义与电气安全裕量审查 | 部分 · 列电压域、反灌与降额待核项；手册结论仍需人工核实 |
| A10 | 复杂芯片手册建库与规则提取 | 规划 · 不支持零容错自动建库 |
| A11 | 断供替代与同源多变体工程重构 | 部分 · 核对料号和封装，列替代检查项；不查实时库存或自动换料 |
| A12 | 历史工程资产挖掘与子系统跨板移植 | 规划 · 识别复用边界，不自动搬用旧电路 |
| A13 | 首板故障反推与软硬物理联合诊断 | 部分 · 整理症状与鉴别证据；实物故障定位未验证 |

### 10 项工具生态方向

| 编号 | 能力 | 当前可以做到哪里 |
|---|---|---|
| T01 | 叠层与阻抗规划 | 部分 · 实机读取铜层与介质，定位异常；无阻抗场求解 |
| T02 | DDR 布线调优 | 规划 · 拓扑、字节组、时差与端接优化 |
| T03 | SI/PI 仿真分析 | 规划 · 直流压降不代表眼图、串扰或阻抗仿真 |
| T04 | 板壳结构协同 | 规划 · 机电公差与参数化外壳 |
| T05 | 高密度 BGA 自动扇出与 ECO 局部重布 | 规划 · 不支持自动推挤和受控重布 |
| T06 | 板级电、热、EMI 物理场求解与版图优化 | 规划 · 不用直流损耗推断热点和辐射 |
| T07 | 制造几何反提与生产包全等价核验 | 部分 · 通用工具核对网表、焊盘、坐标、BOM 和归档结构；仅案例另做铜图反查 |
| T08 | 高密度板 DFT 与针床治具生成 | 规划 · 探针覆盖、测试点和治具 |
| T09 | 工程语义图、硬件 DSL 与事务级 MCP/SDK | 部分 · 提案、紧凑上下文与收据可复验；不支持事务式回滚 |
| T10 | 异构工业 EDA 双向转换与供应链映射 | 规划 · 不承诺跨 EDA 无损转换或自动匹配现货 |

</details>

## 交付与边界

- **Skill 是主产品。** v1.3.0 沿用只读扩展 v1.1.0。该扩展已实机导入并启用，外部交互保持关闭；菜单点击和客户端配对没有完成实机验证。
- **文件留在本地。** 核对脚本不会上传设计，不自动下单、烧录、上电或触发硬件。使用宿主 AI 时，请另行确认其数据策略。
- **拿证据复核。** 随包有裁图、脚表和脱敏记录，不含账户、模型权重或完整私有工程。`HOLD` 不是制造放行。

[命令与文件格式](docs/FEATURES.md) · [实机和离线验证范围](docs/review.md) · [贡献与验收](docs/acceptance.md) · [来源](docs/sources.md) · [MIT 许可](LICENSE)

独立社区项目，非嘉立创官方产品。反馈请附工具版本、可公开的最小复现输入和预期结果，不要附账号或未脱敏工程。

**#嘉立创EDA AI生态热身赛**
