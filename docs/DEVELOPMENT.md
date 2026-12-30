# 开发指南

本文说明如何搭建 DevBoard 开发环境、运行测试、构建前端和打包 Windows 可执行程序。提交代码前请同时阅读 [开发规范](CODING_STANDARDS.md)、[测试规范](TESTING.md)、[分支管理规范](BRANCHING.md) 和 [贡献指南](../CONTRIBUTING.md)。

## 环境要求

| 工具 | 版本 | 用途 |
| --- | --- | --- |
| Python | 3.10+（CI 使用 3.12） | 运行后端、接口测试；打包也使用 Python 3.12 |
| Node.js | 20+（CI 使用 24） | 构建前端 |
| pnpm | 11.28.5（已写入 `frontend/package.json` 的 `packageManager`） | 安装前端依赖 |
| Git | 任意较新版本 | 克隆、分支与提交 |
| PowerShell 7（`pwsh`） | 打包和冒烟测试脚本需要 | Windows 构建与验证 |

后端运行时不需要任何第三方 Python 包；测试也只用标准库。前端依赖由 `frontend/pnpm-lock.yaml` 锁定，请始终使用 `--frozen-lockfile` 安装。

## 获取代码与首次构建

```powershell
git clone https://github.com/driohcker/devboard.git
cd devboard

cd frontend
pnpm install --frozen-lockfile
pnpm build
cd ..
```

如果还没有安装 pnpm，可以先安装 Node.js 20+，然后启用 Corepack：

```powershell
corepack enable
corepack prepare pnpm@11.28.5 --activate
```

## 运行

### 生产构建模式

先完成上面的前端构建，然后：

```powershell
python backend/server.py --port 8765 --open
```

不传 `--open` 时不会自动打开浏览器。Windows 上还可以使用：

```powershell
.\start.cmd                 # 后台启动并打开浏览器
.\start.ps1 -Foreground     # 在当前控制台运行，方便查看日志
.\start.ps1 -NoOpen -Port 8766
```

`start.ps1` 按以下顺序寻找 Python 3：`DEVBOARD_PYTHON` → `py -3` → `python` → `%LOCALAPPDATA%\Programs\Python\Python3*\python.exe`。

### 前端开发模式

后端和 Vite 开发服务器可以分开运行。Vite 会把 `/api` 代理到 `http://127.0.0.1:8765`：

```powershell
# 终端 A：后端
python backend/server.py --port 8765 --db .build\dev.db

# 终端 B：前端（热更新）
cd frontend
pnpm dev
# 打开 http://127.0.0.1:5173/
```

- 在开发模式下，`http://127.0.0.1:5173/` 是界面入口；`http://127.0.0.1:8765/` 只有在你已构建 `frontend/dist` 时才会提供生产页面。
- 使用不同的后端端口时，在启动 Vite 前设置 `DEVBOARD_API_TARGET=http://127.0.0.1:<端口>`。
- 修改样式/组件时 Vite 会热更新；修改后端需要手动重启 Python 进程。
- 开发时请使用 `.build\` 或 `data\` 下的临时数据库，不要修改或提交真实使用的数据库。

### 数据目录

| 运行方式 | 默认数据位置 |
| --- | --- |
| 源码 | `<项目根>/data/devboard.db` |
| Windows 可执行包 | `%LOCALAPPDATA%\DevBoard\devboard.db` |

可以用 `--db <文件>` 指定单个数据库，或用 `DEVBOARD_DATA_DIR=<目录>` 指定整个数据目录（数据库和日志都在其中）。`DEVBOARD_DATA_DIR` 在进程启动时读取。

## 代码结构

```text
backend/
  server.py                 后端、静态服务、SQLite schema 与 API
  tests/test_api.py         unittest 端到端接口测试
frontend/
  src/
    App.vue                 主状态、视图切换、筛选与弹窗/抽屉编排
    api.js                  fetch 封装
    constants.js            枚举、颜色、日期与历史解析辅助
    styles.css              全部视觉规则与响应式样式
    components/             看板、列表、重要级、历史、抽屉、Markdown 等
  index.html
  vite.config.js            Vite 构建与 /api 开发代理
  package.json
  pnpm-lock.yaml
docs/                       架构、API、规范、发布文档
scripts/
  build-portable.ps1        构建 Windows 便携包
  devboard.spec             PyInstaller 配方
  smoke-package.ps1         启动打包后的 exe 并验证健康/静态/API
screenshots/                基于示例数据的公开截图
PRODUCT.md / DESIGN.md      产品意图与视觉系统
```

更深入的调用流和数据模型见 [架构说明](ARCHITECTURE.md)。

## 测试

```powershell
# 后端接口回归（测试使用临时数据库和随机端口）
python backend/tests/test_api.py -v

