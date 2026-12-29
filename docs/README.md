# SuperBuddy 使用手册

[产品主页](../README.md) · [Agent 入口](../SKILL.md) · [版本变化](../CHANGELOG.md)

| 你想做什么 | 从这里开始 |
|---|---|
| 让 AI 挑一个合适的贡献任务 | [任务大厅](contribution-tasks.md) |
| 了解从复现、验收到发布的分工和标准 | [贡献全流程](contribution-flow.md) |
| 挑选任务、运行测试和提交 PR | [贡献指南](../CONTRIBUTING.md) |
| 了解能力边界和下一批验证工程 | [开发路线图](roadmap.md) |
| 安装、升级，或不安装先试 | [快速开始](quick-start.md) |
| 从空白原理图到双层制造图，了解为什么 DRC 通过仍要复核 | [R271 点阵徽章](showcase.md) |
| 交接固件、工厂审核和回板实测 | [首件记录](first-article.md) |
| 设计新板、选型、审查供电和回流 | [工程流程与直流模型](workflow.md) |
| 省板费还是省整批费用、两层还是四层 | [成本设计与计算](cost.md) |
| 让摆件有序、走线简洁，查看真实板或比较局部候选 | [摆件与布线](layout.md) |
| 核对同版网表、BOM、贴片坐标和制板文件 | [命令与格式](FEATURES.md) |
| 调整模型策略、查看真实成绩 | [模型协议与复现](models.md) |
| 理解已验证的范围和仍然存在的风险 | [公开审查](review.md) · [验收表](acceptance.md) |
| 维护历史计算、建板和固件契约回归 | [内部测试说明](regression.md) |
| 查看上游依赖、演示与参赛说明 | [来源和许可](sources.md) · [演示提纲](submission.md) |

第一次运行 `demo` 或 `run`，请先看 `REVIEW_HOLD.md`，核对原话和缺口。再读 `workflow.json` 里的分工；`NOT_RUN` 表示仍未执行。文件摘要保存在 `receipt.json`，首次输出的摘要值要在目录外另存，用于 `verify`。
