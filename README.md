<h1 align="center">
  <img src="docs/assets/store-banner.jpg" width="100%" alt="EasyEDA_SuperBuddy · 嘉立创 EDA 专业版 AI Agent Skill · 从一句话到四线风扇转接板" />
</h1>

**EasyEDA_SuperBuddy** 是给第一次设计电路板的人用的 Agent Skill。把风扇的供电电压、持续电流、启动峰值和供回总压降预算告诉 Devin、Claude Code 或 Codex，它会比较三种铜宽和过孔方案，解释每种方案为什么入选或淘汰。通过初筛后，你会拿到可编辑候选工程和固件接口表。

> **先看适用范围**：本版只自动生成单台四线风扇的四层直通转接板，控制器和独立保护都在板外。缺数据先问，超限不出工程。所有候选均为 `HOLD`（待复核），不能直接打板或带载。

<p align="center">
  <a href="CHANGELOG.md"><img src="docs/assets/badges/version.svg" alt="版本 v1.0.0" /></a>
  <a href="LICENSE"><img src="docs/assets/badges/license.svg" alt="许可 MIT" /></a>
  <img src="docs/assets/badges/python.svg" alt="Python 3.10+" />
  <img src="docs/assets/badges/easyeda.svg" alt="嘉立创 EDA 专业版 V4.1.60+" />
  <img src="docs/assets/badges/track.svg" alt="赛道 AI Agent Skill" />
</p>

<p align="center">
  <a href="docs/showcase.md"><b>实测案例</b></a> ·
  <a href="docs/quick-start.md"><b>快速开始</b></a> ·
  <a href="docs/FEATURES.md"><b>功能清单</b></a> ·
  <a href="docs/review.md"><b>公开前审查</b></a> ·
  <a href="docs/README.md"><b>文档导航</b></a> ·
  <a href="CHANGELOG.md">更新记录</a>
</p>

<p align="center">#嘉立创EDA AI生态热身赛</p>

## 同一块板，四种结果

图来自 `demo` 的实际输出。演示用固定的提案、模板和合成档案，不要求用户提供原理图、网表或坐标。
六例中只有正常、中文和改版三例生成工程；超限、缺项、超范围均不建板。[两款模型实测](docs/models.md)另计，不能把演示成功算成模型答对。

<table>
  <tr>
    <td align="center" width="50%"><a href="docs/showcase.md#正常12-v4-a峰值-7-a"><img src="docs/assets/cases/cn-summary.svg" alt="初筛通过，选中 126 mil 铜宽" /></a><br/><b>12 V · 连续 4 A · 峰值 7 A</b><br/>12 个通孔，估算压降 78.95 mV</td>
    <td align="center" width="50%"><a href="docs/showcase.md#改需求电流提到-6-a峰值-9-a"><img src="docs/assets/cases/eco-summary.svg" alt="改版后重新选用 172 mil 铜宽" /></a><br/><b>改为 6 A · 峰值 9 A</b><br/>换成宽铜和 16 个通孔，位置不变</td>
  </tr>
  <tr>
    <td align="center" width="50%"><a href="docs/showcase.md#超限10-a峰值-15-a"><img src="docs/assets/cases/overload-summary.svg" alt="三档方案都超出预算" /></a><br/><b>连续 10 A · 峰值 15 A</b><br/>三档都不够，拒绝出工程</td>
    <td align="center" width="50%"><a href="docs/showcase.md#缺数据没给启动峰值"><img src="docs/assets/cases/missing-summary.svg" alt="缺少峰值电流时先追问" /></a><br/><b>没给启动峰值</b><br/>先追问，不拿额定电流代替</td>
  </tr>
</table>

还有一例**超出范围**的需求（电机驱动板）：它不硬做，只给分阶段工作单。
每个案例的原话、命令、结果和没做到的地方，都写在 [实测案例](docs/showcase.md) 里。

> 图由工具按生成的工程数据画出，不是嘉立创 EDA 截图。v1.0.0 还没有在客户端里实测导入，也没有打样和上电。

## 三步开始

**1. 安装 Skill**（自动识别 Devin、Claude Code、Codex 和 `.agents/skills`）

下载本仓库并解压（或用 `git clone`），确认来源后在仓库目录运行。只需要 Python 3.10+，Windows 可用 `py -3`，macOS / Linux 可用 `python3`：

```bash
python -B deploy.py --offline
```

离线安装不下载。若 `editable_ready` 为 `false`，可先在仓库运行 `python -B buddy.py demo --plan-only --out ../fan-plan`。
允许下载后运行 `python -B deploy.py --fetch --with-node`：按固定散列准备工程生成器、通信库，缺少 Node 26+ 时下载私有运行时，不改系统环境。也可以直接对 AI 说：

```text
请从当前目录安装并自检 EasyEDA_SuperBuddy，允许按清单下载缺少的公开构建依赖，必要时使用私有 Node，跑一遍示例并解释结果，不要打开或改动我的 EDA 工程。
```

