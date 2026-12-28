# 模型如何接力

模型负责读需求、分解任务和提出方案，程序复核输入与证据。模型不能写入权限、调整工程限值或签发合格结论。适配的是提示、上下文和复核顺序，而不是用户约束。

## 默认路径：当前宿主

`superbuddy/project/1` 用 `brief` 列出任务与[原句摘录](../examples/host.json)，`run --proposal` 传入助手的建议。可同时提交多份提案，程序合并关注方向；同一字段的不同摘录会触发澄清。**字面出现不等于语义正确。** 宿主模型身份和能力不能从 JSON 反推，没有受控记录就标明未测。

## 可选路径：本机任务分流校准

同一组[八个中英文问题](../examples/routes.json)实测 3 种提示方式，每次由本地模型建议一个主方向，不让它决定电压、电流或写入。留存[48 份原始响应与提示摘要](../evidence/routing.json)，不同于后面的固定拓扑评测。

| 模型 | 编号 `base` | 示例 `guided` | 名称 `named` | 选用 |
|---|---:|---:|---:|---|
| Qwen2.5-0.5B | 0/8 | 1/8 | 4/8 | `named`，不新增漏项 |
| SmolLM2-360M | 1/8 | 1/8 | 3/8 | 保留 `base`，`named` 丢失了 A01 |

`scores` 从原始输出重新计分。先剔除新增错误的策略，再选漏项最少的；平分优先保留基准。只有模型文件名、权重和运行器散列、上下文及线程数一致时，`run` 才套用记录，否则退回基准并标注 `NOT_RUN`。模型独有的建议、漏项和未测方向排在前面复核。前版工作单的关注点和本次直流越限也影响顺序。不能自动降低检查标准。

```bash
python -B buddy.py scores
python -B buddy.py calibrate --runner <已审核运行器绝对路径> --model <GGUF绝对路径> --out ../local-scores.json
python -B buddy.py run "检查六层板叠层" --runner <同一运行器> --model <同一模型> --calibration ../local-scores.json --out ../stack-plan
```

后两条需另备兼容 ChatML 的 `llama-completion` 和 GGUF，可重复传 `--model` 给 `calibrate`。不指定 `--calibration` 时使用随包记录。八题既用于比较又用于选择，不是独立保留集；只覆盖 23 个方向中的 8 个，不能外推整板能力。校准记录可回放但不是第三方签名。

## 独立回归：固定拓扑

仅供维护者比较版本的 `superbuddy/1` 协议。`fixture-brief` 和 `fixture-run` 受专用输入限制，不能用于一般项目。详情见[内部回归](regression.md)。

同一版本（v1.1.0）、同一组 [6 个案例](../examples/cases.json)，在同一台机器上实际推理。只对通过筛选的候选生成工程。每格是**首轮提案正确数 → 完整通过数**（至多重读一次），不是打板成功率。

| 模型 | 固定权重 | 基准组 | 加入审核示例 |
|---|---|---:|---:|
| 阿里云 Qwen2.5-0.5B-Instruct Q4_K_M | [9217f5d](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) | 4/6 → 4/6 | 5/6 → 5/6 |
| Hugging Face TB SmolLM2-360M-Instruct Q8_0 | [593b5a2](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct-GGUF/tree/593b5a2e04c8f3e4ee880263f93e0bd2901ad47f) | 5/6 → 5/6 | 3/6 → 4/6 |

没通过的地方：

- **基准组**：Qwen 读对了改版电流但误选 `scope`，没生成改版工程；SmolLM2 选了 `wide`。这项是工具和工程产物双重分歧。
- **增强组**：SmolLM2 把 10 A 读成 1 A，重读后改对。中文例第一次也把 4 A 读成 1 A；重读后数值正确，但错选 `scope`，仍然失败。
- **超出范围**：两组的两个模型均误选 `compare`。SmolLM2 在基准组凭空给出 80 mV，增强组给出 100 mV。程序独立识别为 `scope`，不生成驱动板。**不把程序拦截计作模型正确**。
- 两次 `matrix` 都返回 1。两组各有 9/12 完整通过，不能据此推荐无监督建板。`demo` 用固定提案，不受这些模型错误影响。

环境：Windows x64，Python 3.14.7，Node 26.13.1，[llama.cpp b13741](https://github.com/ggml-org/llama.cpp/releases/tag/b13741) 的 `llama-completion`，
ChatML，纯 CPU，6 线程，上下文 2048，温度 0，seed 9，每次最多生成 96 个 token，输出受语法约束。
提示词全文在 [models.py](../superbuddy/models.py)。模型和推理引擎不随仓库分发，装 Skill 也不需要它们。

这 6 例是回归集，用来发现退步。它不是陌生需求上的准确率，也不代表任何厂商认证。

### 怎么判分

每个模型只拿到案例的 `text`，看不到期望值。一例算通过，要同时满足：

- 提案的工具和四个数与期望完全一致，最多重读一次原话；
- 有不通过的约束时，模型选对要深查的那一项（孔、端子、压降或发热）；
- 最终状态和选中的档位符合预期，并且生成的目录通过复验。

模型读错、程序拦住，不算模型读对。`--plan-only` 的运行不算建板实测。

### 复现

```bash
R="/absolute/path/to/llama-completion"
Q="/absolute/path/to/qwen2.5-0.5b-instruct-q4_k_m.gguf"
S="/absolute/path/to/smollm2-360m-instruct-q8_0.gguf"
python -B buddy.py matrix --runner "$R" --model "$Q" --model "$S" --out ../matrix-baseline
```

路径用绝对路径，输出目录必须是新的。`matrix` 要求至少两个不同的 GGUF 和相同的推理引擎、线程数、上下文长度及附加示例。只要有一例没通过或有冲突，`matrix` 的退出码就是 1，这是有意的。

原始响应留在 [evidence/baseline.json](../evidence/baseline.json)。不想下载模型，可以只复核留存的回答和打分：

```bash
python -B buddy.py replay evidence/baseline.json
python -B buddy.py replay evidence/augmented.json --augment examples/reviewed.json
```

`replay` 核对同版提示词散列、重读条件、原始响应与评分，不运行推理，也不复验工程原件。增强组默认使用随附样本，其他样本要传 `--augment`。改了 `superbuddy/`、`buddy.py` 或案例之后，留存记录会被拒绝，必须重跑 `matrix`。

## 把失败变成受审样本

```bash
python -B buddy.py curate examples/reviewed.json --out ../preferences.jsonl
python -B buddy.py matrix --runner "$R" --model "$Q" --model "$S" --augment examples/reviewed.json --out ../matrix-augmented
```

`curate` 只接受人工审核过、许可明确的合成样本，每条给出一个正确提案和一个该拒绝的提案。它会检查正确值能在原话里找到、
拒绝值确实和原话冲突，并拦下和回归集或内置提示示例数值相同的样本。导出的 JSONL 可以拿去做独立的训练。

`--augment` 把第一条受审样本加进提示词再跑一遍。实测结果在 [evidence/augmented.json](../evidence/augmented.json)：
两个模型一升一降，完整通过总数没变。这里改变的是上下文，**没有训练或更新权重**。

本仓库不会自动微调模型，不会改写自己的规则，也不会把数据发到外面。模型的输出只能作为候选样本，入库前要人看过。
