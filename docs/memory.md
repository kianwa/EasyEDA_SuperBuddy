# 跨 Harness 项目记忆

一个项目一个私有工作目录。让各助手读同一份 Skill 规则，用各自的 Python 3.10+ 调用 `memory.py`，不依赖聊天、账号或模型。以下用已有的 `../lab` 作为工作目录，里面已有 `spec.md`。路径相对于执行命令的目录，证据相对于工作目录。实际使用推荐绝对工作目录。

```bash
python -B memory.py save ../lab --project sensor --base new --harness Devin --goal "户外温度记录" --constraints "原安装孔不动" --decisions "保留有线接口，现场无网络" --done "核对接口需求" --blocked "待确认最低温度" --next "查传感器温度范围" --track spec.md
python -B memory.py resume ../lab --project sensor
python -B memory.py resume ../lab --project sensor --markdown
python -B memory.py resume ../lab --project sensor --revision 1
```

给新助手的开场语：「用 SuperBuddy 接手工作目录 …，代号 sensor。先恢复最新记忆，说明已核实和待查项，再继续。」没有自动加载 Skill 的宿主，可在项目自己的 AGENTS.md 或 CLAUDE.md 中放这句提示。工具不自动修改其他宿主配置。

- 首次用 `--base new`。下次保存使用接手时返回的 `receipt`，修改 `--harness` 和内容。每条是完整现状，保留仍有效的约束与决策，旧版用 `--revision` 回看。每次只读取一份，长资料留原文件。
- `--track` 可重复，后续自动继承。优先跟踪需求、工作单收据、设计和报告；区分假设、计算、现场与实测。`changed_or_missing` 非空时退出 1。先检查变动，再用 `--reconcile "变更依据"` 接受新摘要；移除旧证据还需 `--drop 相对路径`。没有跟踪文件不意味着工程已核实。
- 两个会话从同一版出发，只有先提交者成功。另一方重新读取、核实并合并，不能覆盖。数据库只保护记忆写入，不锁 EDA，现场仍须独占、重新回读。任何授权都不随记忆转移。
- 本地 `.superbuddy/memory.sqlite3` 保存追加快照；JSON 是默认输出，Markdown 供阅读。不要存密码、原始对话或个人信息。项目仓自行忽略 `.superbuddy/`，数据库不加密。换机器先停止全部写入，再私下迁移完整工作目录并核对最后一次独立保存的摘要。不要用网盘并发同步活动数据库。摘要不是签名，也不能防止整个目录被回滚。