**2. 安装连接器（可选）**：想让 Agent 读取你在嘉立创 EDA 专业版里打开的图页时才需要。
在客户端顶部菜单 **高级 → 扩展管理器 → 导入**，选择技能目录里的 `EasyEDA_SuperBuddy.eext`。不装也能完成离线设计。

**3. 对 Agent 说需求**：

```text
用 EasyEDA_SuperBuddy 做四层四线风扇转接板，12 V、连续 4 A、启动峰值 7 A、供回总压降不超过 120 mV，外部控制器调速测速，外部电源独立保护，给我候选工程和固件约束。
```

> 已有构建依赖时，不装到 AI 客户端也能在仓库运行 `python -B buddy.py demo --out ../superbuddy-demo`。输出目录必须是新目录。
> 升级、卸载、离线安装和排障见 [快速开始](docs/quick-start.md)。

**先看结果，不用先看代码。** 打开输出目录里的 `preview/summary.svg` 看结论，再读 `REVIEW_HOLD.md` 里的原因和下一步。请单独保存终端返回的 `receipt_sha256`，下次复验或改版会用到它。

找不到参数？请查风扇手册的持续电流和启动峰值，别把电源的额定电流填进去。这里的“供回总压降”是峰值时整块板的供电、回流和四个接点合计允许损失的电压，不是单根导线的压降。示例中的 120 mV 不是通用推荐值。

## 它能做什么

| 场景 | 能力 |
|---|---|
| **把一句话变成设计目标** | 读出供电电压、持续电流、启动峰值和压降预算。缺一项就先问，不替你猜 |
| **判断铜够不够** | 三档铜宽和孔阵，供电、回流一起算，计入热铜、接点和“每排坏一个孔”。压降够但过孔不够，照样淘汰 |
| **生成可编辑工程** | 嘉立创 EDA 专业版 `.eprj3` 工程目录：原理图、启用四个逻辑铜层的 PCB，另附示例 BOM。生成后逐脚核对端子、线宽和孔 |
| **交接固件** | 接口契约、信号表、C 和 Rust 常量，绑定工程版本。没确认的电平、阈值明确写成待定 |
| **改需求** | 绑定上一版的收据重算。器件位置和接线不动，只改铜宽和孔数，并列出变了什么 |
| **看得懂的结论** | 每次输出结论卡和中文复核单。算过供回路才有余量图，有候选才画分层板图 |
| **比较模型** | 提案交给本机程序复核。基准组 Qwen 通过 4/6、SmolLM2 通过 5/6；同一次请求的提案有分歧就暂停 |
| **连接嘉立创 EDA** | 可选的只读连接器：经你确认后读取当前页检查结果；PCB 页另查指定电源网络的线宽和孔数。尚未在真实客户端验证 |

v1.0.0 能**自动出工程**的板型是带外部控制器的四层四线风扇直通转接板。完整能力与边界见 [功能清单](docs/FEATURES.md)。

## 如何复核结果

模型的话不直接当结论。每一步都落到本机能复算的数据上：

- **核对原话**：程序独立核对四个带单位的数。模型和程序都可能误解自然语言，请核对提案有没有漏掉你的限制。
- **不只看压降**：同时查损耗、单孔电流、端子持续和峰值能力。任何一项余量为零或为负，这一档就淘汰。
- **不信报告，读文件**：工程生成后重新解析 `.esch2`、`.epcb2`，核对引脚、焊盘、网络、线宽和每个孔的位置。
- **图跟着数据走**：结论卡和板图在复验时重新生成并比对，数据或图被改动都会被发现。
- **默认 HOLD**：候选不等于能打板。还缺的每一项证据都列在复核单里，不会自动放行。
- **你的工程你做主**：不改你已打开的工程，不上传，不下单，不上电，不烧录。

```text
你的一句话
    │
    ▼
AI Agent + EasyEDA_SuperBuddy Skill      读懂需求 · 提出结构化提案 · 解释结论
    │
    ▼
buddy.py（本机运行，结果可复算）            按原话核数 · 供回路筛选 · 生成并回读工程 · 固件契约 · 收据
    │
    ├──▶ 输出目录    结论卡 / 余量图 / 板图 / 复核单 / .eprj3 工程 / firmware/
    │
    ▼（可选）
EasyEDA_SuperBuddy.eext 连接器             运行在嘉立创 EDA 里，只读，取回原生检查结果
    │
    ▼
嘉立创 EDA 专业版工程
```

细节见 [设计与连接流程](docs/workflow.md) 和 [模型如何接力](docs/models.md)。

## 更多提示词

<details>
<summary>改电流后重算，保持位置不变</summary>

```text
用 EasyEDA_SuperBuddy 把四层四线风扇转接板改版：12 V、连续 6 A、启动峰值 9 A、供回总压降 120 mV。以上一版为基线，保持器件位置和接线不变，告诉我铜宽、孔数和固件接口变了什么。
```

