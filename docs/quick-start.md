# 快速开始

这页讲怎么装、怎么确认装好了、怎么升级和卸载，以及常见问题怎么处理。只想先看效果，直接跳到[第一次运行](#第一次运行)。

## 你需要什么

| 用途 | 需要 |
|---|---|
| 运行工具 | Python 3.10 或更新。Windows x64 实测，macOS 和 Linux 尚待实机验证 |
| 用一句话驱动 | 能读本地 Skill 并运行终端命令的 AI 客户端，例如 Devin、Claude Code、Codex。没有也能直接用命令行 |
| 项目工作单、直流初筛、导出核对 | 只需 Python 标准库，不要求打开 EDA |
| 在编辑器中画图 | 经用户授权的嘉立创 EDA 专业版及可用的官方 CLI 或其他已审核接口；本机案例为 4.1.140 |
| 可选只读连接器 | V4.1.60 或更新的 V4。4.1.140 安装已验证，客户端菜单和配对未实测 |
| 维护者离线建板回归 | Node 26+ 和固定版本的构建器。与用户任意工程的可编辑性无关 |

本地工具和示例不需要 API Key，也不需要另装模型。使用 AI 客户端时，模型选择、数据处理和费用按该客户端的设置执行。

## 安装

从可信来源取得源码或 Skill 压缩包，解压后进入包含 `deploy.py` 的目录。默认离线安装：

```bash
python -B deploy.py --offline
```

如果缺依赖且允许下载，运行：

```bash
python -B deploy.py --fetch --with-node
```

安装器依次做四件事：

1. 找到本机已有的 AI 客户端技能目录。
2. 按固定的 SHA-256 核对缓存。只有传了 `--fetch` 才会下载缺少的公开依赖，内容对不上就不使用。
3. 把技能复制到每个客户端的 `easyeda-superbuddy/` 目录。目录里已有不同内容时停下，不覆盖。
4. 在每个安装目录里跑一次自检。

输出是一段 JSON。重点看三项：`clients` 里每个客户端的 `state`（`installed`、`verified` 或 `upgraded`）、
`dependencies` 哪些可用、`editable_scope` 对应哪一种测试。`editable_ready` 只表示内部离线回归构建器是否就绪，不能代表当前用户工程已就绪。

### 常用选项

| 选项 | 作用 |
|---|---|
| `--host devin` | 只装到一个客户端，可重复写。可选 `devin`、`claude`、`codex`、`agents` |
| `--skills-dir <目录>` | 装到其他客户端的技能父目录 |
| `--offline` | 默认行为，不联网。可用通用工作单、直流初筛与导出核对 |
| `--fetch` | 下载缺少的工程生成器和本机通信库 |
| `--with-node` | 和 `--fetch` 一起用。没有 Node 26 时下载官方 26.13.1 到缓存 |
| `--resources <目录>` | 从你准备好的目录复制依赖，给不能联网的机器用 |
| `--check` | 核对已有安装并运行临时自检，不改安装内容 |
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

第一条命令在源码根运行。若安装时指定了 `--host` 或 `--skills-dir`，检查时传入同样的目标。再进入输出中 `clients` 对应的 `path` 运行后两条，确认实际安装的那份技能可用。

```bash
python -B deploy.py --check     # 逐文件核对每个客户端里的安装
python -B buddy.py doctor       # 看本机环境：内存分档、Node、构建器
python -B buddy.py selfcheck    # 不联网、不调模型的规则自检
```

## 第一次运行

回到解压的源码目录，确认旁边有放输出的空间：

```bash
python -B buddy.py demo --out ../sensor-demo
python -B buddy.py brief "核对六层板的叠层、阻抗和回流"
python -B buddy.py run "核对六层板的叠层、阻抗和回流" --project reader --out ../reader-r1
```

第一条用固定提案演示土壤湿度记录器的工作单。后两条展示自定义项目，未传提案时只按规则提示，不运行模型。先看两个文件：

- `REVIEW_HOLD.md`：原话、可核对的摘录、下一项最重要的问题。
- `workflow.json`：对应的任务、为什么要查、哪些环节尚未执行。

输出目录必须是一个还不存在的新目录，放在仓库和你的工程之外。单独保存终端给出的 `receipt_sha256`，复验时用 `python -B buddy.py verify ../reader-r1 --receipt <保存的摘要>`。

对 AI 说需求时，助手可以先 `brief` 取格式，再用原话中的证据构造[提案](../examples/host.json)，`run` 生成复核单，`verify` 复验。接下来按[工作流](workflow.md)和可用工具继续。改版、计算和导出文件的完整命令见[功能与输入格式](FEATURES.md)。

## 试试整理摆件和走线

在解压目录运行 `python -B buddy.py tidy examples/layout.json --out ../layout-review`，用浏览器看输出中的 `comparison.svg`。它是合成窗口的对照图，不需要安装连接器，也不会改现有工程。已有板的只读统计、输入格式和反例见[摆件与布线](layout.md)。

## 什么时候需要打开 EDA

只有需要新建、编辑或核对原生画布时，才确认工作副本和操作范围。不要在日常工作窗口试写。实际分批绘图和布线由宿主助手调用受支持的 EDA 工具完成，单独的 CLI 工作单和只读扩展都不能代办。见[徽章实机案例](showcase.md)。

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

1.1.0 在独立练习会话安装并回读为已启用，外部交互保持关闭。上表为操作说明，客户端的菜单点击和真实配对未验收。原理图元件按当前页统计，网络按整份网表统计；PCB 只回传常见电源轨的线段和过孔统计，不含铺铜。没有匹配的电源网时会提示缺少证据。

## 升级和卸载

```bash
python -B deploy.py --offline --upgrade --host devin   # 示例：仅升级 Devin
python -B deploy.py --check --host devin               # 核对新安装
```

如果要卸载，可用 `python -B deploy.py --uninstall --host devin`，将安装移到备份目录。其他客户端替换 `--host` 参数即可。如果你改过安装目录里的文件，安装器会停下并保持原样。
升级只接受版本号更低且清单完整的安装，备份位置需要和安装目录在同一卷。备份重名或目录重定向时停止。多个客户端按顺序处理，不提供事务式回滚，遇到中断先核对各目录和备份，不要盲目重跑。
备份目录和缓存里的依赖可以自己手动删除。

## 常见问题

| 现象 | 原因和处理 |
|---|---|
| `editable_ready: false` | 可选离线建板回归依赖未就绪，不影响普通工作单、`dc` 或 `audit` |
| `different or incomplete skill` | 目录里是另一个版本，或文件被改过。旧版本用 `--upgrade`；自己改过的先另存再处理 |
| `choose a new directory or file` | 输出目录或文件已存在，或它的上级目录不存在。请换一个新名称 |
| `protected output tree` | 输出目录放在了技能目录、工程目录或以 `_HOLD` 结尾的目录里。换到别处 |
| `download digest mismatch` | 下载到的内容和固定散列不一致，文件不会被使用。换网络重试，不要手工替换文件 |
| AI 客户端里找不到技能 | 重开会话。用 `deploy.py --check` 确认列出的路径是这个客户端的技能目录 |
| 终端里中文乱码 | 用 `python -X utf8`，或把一句话存成 UTF-8 文本后用 `--text-file` 传入 |
| 结果是 `clarify` | 缺数据或说法不清。看 `REVIEW_HOLD.md` 里要补的那一项，补进原话后在新目录重跑 |
| 结果是 `review` | 已有部分证据，仍须核对含义和原始资料；不表示自动建板或放行 |
| `receipt digest differs` | 复验用的摘要和目录里的收据不一致。用首次运行时返回并另存的那个摘要 |
