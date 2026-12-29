# 维护者附录：固定拓扑回归

这里的四线风扇转接板是**合成测试夹具**，只转接外部受保护的电源、回流、调速和测速信号。它不驱动电机，不是产品定义，也不会被 `brief`、`run` 或 `demo` 选为用户工程。实际开发案例见[提示符徽章](showcase.md)。

我们用普通用户的口吻各写了一句话交给工具，**不给原理图、不给网表、不给坐标**。下面是如实记录的结果，包括没做到的地方。

| 案例 | 一句话里给了什么 | 结论 | 生成工程 |
|---|---|---|---|
| [正常 · 英文](#正常12-v4-a峰值-7-a) | 12 V，连续 4 A，峰值 7 A，总压降 120 mV | 候选，选中中档，压降 78.95 mV | 有 |
| [正常 · 中文](#正常12-v4-a峰值-7-a) | 相同四个量，中文表述 | 候选，档位、脚表和压降与英文一致 | 有 |
| [改需求](#改需求电流提到-6-a峰值-9-a) | 同一块板，改成 6 A，峰值 9 A | 候选，换成宽档，压降 87.09 mV | 有 |
| [超限](#超限10-a峰值-15-a) | 10 A，峰值 15 A | 拒绝，三档都没有余量 | 无 |
| [缺数据](#缺数据没给启动峰值) | 没说启动峰值 | 先追问 | 无 |
| [超出范围](#超出范围电机驱动板) | 24 V 三相无刷电机驱动板 | 不自动做，给工作单 | 无 |

**怎么记录**

- 运行的是 `python -B buddy.py regression --out <新目录>`。它把 [examples/cases.json](../examples/cases.json) 里的 6 句话依次交给工具，每句一个子目录。
- 这条命令用仓库里写好的提案代替模型，所以它验证的是工具，不是模型。真实模型跑同一组句子的成绩见[模型如何接力](models.md)。
- 完成度以“生成后重新读取工程文件”的核对为准，不以工具自己的退出码为准。
- 图是工具输出目录里的 `preview/*.svg` 原件，不是嘉立创 EDA 截图。
- 环境：Windows x64，Python 3.14.7，Node 26.13.1，EasyEDA_SuperBuddy v1.3.0，工程生成器 easyeda-eprj3-skill 594be6e。
- **全部没有在嘉立创 EDA 客户端里打开，没有跑原生 DRC，没有做 DFM，没有打样和上电。**

---

## 正常：12 V，4 A，峰值 7 A

<p align="center"><img src="assets/cases/cn-summary.svg" width="620" alt="正常案例的结论卡" /></p>

- **结果**：候选。三档里最窄的一档压降 106.67 mV，没超 120 mV，但单孔电流超限，被淘汰。选中中档：铜宽 126 mil，每排 3 个通孔，共 12 个。
- **选中档的余量**：压降 +41.0 mV，发热 +1.32 W，单孔 +0.52 A，端子持续 +6 A，端子峰值 +8 A。回路电阻 11.28 mΩ，4 A 时损耗 0.18 W。
- **生成了什么**：22 个文件。可编辑工程 5 个文件，原理图与 PCB 的 8 个端子脚网一致，8 段走线、12 个孔与几何声明一致。另有固件交接包、BOM、三张图和复核单。
- **没做到的**：工程启用了四个铜层，但叠层表里只有顶、底两层的厚度；没有参考地铺铜；端子是示意焊线盘。复核单列了 9 项还差的证据。
- 同一句话写成英文（案例 `normal`）得到相同的档位、脚表和数值。

| 三档比较 | 四个铜层 |
|---|---|
| <img src="assets/cases/normal-power.svg" width="430" alt="三档铜路径余量" /> | <img src="assets/cases/normal-board.svg" width="430" alt="四个铜层的走线" /> |

<details>
<summary>交给工具的原话</summary>

```text
四层四线风扇转接板，12V，连续4A，启动峰值7A，总压降120mV。
```

```text
Design a 4-layer 4-wire fan bridge: 12 V supply, rated 4 A, peak 7 A, loop drop 120 mV.
```

</details>

## 改需求：电流提到 6 A，峰值 9 A

<p align="center"><img src="assets/cases/eco-summary.svg" width="620" alt="改电流后的结论卡" /></p>

- **结果**：候选。以正常案例的收据为基线重算。窄档压降和过孔都不够，中档压降够但过孔不够，换成宽档：铜宽 172 mil，每排 4 个通孔，共 16 个，压降 87.09 mV。
- **没动的**：两个端子的位置、原理图连接、脚表和器件标识。工具逐项比对后才输出，并在 `eco.json` 里记下变化。
- **变了的**：电源铜宽、孔阵、固件契约绑定的工程散列。
- **没做到的**：这是离线重新生成再比对，不是在已有工程上增量修改。客户端里的手工改动不会被带过来。

| 三档比较 | 四个铜层 |
|---|---|
| <img src="assets/cases/eco-power.svg" width="430" alt="改电流后的三档余量" /> | <img src="assets/cases/eco-board.svg" width="430" alt="改电流后的四个铜层" /> |

<details>
<summary>交给工具的原话</summary>

```text
Design a 4-layer 4-wire fan bridge: 12 V supply, rated 6 A, peak 9 A, loop drop 120 mV.
```

</details>

## 超限：10 A，峰值 15 A

<p align="center"><img src="assets/cases/overload-summary.svg" width="620" alt="超限被拒绝的结论卡" /></p>

- **结果**：拒绝，不生成工程。三档的压降是 228.57、169.19、145.15 mV，都超过 120 mV。
- **更根本的原因**：10 A 等于示例端子的持续额定值，15 A 等于它的峰值能力，余量为零。再宽的铜也解决不了端子的问题。
- **工具给的建议**：先核负载、电源和端子手册，再评估更宽铜或更低接触电阻的方案。不要靠改限值通过。
- **没做到的**：端子额定值来自示例档案，不是某个真实料号的手册数据。

<p align="center"><img src="assets/cases/overload-power.svg" width="700" alt="超限案例的三档余量" /></p>

<details>
<summary>交给工具的原话</summary>

```text
Design a 4-layer 4-wire fan bridge: 12 V supply, rated 10 A, peak 15 A, loop drop 120 mV.
```

</details>

## 缺数据：没给启动峰值

<p align="center"><img src="assets/cases/missing-summary.svg" width="620" alt="缺数据时先追问的结论卡" /></p>

- **结果**：先追问，不生成工程。风扇启动时的电流可能比额定值高很多，这个数决定孔和端子够不够。
- **工具怎么说**：查风扇手册的启动电流，或用电流探头实测。不要用额定电流代替。
- **它没有做的事**：没有把 120 mV 当成电流，也没有按“额定的 1.5 倍”之类的经验值代填。
- 没写“四层”或“四线”时也一样：工具会问一句，不替你默认。

<details>
<summary>交给工具的原话</summary>

```text
Design a 4-layer 4-wire fan bridge: 12 V supply, rated 4 A, peak unknown, loop drop 120 mV.
```

</details>

## 超出范围：电机驱动板

<p align="center"><img src="assets/cases/scope-summary.svg" width="620" alt="超出范围的结论卡" /></p>

- **结果**：不自动做。这句话要的是电机驱动板，不是直通转接板。
- **给了什么**：`workflow.json` 里的十个阶段工作单，从需求、架构、选件一直到工厂和台架，每个阶段写明要拿到什么证据。
- **它没有做的事**：没有把需求悄悄改成能做的样例，也没有生成一个看起来像工程的空壳。
- **没做到的**：工作单只是清单。电机驱动、保护和控制器的设计，本版不会代做。

<details>
<summary>交给工具的原话</summary>

```text
帮我做一块 24V 三相无刷电机驱动板，持续 10A，带 STM32 主控。
```

</details>

---

## 自己复现

```bash
python -B buddy.py regression --out ../fixtures
python -B buddy.py verify ../fixtures/cn --receipt <cn 的 receipt_sha256>
python -B buddy.py verify ../fixtures/eco --receipt <eco 的 receipt_sha256> --baseline ../fixtures/normal
```

每个子目录都有独立收据。`verify` 会根据状态重新读工程文件、重算供回路、重画该状态应当生成的图，再和收据比对。
不同机器生成的工程内部记录 ID 不同，所以工程散列不会相同；档位、脚表、线宽、孔位和数值应该一致。

缺 Node 26 或固定构建器只跑 `regression --plan-only`，这时 `candidate` 仅为声明，`editable` 为假。单例只能显式调用 `fixture-brief` 和 `fixture-run`，旧协议 `superbuddy/1` 仅接受 `tool`、`voltage_V`、`continuous_A`、`peak_A`、`drop_mV`。外接控制器、双端焊线盘、四层和信号要求固定，不能替代真实 MCU 或端子选型。电流改版仅在此合成档案内重新生成、核对两版，不能保留用户画布中的修改。