</details>

<details>
<summary>核对固件接口</summary>

```text
用 EasyEDA_SuperBuddy 检查候选目录里的 firmware/interface.json，
列出我的控制器还需要确认哪些电平、上拉、定时器资源和失效行为，不要替我填默认值。
```

</details>

<details>
<summary>换一个模型复验</summary>

```text
用 EasyEDA_SuperBuddy 的 matrix 命令，拿同一组案例重跑我本机的两个 GGUF 模型，
告诉我每个模型首轮读对几例、哪几例是程序拦下来的。
```

</details>

<details>
<summary>把打开的图页交给 Agent 核对</summary>

```text
我已经在嘉立创 EDA 专业版里打开了新工程的 PCB 页并导入了 SuperBuddy 连接器。
请用 EasyEDA_SuperBuddy 等我配对，只读取这一页的原生 DRC 结论、线宽和孔数，不要修改任何东西。
```

</details>

<details>
<summary>其他板型</summary>

```text
我想做一块 24 V 无刷电机驱动板。请用 EasyEDA_SuperBuddy 先告诉我这超出了哪些范围，
再按工作单列出我要先确认的负载、保护、手册和固件问题。不要假装能直接出工程。
```

</details>

## 更多效果

<details>
<summary>三档铜路径比较：压降够，过孔不够，也不行</summary>

最窄一档压降 106.67 mV，没超 120 mV 的预算，但假设每排坏一个孔后单孔电流超限，所以被淘汰。

<img src="docs/assets/cases/normal-power.svg" width="760" alt="三档铜路径的压降和五项余量" />

</details>

<details>
<summary>四个铜层分别走了什么</summary>

供电走第 1、2、4 层，回流走第 1、3、4 层，两端用通孔阵列并联。

<img src="docs/assets/cases/normal-board.svg" width="760" alt="四个铜层的走线预览" />

</details>

<details>
<summary>超限时为什么拒绝</summary>

10 A 持续电流已经等于示例端子的额定值，余量为零。加宽铜解决不了端子的问题，所以三档全部不通过。

<img src="docs/assets/cases/overload-power.svg" width="760" alt="超限案例的余量图" />

</details>

<details>
<summary>超出范围时给什么</summary>

<img src="docs/assets/cases/scope-summary.svg" width="620" alt="超出范围的结论卡" />

</details>

<details>
<summary>固件交接包</summary>

```text
firmware/
├── interface.json      机器可读的接口契约，绑定工程散列和需求版本
├── signals.csv         PWM、TACH 的端子、方向、复位状态和独占资源
├── board_contract.h    C 常量：PWM 25 kHz、每转 2 个脉冲、插口脚号
├── board_contract.rs   Rust 常量
└── README.md           还要你确认什么
```

脚号是外部插口的编号，不是 MCU 管脚。这是固件开发的起点，不是可烧录的驱动。

</details>

## 能力边界

- 能自动出工程的只有**四层四线风扇直通转接板**。它没有板载 MCU、电机驱动和保护，端子是示意焊线盘，不是真实料号。
- 生成的工程启用了四个铜层，但缺内层物理叠层参数，也没有参考地铺铜。这两项要在嘉立创 EDA 里补完。
- 供回路筛选是直流初筛，限值来自示例档案里的假设。它不是温升、载流量或安全证明。
- 工程还没有在嘉立创 EDA 客户端里打开验证，没有跑原生 ERC、DRC，没有做 PCB 和 SMT 的 DFM。
- 连接器只在模拟宿主里测过，没有在真实客户端导入。
- Windows x64 上实测。macOS、Linux 和 ARM64 有适配逻辑，没有真机记录。
- 所有案例都没有打样和上电。不要用示例板驱动真实负载。

## 反馈与参与

- 欢迎提交可公开的反例：一句原话、期望结果、实际结果和复现命令。
- 请不要提交客户图纸、账户配置、密钥、设备日志或未获授权的手册。
- 开发与测试：`python -B -X utf8 -m unittest discover -s tests`，`node tests/connector.cjs`。在源码仓库用 `python -B scripts/pack-skill.py --check` 检查公开清单和链接。约定见源码仓库的 `AGENTS.md` 和 [Skill 入口](SKILL.md)。
- 参赛说明与录屏脚本见 [docs/submission.md](docs/submission.md)，目标验收表见 [docs/acceptance.md](docs/acceptance.md)。

本项目不是嘉立创官方产品。感谢嘉立创 EDA 专业版开放扩展接口，也感谢
[easyeda-agent](https://github.com/zhoushoujianwork/easyeda-agent)、
[easyeda-eprj3-skill](https://github.com/easyeda/easyeda-eprj3-skill) 和
[easyeda-api-sdk](https://github.com/easyeda/easyeda-api-sdk) 提供的基础与参考。

## 许可证

[MIT](LICENSE)。第三方组件的来源和许可见 [docs/sources.md](docs/sources.md)。
