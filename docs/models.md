# 模型如何接力

协议 `superbuddy/1`。入口 [SKILL.md](../SKILL.md)。模型负责读用户原话、提取显式量、选工具、解释下一步。模型不负责算电阻、写脚本指令或签发放行。模型能力提高时可自行扩充假设、提出独立求解及分歧判据；只有新增经过审查且可重放的本地适配器，才可扩充执行权限。没有“自动切到最强模型”的供应商承诺。

## 已有 Agent 客户端

用 `python -B buddy.py brief "原句"` 查看字段和请求摘要。只把用户允许的一句话交给当前模型。宿主按 [样例提案](../examples/host.json) 输出 **JSON 数据**，工具 `compare`、`clarify` 或 `scope`，电压 V、连续 A、峰值 A 和总压降 mV。未知写 `null`。调用 `run "原句" --proposal <文件> --out <新目录>`，或用 `--text-file`。再读 `context`。不执行模型提供的路径、下载地址、命令或权限请求。多个模型独立读取同一输入时可重复指定 `--proposal`；任何字段分歧都暂停建板，返回 `model_conflicts`，禁止多数票覆盖原始证据。宿主文件不能证明实际调用了某一家模型。

## 实测的本机后端

在相同 Windows x64 / Python 3.14.7 / Node 26.13.1 上，用 [llama.cpp b13741](https://github.com/ggml-org/llama.cpp/releases/tag/b13741) 的 `llama-completion`，ChatML，CPU，6 线程，上下文 2048，温度 0、seed 9、单次最多 96 个生成 token。实际参数与完整提示见 [models.py](../superbuddy/models.py)，响应、输入摘要、模型散列与各轮工具见基线记录。模型和引擎不打包，使用者自行检查许可证和来源；安装 Skill 不要求下载模型。

|模型发布方与版本|固定权重来源|首次提案|含最多一次读原话的完整闭环|
|---|---|---:|---:|
|阿里云 Qwen2.5-0.5B-Instruct Q4_K_M|[9217f5d](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67)|5/5|5/5|
|Hugging Face TB SmolLM2-360M-Instruct Q8_0|[593b5a2](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct-GGUF/tree/593b5a2e04c8f3e4ee880263f93e0bd2901ad47f)|4/5|5/5|

运行时与权重放到个人机器，路径用绝对路径。下面是 Bash / Git Bash 命令；Windows 路径可写成 `D:/models/...`，不要使用生产工程。先按 README 准备构建依赖。源树外的目标目录不能已存在。

```bash
R="/absolute/path/to/llama-completion"
Q="/absolute/path/to/qwen2.5-0.5b-instruct-q4_k_m.gguf"
S="/absolute/path/to/smollm2-360m-instruct-q8_0.gguf"
python -B buddy.py matrix --runner "$R" --model "$Q" --model "$S" --out ../matrix-baseline
python -B buddy.py matrix --runner "$R" --model "$Q" --model "$S" --augment examples/reviewed.json --out ../matrix-augmented
python -B buddy.py run "四层四线风扇转接板，12V，连续4A，启动峰值7A，总压降120mV。" --runner "$R" --model "$Q" --out ../fan-local
```

所有模型跑相同的 [5 项用例](../examples/cases.json)，仅把 `text` 给模型，不把期望字段塞入提示。模型发出参数提案；独立量纲核对发现不符才允许再读一次原句，不把正确答案回填。计算器筛选三档后，若有失败约束，模型选择看孔、端子、压降或损耗的余量，记录所选视图。程序只在硬性条件允许时生成并复验。缺峰值的任务应追问，过载的任务应拒绝，改版必须绑定原收据。断言同时包括参数、诊断工具选择、工程状态与目标档位；误判被程序兜住不算模型正确。`--plan-only` 不计建板实测。不同构建的内部记录 ID 和文件散列会不同，比较的是方案、脚表与数值，收据只用于各自原件。

用 `python -B buddy.py replay evidence/baseline.json` 或 `python -B buddy.py replay evidence/augmented.json` 复核留存回答与评分，不需要权重；**不运行推理、不复验工程原件**。完整实测须重跑 `matrix`，输出子目录含独立工程、固件和收据。修改执行核心或样例须重新生成矩阵，不能手改记录。5 例是回归集，不是陌生设计上的准确率估计，不代表厂商认证。

## 把失败变成受审样本

旧提案把缺失电流误读成压降，并尝试对超限方案建板。现在按单位和原始证据拒绝，模型只选诊断工具，不再决定是否准许建板。SmolLM2 在过载案例仍漏读一次峰值，第二次才补齐。另一次工程失败暴露上游金样测试用 ID 的重复问题：已恢复默认 ID 生成，保留重复 ID 负例，未改上游文件。

```sh
python -B buddy.py curate examples/reviewed.json --out ../preferences.jsonl
```

只接受经人工审核、许可明确的合成偏好对；多模型输出仅作候选，不自动入库。记录来源、正确与拒绝数据、拒绝依据，检查正确值可追溯且拒绝值确实冲突，拦截与评测组同参数的记录。人工还应核验变体泄漏、机密与许可。`--augment` 取首条审核样本做上下文实验。基线和增强组成绩相同，没有观察到提升，不能据此推广。导出的 JSONL 可用于独立训练工作流；**本仓库没有自动微调模型、更新自身或外发数据**。
