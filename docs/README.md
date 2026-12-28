<img src="assets/logo.png" width="88" alt="黄色水豚，戴着电路耳机" align="right" />

# EasyEDA_SuperBuddy 文档导航

| 我想 | 看这里 |
|---|---|
| 先看效果 | [实测案例](showcase.md)：六个输入，四种结论，带图、原话和未完成项 |
| 查看审查意见 | [公开前审查](review.md)：已修问题、适用边界、复验与发布清单 |
| 装起来试试 | [快速开始](quick-start.md)：安装、自检、升级、卸载、连接器和常见问题 |
| 知道它到底能做什么 | [功能清单](FEATURES.md)：每项功能的状态和证据位置 |
| 弄清结论是怎么算出来的 | [设计与连接流程](workflow.md)：供回路公式、工程回读、固件契约、改版和连接器 |
| 换一个模型用 | [模型如何接力](models.md)：提案格式、本机模型实测成绩、复现命令 |
| 核对立项目标 | [目标验收表](acceptance.md)：六项目标、权重、证据和未完成项 |
| 准备参赛材料 | [参赛说明](submission.md)：立项文案、录屏清单、提交前要办的事 |
| 查第三方来源和许可 | [上游与许可](sources.md) |
| 看版本变化 | [更新记录](../CHANGELOG.md) |
| 让 AI 客户端用它 | [Skill 入口](../SKILL.md)；源码仓库另有 `AGENTS.md` |

## 输出目录里有什么

运行一次 `buddy.py run`，会得到一个新目录。按下面的顺序看：

| 文件 | 给谁看 | 内容 |
|---|---|---|
| `preview/summary.svg` | 所有人 | 结论卡：状态、识别到的目标、下一步 |
| `REVIEW_HOLD.md` | 所有人 | 中文复核单：结论、三档比较、还差的每一项和要做的事 |
| `preview/power.svg` | 想知道为什么 | 三档压降和五项余量。只在算过供回路时有 |
| `preview/board.svg` | 想知道画了什么 | 四个铜层分别走了什么。只在有候选时有 |
| `candidate/` | 用嘉立创 EDA 的人 | 可编辑工程。整个文件夹一起复制 |
| `firmware/` | 写固件的人 | 接口契约、信号表、C 和 Rust 常量 |
| `BOM_HOLD.csv` | 采购 | 示例里只有示意焊线盘，没有可采购的料号 |
| `power.json`、`design.json`、`checks.json` | 复核的人 | 供回路数值、几何数据、回读核对结果 |
| `workflow.json` | AI 和项目负责人 | 十个阶段的工作单，哪一步有证据、哪一步没做 |
| `request.json`、`profile.json` | 复核的人 | 原话、提案和用到的全部假设 |
| `receipt.json` | 复验 | 所有文件的散列和结论。它的 SHA-256 要另外保存 |

四种状态：`candidate` 有候选但仍是 HOLD，`rejected` 三档都不够，`clarify` 缺数据或说法不清，`scope` 不是本版会自动做的。
