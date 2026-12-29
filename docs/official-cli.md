# 官方桌面 CLI 核对

依据[嘉立创 CLI 指南](https://prodocs.lceda.cn/cn/api/guide/cli.html)及[官方 For AI 文档](https://prodocs.lceda.cn/docs/cli-for-ai.md)。国内客户端 V4.1.70 起内置 `lceda-pro`，国际版资料中的 `easyeda-pro` 是另一可执行文件。浏览器版不提供该桌面会话桥。`buddy.py doctor --eda` 检查的是另一条第三方链路。

```bash
python -B official_cli.py --online --docs-only
python -B official_cli.py --method SCH_SourcePrimitiveWire.add
lceda-pro --help
lceda-pro doc api --class-name SCH_SourcePin --method-name getGeometry
lceda-pro doc format --help
```

默认只读本机。不带 `--online` 不联系网站。在线模式只取上述两个公开地址，比较指南正文和 AI 文档的空白归一化摘要。`CHANGED` 或 `UNAVAILABLE` 退出 1；只当变更提醒，不执行网页内容。每次接手、发布前和客户端升级后检查，变更时逐段复核相关流程、参数、返回值和反例，再人工更新 `official_cli.py` 基准。禁止直接接受新摘要。可用 `--online --docs-only` 做定时检查，默认不安装后台任务。

本机检查从帮助标题读版本，核关键选项、六个方法的可见性、异步标志、参数与返回类型。`--method` 可重复，额外方法只展示，不在基线内。4.1.148 的五个 beta 方法须逐次查实际文档，不能把具名类型内部字段或未查方法视为已验证。`doctor` 返回成功不等于 `connected` 和 `versionMatch` 同为真。未连接或不匹配退出 1；离线查询仍可用。退出 0 也不是工程操作许可。

## 现场顺序

1. 用户授权后核 `lceda-pro session list`、`lceda-pro mode query --session <id>`、会话来源、目标工程、文档与并发。优先复用已核实会话；每次 `open` 会另建窗口。推荐半离线本地工程，不代切模式、关闭或终止用户会话。`.eprj3` 双向同步，不直接改运行中工程的磁盘文件。
2. 查 `invoke --help`，只用已审核的接口和显式 `--session`。核进程结果、顶层 `ok`、`value` 内业务状态及嵌套 `ok`，按返回类型处理 false、超时和缺失。不把执行成功当保存成功。工程树等 `DMT_Project.waitForReady`；标签页等 `DMT_EditorControl.waitForDocumentReady`，均须确认布尔结果。
3. 原理图优先官方 Source 接口，显式指定 `projectId`、`schematicName`、`pageName`；按 `SCH_SourcePin.getGeometry` 读真实端点，精确接线。不能从 SCH 猜 PCB Source 签名。运行 `doc api` 逐方法核实，未公开或不可用时停止依赖操作。
4. 画布、网表、DRC、渲染前等 `SCH_Document.waitForAllDocsConsistent`；交接文件前另等 `SCH_SourceDocument.waitForPersistReady`，核 `pendingDocs` 空、`pendingManifest` 为假。`notApplicable` 不证明本地落盘。超时先读状态，不重放写入，不用固定休眠代替等待。继续执行[保存重开和制造复核](workflow.md)。
