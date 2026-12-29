# 参与 SuperBuddy 开发

[返回主页](README.md) · [开发路线图](docs/roadmap.md) · [已有 Issue](https://github.com/kianwa/EasyEDA_SuperBuddy/issues)

最有用的贡献往往从一个反例开始：**哪种错误今天会被漏掉？程序应当给出什么可核对的结果？** 不会 Python 也可以提交脱敏样例、手册依据或首板测量记录。

## 十分钟跑通第一个案例

Fork 仓库，克隆自己的副本，在源码根目录用 Python 3.10+ 执行。下面的算例不需要 EDA、模型权重或登录。

```bash
git switch -c test/cost-evidence
python -B buddy.py cost examples/cost.json
python -B buddy.py cost examples/badge-cost.json
python -B -m unittest discover -s tests -p "test_cost.py"
```

第一个算例比较交付 20 件的两种方案，整批分别为 402 元和 382 元。第二个算例只知道五份净装材料约 30.11 美元，缺工厂报价和良率，预期为 `NO_ELIGIBLE_BUILD`，退出码 1。不要用零元填空消除失败。详见[成本口径](docs/cost.md)。

想尝试修改？在仓库外复制一份[合成报价](examples/cost.json)，把较便宜方案的电气门槛改为 `unknown`，观察为什么不能再推荐它。找到现有测试尚未覆盖的情况，再写最小反例。

## 选一个可以验收的问题

这些是建议起点，不代表已经建好 Issue。先搜索重复项。涉及数据格式、依赖或跨模块改动时，先提 Issue 说明输入、期望结果和兼容范围。

| 任务 | 入口 | 验收条件 |
|---|---|---|
| 混装连接器 | [交付检查](superbuddy/delivery.py)、[现有测试](tests/test_checks.py) | 构造非 J1 位号的混合焊端样例，保留坐标并提示复核；纯表贴对照不误报。不要根据型号硬编码 |
| 接手时文件丢失 | [项目记忆](memory.py)、[测试](tests/test_memory.py) | 两个进程读取同一版，移走临时证据，恢复时列出文件；未经核实不追加，过期会话不能覆盖新版本 |
| 官方接口变化 | [检查器](official_cli.py)、[测试](tests/test_official_cli.py) | 模拟返回类型变化或无网络，明确哪项需复核；离线测试不能要求本机安装客户端 |
| 真实工程反馈 | [首件计划](docs/first-article.md) | 给出脱敏版本、测量条件、预期、实际、偏差与未测范围。没有实物时只报告复现步骤 |

## 修改哪一层

- **用户目标与约束**：[Skill 契约](SKILL.md)指导助手；[需求入口](superbuddy/intake.py)组织任务。不要把某个板型或型号写成全局默认值。
- **独立核算**：[供回路径](superbuddy/dc.py)、[成本](superbuddy/cost.py)、[局部优化](superbuddy/tidy.py)。先写明单位、假设、有效范围和拒绝条件，再比较结果。
- **工具与证据**：[CLI 说明](docs/official-cli.md)、[项目记忆](docs/memory.md)、[模型回归](docs/regression.md)。修改业务代码可能使旧模型收据失效；保留原始记录，不要手改摘要凑通过。没有模型环境时在 PR 里标明待维护者重跑。

## 提交前检查

在完整源码仓执行。扩展测试需 Node.js。新增文件需登记到 `deploy.py` 的 `FILES`（随 Skill 分发）或 `REPO_ONLY`（仅源码），并先逐项暂存；验包脚本会核对 Git 索引。只安装了 Skill 的目录不含维护者脚本。

```bash
python -B -m unittest discover -s tests
node tests/connector.cjs
git diff --cached --check
python -B scripts/pack-skill.py --check
```

打开 PR 到 `main`，注明关联 Issue，并回答：

1. 改动前哪个输入会产生错误？现在应该出现什么结果？
2. 哪个正例需要继续通过？哪个反例必须被拒绝或标为待查？
3. 跑了哪些命令、用了哪些版本？哪些仅为模拟，哪些来自编辑器、工厂或实测？
4. 是否影响旧数据、命令、安装包或模型证据？还剩哪些风险？

提交前检查图片和内嵌元数据。不要提交账户、私人工程、`.superbuddy/`、原始会话、模型权重或未获许可的手册。不要为复现问题直接操作他人的工程、上传生产文件或给硬件上电。详见[验收表](docs/acceptance.md)。
