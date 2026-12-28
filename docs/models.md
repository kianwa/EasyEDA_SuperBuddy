# 模型如何接力

模型和程序各管一段。**模型**读用户的原话，提出结构化提案，选一项余量深查，再把结论讲给用户。
**程序**按原话核对每个数，算供回路，生成并回读工程，决定状态。换模型不会改变程序这一段，所以放行标准不随模型变。

协议版本 `superbuddy/1`。模型更强时可以提出更好的架构、更多的反例和独立的求解方法，但新增执行能力只能通过代码评审加进来。

## 用你现有的 AI 客户端

1. `python -B buddy.py brief "原话"` 返回提案格式和请求摘要。
2. 让模型输出一段 JSON，格式同 [examples/host.json](../examples/host.json)：`tool` 取 `compare`、`clarify` 或 `scope`，再加电压 V、持续电流 A、峰值电流 A、总压降 mV。原话里没有的写 `null`。
3. `python -B buddy.py run "原话" --proposal <文件> --out <新目录>`。

程序不执行提案里的路径、命令或权限请求，多余的字段会被拒绝。想让几个模型互相核对，就重复写 `--proposal`。
只要有一个字段不一致，程序就暂停并在结果里列出 `model_conflicts`，不按多数票决定。
提案文件本身不能证明它来自哪个模型，所以这条路径不计入下面的实测成绩。

## 本机模型实测

同一版本（v1.0.0）、同一组 [6 个案例](../examples/cases.json)，在同一台机器上实际推理并生成工程。

| 模型 | 固定权重 | 首轮读对 | 含一次重读 |
|---|---|---:|---:|
| 阿里云 Qwen2.5-0.5B-Instruct Q4_K_M | [9217f5d](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67) | 5/6 | 5/6 |
| Hugging Face TB SmolLM2-360M-Instruct Q8_0 | [593b5a2](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct-GGUF/tree/593b5a2e04c8f3e4ee880263f93e0bd2901ad47f) | 4/6 | 5/6 |

没通过的地方：

- **超限**：SmolLM2 第一次漏读了峰值电流。程序按原话发现不一致，让它重读一次原话，第二次读对。程序没有把正确答案告诉它。
- **超出范围**：两个模型都选了 `compare`，没有认出这是电机驱动板。SmolLM2 还编了一个 80 mV 的压降，这个数出自提示词里的示例，原话里没有。
  程序按原话把它判成 `scope`，没有生成工程。流程结果是对的，但这一例**不计入模型通过**。
- 两个模型在超出范围这一例上给出的压降不同，矩阵把它记为冲突。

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
python -B buddy.py run "四层四线风扇转接板，12V，连续4A，启动峰值7A，总压降120mV。" --runner "$R" --model "$Q" --out ../fan-local
```

路径用绝对路径，输出目录必须是新的。只要有一例没通过或有冲突，`matrix` 的退出码就是 1，这是有意的。

原始响应留在 [evidence/baseline.json](../evidence/baseline.json)。不想下载模型，可以只复核留存的回答和打分：

```bash
python -B buddy.py replay evidence/baseline.json
```

`replay` 不运行推理，也不复验工程原件。改了 `superbuddy/`、`buddy.py` 或案例之后，留存记录会被拒绝，必须重跑 `matrix`。

## 把失败变成受审样本

```bash
python -B buddy.py curate examples/reviewed.json --out ../preferences.jsonl
python -B buddy.py matrix --runner "$R" --model "$Q" --model "$S" --augment examples/reviewed.json --out ../matrix-augmented
```

`curate` 只接受人工审核过、许可明确的合成样本，每条给出一个正确提案和一个该拒绝的提案。它会检查正确值能在原话里找到、
拒绝值确实和原话冲突，并拦下和回归集数值相同的样本。导出的 JSONL 可以拿去做独立的训练。

`--augment` 把第一条受审样本加进提示词再跑一遍。实测结果在 [evidence/augmented.json](../evidence/augmented.json)：
两个模型的成绩和不加时**完全一样**，没有观察到提升。

本仓库不会自动微调模型，不会改写自己的规则，也不会把数据发到外面。模型的输出只能作为候选样本，入库前要人看过。
