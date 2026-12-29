# 上游与许可

本项目新代码见 [MIT](../LICENSE)。不是嘉立创、模型发布方或下列项目官方产品。不附带第三方执行程序、客户工程或模型权重。附件中的扩展为本项目独立实现。

|来源|使用范围与许可|
|---|---|
|[嘉立创 EDA CLI 实机练习](https://oshwhub.com/article/article_lbarnkya)|依据公开题目独立创建 R271，未复用文章图片。另以 [Release 附件](https://github.com/kianwa/EasyEDA_SuperBuddy/releases/tag/v1.3.0)分享脱敏工程和制造资料，不附账户或整套器件库。工程引用的第三方符号、封装与图框等权利归原权利人|
|[AI 硬件开发工具生态灵感库](https://oshwhub.com/article/article_lmecuseu)|任务方向与顺序参考，A01–A13、T01–T10 为本项目索引。范围和证据是本项目对照结果，不是主办方认证|
|[zhoushoujianwork/easyeda-agent](https://github.com/zhoushoujianwork/easyeda-agent/tree/cff9d75db1087ef217d785085cff50327ec8ac70)|设计参照及可选 `easyeda health` 只读集成。上游整体 MIT，`extension/src/beautify` 例外 Apache-2.0；未复制上游连接器、美化模块或编译包|
|[嘉立创扩展指南](https://prodocs.lceda.cn/cn/api/guide/extension-json.html)、[官方 SDK](https://github.com/easyeda/easyeda-api-sdk/tree/6dd790c92482968f6431709fad80da6cc01b0b07)|SDK Apache-2.0，参照清单、浏览器 IIFE 和 ZIP 约定；用 `@jlceda/pro-api-types` 0.4.34 核过签名。扩展主进程只用 `eda.*` 提供的宿主接口，不加载远程代码|
|[easyeda/easyeda-eprj3-skill](https://github.com/easyeda/easyeda-eprj3-skill/tree/594be6ebd1febc3001fd3aa3787eba7ffbd37b47)|MIT。固定版本 `scripts` 与 `templates` 在临时目录受限执行，原归档含许可。不是官方客户端导入测试|
|[websockets 16.0](https://pypi.org/project/websockets/16.0/)|BSD-3-Clause，固定纯 Python wheel 供可选本机单次配对，原归档含许可|
|[Node 26.13.1](https://nodejs.org/dist/v26.13.1/)|可选私有运行时，按官方 `SHASUMS256.txt` 固定 Windows/Linux/macOS 的 x64 和 arm64 归档；Node 自身 MIT，依赖许可见原归档|
|[llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13741)、[模型清单](models.md)|独立实验环境。llama.cpp MIT，两个公开 GGUF 的模型卡声明 Apache-2.0。下载、再分发遵循各自上游许可。|

## 图和吉祥物

- [局部摆件对比图](assets/layout.svg)由 [tidy_view.py](../superbuddy/tidy_view.py) 根据[合成窗口](../examples/layout.json)和本机选出的几何绘制，打包时重算。布局方法参考 [TI 高速接口指南 §2.4](https://www.ti.com/lit/an/spraar7j/spraar7j.pdf)、[ADI AN-136 开关电源热回路](https://www.analog.com/en/resources/app-notes/an-136.html)、[JLCPCB 位号可读性](https://jlcpcb.com/blog/pcb-reference-designators)和[阻焊开窗与丝印](https://jlcpcb.com/blog/character-design-specifications)。仅引用设计原理，不转载图文；实际间距及叠层须取本项目规则。
- R271 的原理图、电源局部和 PCB 图裁自同版原生画布。另两面制造图及 J1 钢网图由同一份 Gerber 与钻孔文件绘制，底面按实物方向水平翻转，颜色用于区分材料。源图、成图摘要和查看范围见[徽章记录](../evidence/badge.json)，不分发厂商手册原图。直流对比图读取[合成输入](../examples/distribution.json)重算；框架图仅说明工作方式。内部回归的 `preview/*.svg` 由 [picture.py](../superbuddy/picture.py) 按数据绘制。
- [黄色水豚矢量母版](assets/logo.svg) 为本项目绘制。耳机上的折线与两个焊盘组成闪电。没有引入第三方角色图、贴纸或商标，也不代表获任何品牌授权。
- 在源码仓库运行 `python -B scripts/brand.py` 可从同一 SVG 导出 [1024 像素透明图](assets/logo.png)、512 像素扩展图标、[横幅](assets/store-banner.jpg) 和 GitHub 社交图 `docs/assets/social-preview.png`。加 `--keep-logo` 沿用现有图标，只重绘宣传图、直流图和徽标。仅维护者重新渲染时需要 Pillow、本地 Chromium 和 Noto Sans SC（SIL OFL 1.1）；可传 `--browser`、`--font` 指定路径。字体文件不随仓库分发，部署 Skill 不运行此脚本。

## 依赖从哪里来

固定获取地址、版本和摘要都列在 [runtime.py](../superbuddy/runtime.py)。默认安装不联网，损坏缓存直接停用，不偷偷换新版本。离线机器可从已审查的缓存目录用 `--resources` 提供原版构建器 ZIP 和 wheel；Node 需事先可用。缓存默认位于 `~/.cache/easyeda-superbuddy`，也可显式设置 `SUPERBUDDY_CACHE`。不收集账号配置、不注册全局服务，不需要云模型密钥。
