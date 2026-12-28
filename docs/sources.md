# 上游与许可

本项目新代码见 [MIT](../LICENSE)。不是嘉立创、模型发布方或下列项目官方产品。不附带第三方执行程序、编译产物、客户工程或模型权重。附件中的扩展为本项目独立实现。

|来源|使用范围与许可|
|---|---|
|[zhoushoujianwork/easyeda-agent](https://github.com/zhoushoujianwork/easyeda-agent/tree/cff9d75db1087ef217d785085cff50327ec8ac70)|设计参照及可选 `easyeda health` 只读集成。上游整体 MIT，`extension/src/beautify` 例外 Apache-2.0；未复制上游连接器、美化模块或编译包|
|[嘉立创扩展指南](https://prodocs.lceda.cn/cn/api/guide/extension-json.html)、[官方 SDK](https://github.com/easyeda/easyeda-api-sdk/tree/6dd790c92482968f6431709fad80da6cc01b0b07)|SDK Apache-2.0，参照清单、浏览器 IIFE 和 ZIP 约定；用 `@jlceda/pro-api-types` 0.4.34 核过签名。扩展主进程只用 `eda.*` 提供的宿主接口，不加载远程代码|
|[easyeda/easyeda-eprj3-skill](https://github.com/easyeda/easyeda-eprj3-skill/tree/594be6ebd1febc3001fd3aa3787eba7ffbd37b47)|MIT。固定版本 `scripts` 与 `templates` 在临时目录受限执行，原归档含许可。不是官方客户端导入测试|
|[websockets 16.0](https://pypi.org/project/websockets/16.0/)|BSD-3-Clause，固定纯 Python wheel 供可选本机单次配对，原归档含许可|
|[Node 26.13.1](https://nodejs.org/dist/v26.13.1/)|可选私有运行时，按官方 `SHASUMS256.txt` 固定 Windows/Linux/macOS 的 x64 和 arm64 归档；Node 自身 MIT，依赖许可见原归档|
|[llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13741)、[模型清单](models.md)|独立实验环境。llama.cpp MIT，两个公开 GGUF 的模型卡声明 Apache-2.0。下载、再分发遵循各自上游许可。|

## 图和吉祥物

- 案例图是工具的输出原件（`preview/*.svg`），由 [picture.py](../superbuddy/picture.py) 按工程数据画出。图里的文字用读者设备上的字体显示。
- 水豚吉祥物是为本项目画的原创形象：棕色毛、眯眼、头顶闪电、右下角对勾。它不是任何已有卡通形象或表情包的衍生作品，也没有使用别人的素材。
- logo、徽章和两张宣传图由 [scripts/brand.py](../scripts/brand.py) 生成。位图里的文字用 Noto Sans SC（SIL OFL 1.1）渲染，字体文件不随仓库分发。

## 依赖从哪里来

固定获取地址、版本和摘要都列在 [runtime.py](../superbuddy/runtime.py)。默认安装不联网，损坏缓存直接停用，不偷偷换新版本。离线机器可从已审查的缓存目录用 `--resources` 提供原版构建器 ZIP 和 wheel；Node 需事先可用。缓存默认位于 `~/.cache/easyeda-superbuddy`，也可显式设置 `SUPERBUDDY_CACHE`。不收集账号配置、不注册全局服务，不需要云模型密钥。
