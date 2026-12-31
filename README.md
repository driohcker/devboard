# DevBoard

[![CI](https://github.com/driohcker/devboard/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/driohcker/devboard/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/driohcker/devboard?display_name=tag&sort=semver)](https://github.com/driohcker/devboard/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

DevBoard 是一个本地优先、单用户的开源需求管理工作台，面向需要同时推进多个个人项目的开发者。它把零散想法收拢成按系统归档的需求，支持看板流转、重要级视图、下一步里程碑、完成归档、重复需求合并和可追溯的历史时间线。

不需要账号或云服务，服务只监听本机，数据保存在一个 SQLite 文件里。界面为中文。

> **直接下载：** Windows 用户可以在 [GitHub Releases](https://github.com/driohcker/devboard/releases/latest) 下载 `DevBoard-<版本>-windows-x64.zip`，解压后双击 `DevBoard.exe` 即可，不需要安装 Python 或 Node.js。

## 界面预览

| 看板 | 重要级 |
| --- | --- |
| ![看板：五个活动状态列](screenshots/board.png) | ![重要级：按 P0 到 P3 分组](screenshots/importance.png) |

| Markdown 与图片 | 下一步里程碑 |
| --- | --- |
| ![需求详情中的 Markdown 预览与图片](screenshots/markdown.png) | ![可编辑、可删除的下一步里程碑](screenshots/milestone.png) |

| 完成记录 | 提交时间线 |
| --- | --- |
| ![完成记录与只读详情](screenshots/completion.png) | ![紧凑的提交时间线与高亮变更徽标](screenshots/history.png) |

![合并需求](screenshots/merge.png)

截图全部由仓库内置的“示例系统”生成，不包含任何真实用户数据。

## 功能

- **分系统管理**：每个系统有独立的需求空间、描述、项目地址、未完成数量和独立的历史。
- **四种视图**：看板、列表、重要级、历史；数据只有一份，切换视图不会复制或转移需求。
- **统计直达**：顶部“总需求”“进行中”“已完成”“已合并”统计均可点击，跳转到列表并按对应类别筛选；查看“已合并”时会自动打开“含已合并”。
- **看板流转**：待评估 / 待处理 / 进行中 / 待验证 / 已搁置五个活动状态，拖拽卡片即可改状态。
- **完成与重新打开**：完成需求是一个独立动作，必须填写完成情况（支持 Markdown 和图片）。完成后需求只读并从看板、重要级视图移出，可在“已完成”列表中查看，也可以重新打开并恢复到完成前的状态。
- **下一步 / 里程碑**：在需求详情中无限追加“下一步”记录，可填写可选标题、Markdown 正文和图片，并可以编辑、删除；所有操作都会进入历史。
- **Markdown 与图片**：需求描述、完成记录和下一步都使用 Markdown 编辑器，支持编辑/预览切换、工具按钮、上传、粘贴和拖入图片。图片保存在 SQLite 中，不依赖外部图床。
- **重要级**：P0 紧急 / P1 高 / P2 中 / P3 低，在卡片、列表、详情和重要级视图中使用醒目的实心徽标；重要级视图按 P0 → P3 分组。
- **需求类型**：功能、缺陷、优化、调研、测试、部署、安全、文档、其他。
- **合并与解除合并**：把重复需求合并到主需求，来源需求的内容和历史不会丢失；之后可以解除合并。
- **项目信息**：为系统填写 GitHub、Gitee 或 GitLab 仓库地址后，可以读取并缓存公开仓库的最近更新、默认分支、语言、Star/Fork/开放 Issue 等上下文；获取失败不影响本地使用。
- **历史时间线**：按系统记录创建、更新、里程碑、完成、重新打开、合并、解除合并和删除。操作类型使用大号彩色文字，重要级、状态和类型变化解析成前后徽标，事件行高度随内容自适应。
- **本地备份**：页面左下角“导出数据”可下载包含图片 base64 数据的完整 JSON 备份。
- **示例数据**：首次使用可载入“示例系统”，随时删除。

### 明确的边界

DevBoard 当前是**单人、本机、无登录**的工具，不提供多用户协作、权限、云端同步、通用附件、标签或远程备份。服务默认只监听 `127.0.0.1`；不要把它暴露到不可信网络。详见 [SECURITY.md](SECURITY.md)。

## 下载与运行

### Windows 可执行包（推荐）

1. 打开 [最新 Release](https://github.com/driohcker/devboard/releases/latest)。
2. 下载 `DevBoard-<版本>-windows-x64.zip`，需要校验时同时下载 `SHA256SUMS.txt`。
3. 解压整个文件夹，然后双击 `DevBoard.exe`。**不要直接在压缩包里运行。**
4. 浏览器会自动打开 <http://127.0.0.1:8765/>。首次启动可能需要几秒。
5. 退出时点击页面左下角“退出工具”。关闭浏览器不会停止本地服务。

运行环境：Windows 10/11 x64，不需要安装 Python、Node.js 或 Git。

- 默认数据文件：`%LOCALAPPDATA%\DevBoard\devboard.db`
- 默认日志：`%LOCALAPPDATA%\DevBoard\server.log`
- 可以把源码版的 `data/devboard.db` 复制到上述位置，或使用 `DevBoard.exe --db <路径>` 直接指定数据库文件（先退出服务并备份）。
- 常用参数：`--port 8765`、`--no-open`（启动时不自动打开浏览器）、`--db <路径>`、`--host 127.0.0.1`。
- 如果 8765 端口已经运行着另一个 DevBoard，程序会直接打开已有页面。
- **可执行文件未进行代码签名**，Windows SmartScreen 可能提示“未知发布者”。请先核对 Release 中 `SHA256SUMS.txt` 的 SHA256，再决定是否运行：

  ```powershell
  Get-FileHash .\DevBoard-1.3.0-windows-x64.zip -Algorithm SHA256
  Get-Content .\SHA256SUMS.txt
  ```

### 从源码运行

环境要求：Python 3.10+（CI 使用 3.12）、Node.js 20+（CI 使用 24）、pnpm 11.28.5。运行后端不需要安装任何第三方 Python 包。

```powershell
# 1. 构建前端
cd frontend
pnpm install --frozen-lockfile
pnpm build
cd ..

# 2. 启动后端（Windows 也可以双击 start.cmd）
python backend/server.py --port 8765 --open
```

- Windows 的 `start.cmd` / `start.ps1` 会在后台启动服务并自动打开浏览器；`start.ps1 -Foreground -NoOpen` 可在当前控制台查看日志。可用 `start.cmd -NoOpen -Port 8766` 或设置 `DEVBOARD_PYTHON` 指定 Python。
- Linux / macOS 使用上面的 `python3` 命令即可（源码模式跨平台；Release 目前只提供 Windows 包）。
- 源码模式数据保存在 `data/devboard.db`，可用 `--db` 或 `DEVBOARD_DATA_DIR` 改到别处。
- 前端开发可使用 `pnpm dev`：Vite 会把 `/api` 代理到 `http://127.0.0.1:8765`，可用 `DEVBOARD_API_TARGET` 修改目标地址。

### 从源码构建 Windows 包

需要 Windows x64 和 Python 3.10+；构建脚本会在 `.build/pyinstaller-venv` 里安装固定版本的 PyInstaller，不会修改系统 Python。

```powershell
cd frontend
pnpm install --frozen-lockfile
pnpm build
cd ..
pwsh -File scripts/build-portable.ps1

# 用隔离的数据目录做一次真实启动与 API 检查
pwsh -File scripts/smoke-package.ps1 `
  -ExecutablePath release\DevBoard-1.3.0-windows-x64\DevBoard.exe `
  -DataDir .build\smoke-data
```

产物位于 `release/`：`DevBoard-<版本>-windows-x64.zip` 与 `SHA256SUMS.txt`。

## 数据与隐私

- 服务和浏览器页面都运行在本机；业务数据不发往任何第三方。图片以 BLOB 形式存放在同一个 SQLite 文件中。
- 为展示项目信息，读取 GitHub / Gitee / GitLab 公开仓库时，本机会向对应接口发起请求。私有 GitHub 仓库可以在启动前设置 `DEVBOARD_GITHUB_TOKEN`（或 `GITHUB_TOKEN`）提供只读令牌；令牌不会写入数据库。
- 历史中的“操作人”默认是当前系统用户名，可用 `DEVBOARD_ACTOR` 覆盖。每条历史会显示由事件内容计算出的 7 位短指纹，便于核对，但**不是**加密签名。
- JSON 导出包含所有系统、需求、里程碑、历史事件和图片；它没有自动导入 UI，请妥善保管。
- 删除系统会级联删除其中的需求、里程碑、图片和系统历史，请先备份。
- 仓库不包含任何真实用户数据库、备份或日志。演示截图使用“示例系统”和“演示用户”。

## 文档

| 文档 | 内容 |
| --- | --- |
| [架构说明](docs/ARCHITECTURE.md) | 前后端结构、SQLite 数据模型、历史与合并机制、冻结运行模型 |
| [API 参考](docs/API.md) | 全部 HTTP 接口、请求体、响应结构、错误码与状态规则 |
| [开发指南](docs/DEVELOPMENT.md) | 环境搭建、目录、开发模式、构建、打包与常见问题 |
| [开发规范](docs/CODING_STANDARDS.md) | Python / Vue / CSS / Markdown / 前端交互与文档规范 |
| [测试规范](docs/TESTING.md) | 自动化测试、手工检查清单、打包冒烟测试与测试数据规则 |
| [分支管理规范](docs/BRANCHING.md) | GitHub Flow、分支命名、Conventional Commits、版本与发布分支 |
| [CI/CD 规范](docs/CI_CD.md) | CI 工作流、Release 工作流、权限、缓存与失败处理 |
| [发布流程](docs/RELEASE.md) | 版本号、changelog、标签、Release 资产与人工兜底流程 |
| [贡献指南](CONTRIBUTING.md) | 如何报告问题、提交 PR、签署许可与评审要求 |
| [安全策略](SECURITY.md) | 漏洞报告方式、支持版本与安全模型 |
| [行为准则](CODE_OF_CONDUCT.md) | 社区行为期望与举报渠道 |
| [支持说明](SUPPORT.md) | 获取帮助的渠道、支持范围与响应预期 |
| [变更日志](CHANGELOG.md) | 版本变更记录 |
| [第三方许可](THIRD_PARTY_NOTICES.md) | 前端依赖、Python、PyInstaller、OpenSSL 等许可文本 |

产品意图见 [PRODUCT.md](PRODUCT.md)，界面设计系统（Mineral Workbench）见 [DESIGN.md](DESIGN.md)。

## 开发与验证

```powershell
# 后端接口测试（使用临时数据库，不会碰真实数据）
python backend/tests/test_api.py -v

# 前端编译检查
cd frontend
pnpm install --frozen-lockfile
pnpm build
```

CI 会在 Ubuntu / Windows 上运行后端测试、构建前端，并在 Windows 上构建便携包后启动 exe 做冒烟测试；打上 `v*.*.*` 标签会触发 Release 工作流。详见 [docs/CI_CD.md](docs/CI_CD.md)。

## 参与贡献

欢迎提交缺陷报告、功能建议、文档改进和代码。开始之前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)、[行为准则](CODE_OF_CONDUCT.md) 和 [分支管理规范](docs/BRANCHING.md)。安全问题请不要公开 Issue，按 [SECURITY.md](SECURITY.md) 私下报告。

提交贡献即表示你同意以 [MIT License](LICENSE) 授权你的贡献；项目不要求额外的 CLA。

## 版本

当前版本为 **1.3.0**。版本号遵循 [Semantic Versioning](https://semver.org/)；历史见 [CHANGELOG.md](CHANGELOG.md)，范围说明见 [docs/RELEASE.md](docs/RELEASE.md)。

## 许可证

[MIT](LICENSE) © 2026 DevBoard contributors。第三方组件许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## English Overview

DevBoard is a local-first, single-user requirement management workspace for developers who track several projects. It is a standalone Python + SQLite web app with a Vue 3 frontend. You can create requirements per system, move them across a five-column kanban board, rank them from P0 to P3, record milestones, archive completed requirements, merge duplicates, and review an auditable event timeline.

The Windows package requires no Python or Node.js installation. Download the latest zip from [GitHub Releases](https://github.com/driohcker/devboard/releases/latest), extract it, and run `DevBoard.exe`. Data is stored locally in SQLite. DevBoard is not a multi-user server: it has no authentication or authorization and should stay bound to localhost. Documentation is currently written in Chinese; API behavior is specified in [docs/API.md](docs/API.md), and the code is MIT licensed.