# 前端编译检查
cd frontend
pnpm install --frozen-lockfile
pnpm build
```

手工检查清单、如何新增测试和打包冒烟测试见 [测试规范](TESTING.md)。

## 环境变量

| 变量 | 作用 | 默认 |
| --- | --- | --- |
| `DEVBOARD_DATA_DIR` | 覆盖数据目录（数据库和日志） | 源码 `data/`；冻结 `%LOCALAPPDATA%\DevBoard` |
| `DEVBOARD_ACTOR` | 历史和完成记录中的操作人 | 当前系统用户名 |
| `DEVBOARD_GITHUB_TOKEN` / `GITHUB_TOKEN` | 读取私有 GitHub 仓库信息时使用的只读令牌 | 不使用 |
| `DEVBOARD_DEBUG` | 设为任意非空值时在控制台输出 HTTP 访问日志 | 关闭 |
| `DEVBOARD_PYTHON` | `start.ps1` 优先使用的 Python 可执行文件 | 自动探测 |
| `DEVBOARD_API_TARGET` | Vite 开发服务器的 `/api` 代理目标 | `http://127.0.0.1:8765` |
| `DEVBOARD_NO_DIALOG` | 设为任意非空值时，冻结版本启动失败不弹 Windows 对话框；自动化脚本使用 | 关闭 |
| `DEVBOARD_VERSION` | 仅供构建脚本传给 PyInstaller spec，不要在运行时手动设置 | 由 build 脚本写入 |

## 构建 Windows 可执行包

先确保 `frontend/dist` 是最新构建，然后：

```powershell
pwsh -File scripts/build-portable.ps1
```

脚本会：

1. 读取 `backend/server.py` 的 `APP_VERSION`，并校验 `frontend/package.json` 的版本和前端构建是否存在。
2. 在 `.build/pyinstaller-venv` 创建隔离虚拟环境，安装固定版本的 `pyinstaller==6.22.3`（`-SkipVenvInstall` 可跳过重复安装）。
3. 用 `scripts/devboard.spec` 构建 onedir 布局，输出 `.build/dist/DevBoard/DevBoard.exe`。
4. 把 exe、`_internal/`、`LICENSE`、`THIRD_PARTY_NOTICES.md` 和生成的 `README.txt` 放进 `release/DevBoard-<版本>-windows-x64/`。
5. 生成 `release/DevBoard-<版本>-windows-x64.zip` 与 `release/SHA256SUMS.txt`。

产物和 `.build/` 均被 Git 忽略，不会提交。PyInstaller 只安装到构建虚拟环境，不需要修改系统 Python。

用隔离数据目录验证产物：

```powershell
pwsh -File scripts/smoke-package.ps1 `
  -ExecutablePath release\DevBoard-1.3.0-windows-x64\DevBoard.exe `
  -DataDir .build\smoke-data
```

脚本会启动 exe（不打开浏览器）、检查健康接口、加载全部前端资源、创建/完成一条需求、上传并读回一张图片、确认导出内容，然后调用退出接口。它不会访问真实用户数据库。若你的环境限制向系统临时目录写入，请像上面一样显式传入 `-DataDir`（放在项目 `.build/` 下）。

> 窗口化应用在无交互的自动化环境里启动时需要可用的标准输入输出句柄；打包冒烟测试脚本通过重定向到日志文件实现这一点。用户从资源管理器双击 exe 不需要这些参数。

## 常见问题

**页面提示“前端尚未构建”**

运行 `cd frontend; pnpm install --frozen-lockfile; pnpm build`。`start.ps1` 在没有 `frontend/dist/index.html` 时也会给出提示。

**8765 端口被占用**

如果占用者也是 DevBoard，使用 `--open`/双击启动会直接打开已有实例；否则用 `--port` 换端口。开发脚本可用 `.\start.ps1 -Port 8766`。

**打包后 exe 启动失败**

查看 `%LOCALAPPDATA%\DevBoard\server.log`（或用 `DEVBOARD_DATA_DIR` 指定的目录）。确认数据目录可写、端口未被其他程序占用。在自动化/CI 环境里用 `scripts/smoke-package.ps1`，它会把 stderr 和启动错误打印出来。

**第一次运行被 SmartScreen 拦截**

发布包未签名，SmartScreen 可能提示未知发布者。请核对 `SHA256SUMS.txt` 和 Release 说明；不要绕过企业安全策略。代码签名需要维护者另行配置证书，当前 CI 不进行签名。

**修改前端后生产页面没有变化**

生产页面读取 `frontend/dist/`，需要重新 `pnpm build`。只有 `pnpm dev` 才会实时热更新。

**历史中的变更徽标不显示**

`HistoryTimeline.vue` 依赖 `updated` 事件描述里的“重要级/状态/类型：旧值 → 新值”格式。修改后端生成这些描述的代码时，请同步更新前端解析和后端测试。

**测试使用了真实数据库吗？**

不会。`backend/tests/test_api.py` 为每个测试进程创建临时目录、临时端口和临时数据库；前端的 `pnpm build` 不访问数据库。但请始终避免把 `data/devboard.db`、备份、日志或带真实项目名的截图加入 Git。
