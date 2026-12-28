# EasyEDA_SuperBuddy

#嘉立创EDA AI生态热身赛

**AI Agent 赛道 · Agent Skill**　|　中文优先　|　v0.1.0　|　工程候选，HOLD

“我只知道风扇标的电流，怎么知道板子扛不扛得住？”把这句话交给你的 AI。
EasyEDA_SuperBuddy 让它先问清**启动峰值和允许的压降**，再比较供电、回流、端子和过孔。
对支持的案例，它会生成能继续编辑的嘉立创 EDA 专业版工程，指出从哪里量、哪里缺证据，以及交给固件工程师的信号约束。
**主产品是技能**。不装 EDA 扩展也能开始；小型 `.eext` 只负责取回编辑器证据，没有第二个聊天界面。

这是独立项目，不是嘉立创官方产品。目标是减少首板返工，**不承诺一次打板成功**。
目前可自动建板的是**带外部控制器的四层四线风扇直通验证板**。它没有板载 MCU、电机驱动、独立保护或已经核准的接插件。不能拿样例驱动实际负载。其他板型先交边界、分阶段计划和待确认项，不伪造工程。

## 一句话部署

拿到仓库或发行源码包后，在支持本机文件和终端操作的 AI 客户端打开该目录，发送：

> 请从当前目录安装并自检 EasyEDA_SuperBuddy，允许按清单下载缺少的公开构建依赖，必要时使用私有 Node，跑中文示例并解释阻断项，不打开或改动我的 EDA 工程。

已有 Python 3.10+ 即可起步。Agent 读取 [SKILL.md](SKILL.md) 后运行安装器。等价的人工操作：

```sh
python -B deploy.py --fetch --with-node
python -B buddy.py selfcheck
python -B buddy.py demo --out ../superbuddy-demo
```

Windows 可把 `python` 换成 `py -3`，macOS / Linux 可用 `python3`。没有 Python 时先从官方安装；不自动改系统环境、装全局依赖或下载模型。示例所有输出目录必须全新，父目录须存在，放在源码树和原工程之外。

- 默认检测 Devin、Claude Code、Codex 及 `.agents/skills`。只装一个用 `--host claude` 等；其他客户端用 `--skills-dir <技能父目录>`。客户端要支持本地 Skill，安装后可能需重开对话。重复安装只核对，遇到不同文件停止，不覆盖。
- `--fetch` 下载固定散列的公开工程生成器和可选本机通信库；`--with-node` 在没有合适 Node 时下载官方 26.13.1 到用户缓存，不替换系统 Node。可检查[来源与许可](docs/sources.md)。默认 `python -B deploy.py` 不联网，`--resources <缓存副本目录>` 可复用已核归档。
- 不联网、缺 Node 26+ 或构建器：`python -B buddy.py demo --plan-only --out ../superbuddy-plan`。没有 `candidate/` 就没有实际工程。`python -B deploy.py --check` 做安装对比。`doctor` 只探测；加 `--eda` 才查 `easyeda health`，不会切换窗口。
- Windows x64 测过 Python 3.14、3.11 和受限 Node。macOS / Linux、ARM64 有资源选择和降级逻辑，尚无这些真机合格记录。低内存自动缩短本地上下文、减少线程或改用当前宿主。无需 API Key。

## 一句话设计

> 用 EasyEDA_SuperBuddy 给我做一块四层四线风扇转接板，12 V、连续 4 A、峰值 7 A、供回总压降不超过 120 mV，外部控制器调速测速，给我可编辑工程和固件约束。

Agent 先从原话生成结构化提案，再调用工具复算。使用另一种模型时，只要能读写 JSON 和运行本地命令即可，不必换 EDA 插件。也可以在仓库根目录直接复现接口：

```sh
python -B buddy.py run "四层四线风扇转接板，12V，连续4A，启动峰值7A，总压降120mV。" --proposal examples/host.json --out ../fan-one
python -B buddy.py verify ../fan-one --receipt <首次返回的receipt_sha256>
python -B buddy.py context ../fan-one --receipt <同一个摘要>
```

这里的 `host.json` 是**明示的测试提案**，不是模型调用记录。原始句子可用 `--text-file` 传 UTF-8 文本。实际 AI 自行提交提案，或用 [GGUF 实测命令](docs/models.md) 完全本地推理。只有输出的短摘要通常需要回传 AI；一次样例的 `context` 核心 JSON 为 553 字节，对应原始资料约 168 KB。这是**字节数**，不是实测 token 或费用节省率。

## 可运行案例

执行一次 `python -B buddy.py demo --out ../superbuddy-demo` 会依次运行 [5 个独立输入](examples/cases.json)，不是展示预存的工程。每个子目录有独立收据。确定性回放不计入模型实测。

|子目录|输入变化|应看到什么|
|---|---|---|
|`normal`|12 V、4/7 A、120 mV|`candidate / medium`，8 个端子、8 段线、12 个孔，双向总压降约 78.95 mV|
|`overload`|10/15 A|`rejected`，电流触及端子限制，不能生成候选|
|`missing`|没有启动峰值|`clarify`，先补数据，不拿 120 mV 当电流|
|`eco`|6/9 A，绑定 normal 收据|`candidate / wide`，16 孔，约 87.09 mV，锚点和接线不变|
|`cn`|相同需求改成中文|与 normal 相同的脚表、选项和计算结果，单独工程标识|

进入候选目录，保留 `candidate/` 全部文件，复制到新目录后再用专业版打开 `SuperBuddyLab.eprj3`。不要只拷贝索引。生成器启用了四个逻辑铜层，但实际文件只含两个铜层的物理参数，且有 `D006` 缺参考地铺铜警告。**不能把当前候选送厂。** 专业版实际导入、原生 ERC/DRC、嘉立创 PCB/SMT DFM 和实板测试均未执行。

## 它交给你什么

|任务|本版可验证输出|仍需人和现场工具|
|---|---|---|
|意图与变更|`request.json`、`workflow.json`、`eco.json`、冻结摘要|不猜缺项，用户决定位置、板框与可动范围|
|大电流|`power.json`：两端接触、热铜、孔阵失效、并联层电流、压降、损耗和余量|实填铜、热测试、保护配合、故障回流|
|工程|`design.json`、`candidate/`、`BOM_HOLD.csv`、`checks.json`|核准库与真实物料；示例只有焊线盘，不是采购 BOM|
|嵌入式接口|`firmware/interface.json`、`signals.csv`、C 与 Rust 元数据|确认定时器、实际 GPIO、阈值、上拉、失效策略；不是 BSP|
|首板复验|`REVIEW_HOLD.md`、`receipt.json`，独立读回脚盘、导线、线宽和孔径|同版 CAM、工艺、装配、厂方结论与实测|

## 复现与参赛

- [目标验收表](docs/acceptance.md) · [设计与 EDA 连接步骤](docs/workflow.md) · [参赛说明与录屏脚本](docs/submission.md)
- [模型、版本和复现命令](docs/models.md) · [原始基线响应](evidence/baseline.json) · [增加一条样本后的响应](evidence/augmented.json)
- `python -B -m unittest discover -s tests`，`node tests/connector.cjs`。缺可选依赖时明确跳过对应测试。真实宿主仍须另验。`HOLD` 是产品结论；程序正常退出不表示允许制造。
- [MIT](LICENSE)。欢迎提交可公开的合成反例、复现命令、受影响字段和修复后的同例证据。请勿提交客户图纸、账户配置、密钥、设备日志或未获授权的手册。第三方许可和致谢见[来源](docs/sources.md)。
