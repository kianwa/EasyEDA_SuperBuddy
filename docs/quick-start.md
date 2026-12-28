# 快速开始

这页讲怎么装、怎么确认装好了、怎么升级和卸载，以及常见问题怎么处理。只想先看效果，直接跳到[第一次运行](#第一次运行)。

## 你需要什么

| 用途 | 需要 |
|---|---|
| 运行工具 | Python 3.10 或更新。Windows、macOS、Linux 都可以 |
| 用一句话驱动 | 能读本地 Skill 并运行终端命令的 AI 客户端，例如 Devin、Claude Code、Codex。没有也能直接用命令行 |
| 生成可编辑工程 | Node 26。没有的话让安装器下载一份私有的，不改系统环境 |
| 打开工程、用连接器 | 嘉立创 EDA 专业版 V4.1.60 或更新 |

不需要 API Key，也不需要另装模型。

## 安装

下载本仓库后，在仓库目录里运行：

```bash
python -B deploy.py --fetch --with-node
```

安装器依次做四件事：

1. 找到本机已有的 AI 客户端技能目录。
2. 按固定的 SHA-256 把两个公开依赖下载到缓存。内容对不上就不使用。
3. 把技能复制到每个客户端的 `easyeda-superbuddy/` 目录。目录里已有不同内容时停下，不覆盖。
4. 在每个安装目录里跑一次自检。

输出是一段 JSON。重点看三项：`clients` 里每个客户端的 `state`（`installed`、`verified` 或 `upgraded`）、
`dependencies` 是否都是 `verified`、`editable_ready` 是否为 `true`。`editable_ready` 为 `false` 时只能做需求和计划，不能出工程。

### 常用选项

| 选项 | 作用 |
|---|---|
| `--host devin` | 只装到一个客户端，可重复写。可选 `devin`、`claude`、`codex`、`agents` |
| `--skills-dir <目录>` | 装到其他客户端的技能父目录 |
| `--offline` | 默认行为，不联网。缺依赖时只能做计划 |
| `--fetch` | 下载缺少的工程生成器和本机通信库 |
| `--with-node` | 和 `--fetch` 一起用。没有 Node 26 时下载官方 26.13.1 到缓存 |
| `--resources <目录>` | 从你准备好的目录复制依赖，给不能联网的机器用 |
| `--check` | 只核对已有安装，不写任何文件 |
| `--upgrade` | 把未改动的旧版本移到备份目录，再装新版本 |
| `--uninstall` | 把已安装的技能移到备份目录，不删除 |

### 文件放在哪里

| 内容 | 位置 |
|---|---|
| Devin | Windows 是 `%APPDATA%\devin\skills`，其他系统是 `~/.config/devin/skills` |
| Claude Code | `~/.claude/skills` |
| Codex | `~/.codex/skills` |
| 通用 | `~/.agents/skills` |
| 依赖缓存 | `~/.cache/easyeda-superbuddy`，可用环境变量 `SUPERBUDDY_CACHE` 改 |
| 升级和卸载的备份 | 缓存目录下的 `backups/` |

安装后重开一次 AI 客户端的会话，技能才会被加载。

## 确认装好了

```bash
python -B deploy.py --check     # 逐文件核对每个客户端里的安装
python -B buddy.py doctor       # 看本机环境：内存分档、Node、构建器
python -B buddy.py selfcheck    # 不联网、不调模型的规则自检
```

## 第一次运行

```bash
python -B buddy.py demo --out ../superbuddy-demo
```

它会实际跑完 6 个案例，每个案例一个子目录。先看这两个文件：

- `preview/summary.svg`：结论卡，用浏览器就能打开。
- `REVIEW_HOLD.md`：中文复核单，逐条写明还差什么、要做什么。

输出目录必须是一个还不存在的新目录，放在仓库和你的工程之外。没有 Node 或构建器时加 `--plan-only`，这时只有计划，没有 `candidate/` 工程。
每个案例的预期结果见[实测案例](showcase.md)。

对 AI 说需求时，它走的是同一条路：先 `buddy.py brief` 取提案格式，再 `buddy.py run` 生成，最后 `buddy.py verify` 复验。

## 在嘉立创 EDA 里打开候选工程

把候选目录里的整个 `candidate/` 文件夹复制到一个新位置，用专业版客户端打开其中的 `SuperBuddyLab.eprj3`。
不要只复制这一个文件，原理图和 PCB 在旁边的子目录里。

打开后先做复核单里排在最前面的两件事：在层管理器里确认四层叠层，给 PGND 铺铜并重建。
这一步 v1.0.0 还没有在客户端里实测，遇到打不开或显示异常，请带上版本号反馈。

## 安装连接器（可选）

连接器只做一件事：你确认后，把**当前图页**的核对摘要交给本机 Agent。它不改工程，也不执行 Agent 发来的命令。

1. 客户端顶部菜单 **高级 → 扩展管理器 → 导入**，选择技能目录里的 `EasyEDA_SuperBuddy.eext`。
   旧界面的入口是 **设置 → 扩展 → 扩展管理器 → 导入扩展**。
2. 导入后，原理图和 PCB 页的顶部菜单会多出 **SuperBuddy**。

两种用法，任选其一：

| 用法 | 步骤 |
|---|---|
| 另存摘要，不开外部交互 | 图页里点 **SuperBuddy → 另存只读摘要…**，保存 JSON。再运行 `python -B buddy.py observe <文件> --project <工程UUID> --doc <文档UUID> --kind pcb` |
| 本机配对 | 在扩展管理器里给这个扩展勾选**外部交互**。Agent 运行 `python -B buddy.py listen --project <工程UUID> --doc <文档UUID> --kind pcb --out ../observed.json`，终端显示 8 位配对码。在图页点 **SuperBuddy → 交给本机 Agent 核对…**，输入配对码 |

配对只在本机 `127.0.0.1:49683` 等待 120 秒，一次有效。取回的内容是工程和文档标识、元件与网络数量、电源网络的最小线宽和孔数、原生规则检查的结论。
它不是完整网表，也不能证明工程已保存。

连接器 v1.0.0 只在模拟宿主里测过，没有在真实客户端导入。请只在新建的测试工程上试。

## 升级和卸载

```bash
python -B deploy.py --upgrade --fetch --with-node   # 旧版本移到备份目录，再装新版本
python -B deploy.py --uninstall                     # 已安装的技能移到备份目录
```

两个命令都不删除文件。如果你改过安装目录里的文件，它们会停下并保持原样，由你决定怎么处理。
备份目录和缓存里的依赖可以自己手动删除。

## 常见问题

| 现象 | 原因和处理 |
|---|---|
| `editable_ready: false` | 没有 Node 26 或没下载构建器。加 `--fetch --with-node` 重跑安装，或先用 `--plan-only` |
| `different or incomplete skill` | 目录里是另一个版本，或文件被改过。旧版本用 `--upgrade`；自己改过的先另存再处理 |
| `choose a new directory` | 输出目录已存在，或它的上级目录不存在。换一个新目录名 |
| `protected output tree` | 输出目录放在了技能目录、工程目录或以 `_HOLD` 结尾的目录里。换到别处 |
| `download digest mismatch` | 下载到的内容和固定散列不一致，文件不会被使用。换网络重试，不要手工替换文件 |
| AI 客户端里找不到技能 | 重开会话。用 `deploy.py --check` 确认列出的路径是这个客户端的技能目录 |
| 终端里中文乱码 | 用 `python -X utf8`，或把一句话存成 UTF-8 文本后用 `--text-file` 传入 |
| 结果是 `clarify` | 缺数据或说法不清。看 `REVIEW_HOLD.md` 里要补的那一项，补进原话后在新目录重跑 |
| 结果是 `scope` | 这不是本版会自动出工程的板型或动作。按 `workflow.json` 的阶段配合其他工具做 |
| `receipt digest differs` | 复验用的摘要和目录里的收据不一致。用首次运行时返回并另存的那个摘要 |
