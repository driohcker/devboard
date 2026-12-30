# 架构说明

本文描述 DevBoard 1.3.0 的实际实现。接口字段见 [API 参考](API.md)，开发和构建步骤见 [开发指南](DEVELOPMENT.md)。

## 目标与约束

DevBoard 刻意保持小而完整：

- 单用户、本机运行，不需要账号、数据库服务、Git 或云端依赖。
- 后端运行时只依赖 Python 标准库和 SQLite，不引入 Web 框架或 ORM。
- 前端是静态单页应用，构建产物由同一个 Python 进程托管。
- 数据必须可备份、可迁移、可追溯；已完成和已合并需求的核心内容不能因 UI 调整而丢失。
- Windows 发布包不依赖用户安装 Python 或 Node.js。

这些约束决定了下面的实现选择：一个后端文件、一个 SQLite 数据库、一个 Vue 应用、一个可执行包。

## 总览

```text
┌─────────────────────────────────────────────┐
│ 浏览器                                       │
│ Vue 3 + Element Plus SPA                    │
│ 看板 / 列表 / 重要级 / 历史 / 详情抽屉        │
└──────────────────┬──────────────────────────┘
                   │ HTTP（同源，默认仅 127.0.0.1:8765）
                   ▼
┌─────────────────────────────────────────────┐
│ backend/server.py                           │
│ ThreadingHTTPServer + Handler               │
│  ├─ /api/*             JSON API             │
│  ├─ /api/images/{id}   图片 BLOB             │
│  └─ 其他 GET            frontend/dist 静态文件│
└───────┬──────────────────────────┬──────────┘
        │ sqlite3                  │ 可选 HTTPS（读取仓库信息）
        ▼                          ▼
┌──────────────────┐    ┌────────────────────────────┐
│ devboard.db      │    │ GitHub / Gitee / GitLab API │
│ SQLite + WAL     │    └────────────────────────────┘
└──────────────────┘
```

运行时不连接 DevBoard 自己的任何服务器。唯一的出站请求发生在用户为系统填写了项目地址、需要读取公开仓库元数据时。

## 运行形态

### 源码模式

- `backend/server.py` 的上级目录是项目根目录，前端静态文件取自 `frontend/dist`。
- 默认数据目录：`data/`，数据库文件：`data/devboard.db`。
- 可直接执行 `python backend/server.py --port 8765 --open`，或使用 `start.cmd` / `start.ps1`。
- Linux / macOS 也可以使用同一份后端和构建产物；Windows 启动脚本只是便利封装。

### Windows 可执行包

发布包是把 CPython 3.12 运行时、后端代码和 `frontend/dist` 打进一个**文件夹**，再用 PyInstaller 的 onedir 布局生成单个入口 `DevBoard.exe`。解压后的目录结构是：

```text
DevBoard-1.3.0-windows-x64/
  DevBoard.exe
  _internal/                 运行时、Python 标准库、前端资源等
  LICENSE
  README.txt
  THIRD_PARTY_NOTICES.md
```

冻结运行时，`backend/server.py` 通过以下位置区分资源与数据：

| 内容 | 源码模式 | 冻结模式 |
| --- | --- | --- |
| 前端资源 | `<项目根>/frontend/dist` | `<exe>/_internal/frontend/dist`（`sys._MEIPASS`） |
| 代码根 | `backend/` 的上级目录 | `sys._MEIPASS` |
| 默认数据与日志 | `<项目根>/data/` | `%LOCALAPPDATA%\DevBoard\` |
| 数据文件 | `data/devboard.db` | `%LOCALAPPDATA%\DevBoard\devboard.db` |

可用 `DEVBOARD_DATA_DIR` 覆写数据目录，或用 `--db <路径>` 覆写单个数据库文件。`DEVBOARD_DATA_DIR` 在模块导入时读取，`--db` 在启动参数解析后生效；两者都不改变前端资源的位置。

冻结打包脚本不复制 `data/`、`screenshots/`、测试代码或任何开发文件，只包含 `frontend/dist` 与运行时所需的 Python 模块。

**为什么使用 onedir 而不是单文件 self-extracting exe？** onedir 不需要在每次启动时把运行时解压到临时目录，启动更快，也避免某些 Windows 安全策略阻止自解压子进程的问题。对用户来说仍然只需“解压 zip，双击 exe”。该选择不改变数据模型或 API。

### 启动与进程生命周期

- `ThreadingHTTPServer` 默认是一进程多线程；`daemon_threads = True`，主线程运行 `serve_forever()`。
- 服务地址默认为 `127.0.0.1:8765`，只接受本机连接。`--host` 可以修改绑定地址，但公网暴露不在安全模型内。
- 冻结版本默认自动打开浏览器；传入 `--no-open` 可关闭。源码版本需要显式 `--open`。
- 如果目标端口已经有 DevBoard 在运行且允许打开浏览器，新进程不会再次绑定端口，而是打开已有页面后退出。
- 窗口化进程没有控制台时，`ensure_stdio()` 把启动日志写到数据目录的 `server.log`；无法创建日志文件时退回 `os.devnull`。它会把 stdout/stderr 重新配置为 UTF-8（含 `backslashreplace` 错误处理），因此即使管道继承 cp1252 等窄代码页，中文启动消息也不会中断服务。启动失败在 Windows 冻结版本中还会弹出错误对话框；自动化环境可设置 `DEVBOARD_NO_DIALOG=1` 禁止弹窗并依赖 stderr/日志。
- 退出通过页面左下角“退出工具”调用 `POST /api/shutdown`，或按 Ctrl+C 结束进程。关闭浏览器不会停止服务。

## 后端

后端只有一个 `backend/server.py`，主要分为：

- 常量、校验、SQLite 连接与 schema（顶部）。
- 业务函数：系统、需求、完成/重新打开、里程碑、图片、合并/解除合并、历史、导出、示例数据。
- 项目元数据获取与缓存（GitHub、Gitee、GitLab）。
- `DevBoardServer`、`Handler` 和命令行入口。

### 请求处理

1. `do_GET` / `do_POST` / `do_PATCH` / `do_DELETE` 进入 `_handle_api()` 或静态资源处理器。
2. `_dispatch_api()` 根据方法和路径匹配正则路由，每个请求打开一个新的 SQLite 连接。连接设置 `PRAGMA foreign_keys = ON`，并带有 10 秒的 SQLite 超时。
3. 业务函数执行校验和写操作，写入历史/活动后 `commit()`；写操作是一个连接内的事务，失败时异常向上抛出。
4. `ApiError(status, message)` 转成 `{"error": message}`；`sqlite3.IntegrityError` 转为 409；其他异常返回 500 并打日志。
5. JSON 响应使用 `no-store`，避免把可变数据缓存在浏览器里。

数据库初始化由 `init_db()` 完成：开启 WAL、执行 `CREATE TABLE IF NOT EXISTS`、补齐新增列、回填旧活动和历史。`connect()` 不负责建表，因此测试和其他调用必须先经过 `init_db()` 或启动服务。

### 静态资源与安全边界

- 只有非 `/api/` 的 GET 请求交给 `_serve_static()`。
- 请求路径经过 `unquote` 和 `resolve()`，并验证仍位于 `DIST_DIR` 下，阻止目录穿越。
- 没有扩展名的路径会回退到 `index.html`，供 SPA 使用；不存在的静态资源返回 404。
- 带哈希的 `assets/` 资源使用长期不可变缓存；`index.html` 不缓存。
- 服务不设置 CORS 头，也不支持跨域请求；这是浏览器同源模型的一部分。它不是多用户服务器的安全设计，不应直接暴露到网络。
- `/api/images/{id}` 在 `do_GET` 中单独处理，校验图片存在后返回 BLOB 和保存的 MIME，并设置 `X-Content-Type-Options: nosniff`。

### 项目元数据

系统地址会规范化为 `http(s)` URL。目前支持 GitHub、Gitee、GitLab 的公开仓库主页：

- 每个上游的请求超时 7 秒，响应最多读取约 3 MB。
- 成功时保存 `project_meta` 和 `project_meta_checked_at`；失败时只更新检查时间，不覆盖旧的成功结果，前端收到 `fetched: false` 和 `error`。
- 默认缓存 10 分钟；`force: true` 或修改系统地址会强制清空/重新获取。用户点击“刷新”走强制刷新。
- GitHub 可选读取 `DEVBOARD_GITHUB_TOKEN` 或 `GITHUB_TOKEN` 作为 Bearer token，**不会**被序列化或写入数据库。
- 私有仓库或外网不可用时，功能降级为只显示用户填写的地址，不影响需求数据。

## 数据模型

完整字段和取值范围见 [API 参考](API.md)。数据库使用 7 张业务表（另有 SQLite 内部表）：

| 表 | 作用 | 关键关系/约束 |
| --- | --- | --- |
| `systems` | 项目/系统 | `name` 唯一且大小写不敏感；保存项目地址和缓存的元数据 |
| `requirements` | 需求 | `system_id → systems.id ON DELETE CASCADE`；`merged_into_id → requirements.id ON DELETE SET NULL` |
| `activities` | 旧版变更记录 | 需求或系统删除时级联删除；保留用于导出兼容和历史回填 |
| `history_events` | 结构化历史时间线 | 随系统级联删除；`payload` 是 JSON 文本；需求被删除后事件仍保留，参与者标记 `exists: false` |
| `milestones` | 下一步记录 | `requirement_id → requirements.id ON DELETE CASCADE`，按 `created_at, id` 排序 |
| `images` | 图片数据 | 可选 `requirement_id`；需求删除时级联删除；`data` 是 BLOB |
| `meta` | 一次性迁移标记等键值 | `history_backfill_v1` |

时间字段由 `now_iso()` 生成，精度到秒，格式为 UTC 的 `YYYY-MM-DDTHH:MM:SSZ`。排序使用 `created_at` / `id` 作为稳定次序。

### 需求状态

活动状态是 `inbox`（待评估）、`planned`（待处理）、`doing`（进行中）、`review`（待验证）、`paused`（已搁置）。此外还有两个终态：

- `done`（已完成）：只能通过完成接口进入，之后内容只读；`reopen` 恢复到 `pre_complete_status`（非法时回退到 `planned`），并清空完成字段。
- `merged`（已合并）：只能通过合并进入；`merged_into_id` 指向主需求，`pre_merge_status` 记录合并前状态；解除合并会恢复该状态（非法时回退到 `planned`）。

普通更新接口拒绝 `done` 和 `merged`，也不会修改已合并或已完成的需求。看板只展示五个活动状态；完成和已合并需求保留在数据库与列表中。

### 合并和删除

- 合并要求所有选择的需求属于同一系统、彼此未合并且未完成；主需求不能已合并或已完成，且必须在所选集合中。
- 每条来源需求保留原始行，只改变 `status`、`merged_into_id`、`pre_merge_status`，并写入“被合并”活动。历史事件包含主需求和来源需求。
- 合并时会将来源已经拥有的下级合并链重新挂到新主需求，避免出现断开或循环的链。
- 解除合并只处理直接来源，恢复来源状态并写入历史。
- 删除一个主需求时，所有直接合并来源会先自动解除合并并恢复状态，写入对应历史，然后才删除需求；需求下的里程碑、图片和活动随外键级联删除。
- 删除来源需求不会删除其主需求。

### 完成、里程碑和图片

- 完成必须提供非空的完成情况；接口把 `pre_complete_status` 设为当前活动状态，写入 `completed_at`、`completed_by` 和 `completion_note`，状态改为 `done`。
- 已完成或已合并的需求不能增删改里程碑；里程碑正文非空，标题可选。步骤号由同一需求内的 `id` 顺序推导，不单独存储，所以删除中间步骤后剩余步骤会自然重排。
- 图片既可以上传时就绑定需求，也可以先上传为草稿（`requirement_id` 为空），在创建/更新描述、保存完成记录或保存里程碑时通过 Markdown 中的 `/api/images/{id}` 自动认领。
- 图片格式由 data URL 声明、base64 校验和文件头双重校验：PNG、JPEG、GIF、WebP；单张 ≤ 8 MB，单请求体 ≤ 12 MB。文件名只保留基名并移除控制字符和方括号。
- `images` 的 BLOB 不做压缩或去重；JSON 导出会把图片转成 base64 data URL，所以数据库和导出文件会随图片增长。

### 历史模型

`history_events.event_type` 目前包括：`created`、`updated`、`deleted`、`completed`、`reopened`、`milestone`、`merged`、`unmerged`。

- `activities` 是旧版可读操作记录，新写操作在大多数路径上同时写入活动和历史；历史时间线读取的是 `history_events`。
- `list_history()` 把 `payload` 规范成参与者列表（`subject`、`target`、`source`、`former_target` 等角色），并计算 7 位 SHA-1 短指纹：`sha1(id|created_at|type|description|payload)` 的前 7 个十六进制字符。
- 短指纹用于在 UI 中核对同一条事件，**不是**密码学签名，也不用于防篡改证明。
- 旧数据回填由 `meta.history_backfill_v1` 标记保证只执行一次：从 `activities` 生成 `created`/`updated`/里程碑/完成/合并等历史，跳过没有独立历史意义的“被合并”活动。
- 前端的操作类型、颜色和变更解析由 `frontend/src/constants.js` 与 `HistoryTimeline.vue` 负责。`updated` 事件描述采用“字段：旧值 → 新值；字段：旧值 → 新值”的中文格式；如果修改这些文案，必须同步检查历史解析与测试。

## 前端

### 结构

- `frontend/src/App.vue` 是主要状态容器：加载系统、当前系统的需求与历史，管理当前视图、筛选、选中项和弹窗/抽屉开关。
- `components/` 下的组件通过 props 和 emits 与 `App.vue` 交互，大多数只负责展示与局部表单状态。
- `api.js` 封装 fetch、统一 JSON 头和错误消息；组件不直接散落请求逻辑。
- `constants.js` 定义状态、类型、重要级、历史事件颜色/角色标签、日期格式和 Markdown 纯文本摘要。
- 没有 Vue Router、Pinia 或 Vuex：视图是单页内的条件渲染，数据只驻留内存并按要求从后端重新加载。
- Element Plus 提供对话框、抽屉、下拉、表格、复选框等基础组件，主题通过 CSS 变量与 `styles.css` 覆盖。

### 视图与交互

- **看板**：五列活动状态，HTML5 拖拽改状态；卡片显示编号、重要级、类型、合并计数、更新时间和纯文本摘要。
- **列表**：筛选、搜索、状态下拉、查看/删除；可包含已完成和已合并需求，顶部“已完成”数字可直接筛出完成项。
- **重要级**：P0→P3 分组，仅显示未完成且未合并的需求。
- **历史**：紧凑的连续时间线；操作类型大字，优先级/状态/类型变化徽标；支持按事件类型筛选。
- **需求抽屉**：描述用 `MarkdownEditor`；活动需求底部固定“下一步 / 完成需求”操作栏；完成后只读并出现“重新打开”；里程碑在正文下方按步骤排列。
- **合并对话框**：可选择主需求、搜索并勾选来源、填写合并说明。

### Markdown 与图片

- `MarkdownEditor.vue` 提供编辑/预览切换、工具栏、粘贴、拖入和文件选择上传。上传先调用 `/api/images`，成功后把相对图片地址写回 Markdown。
- `MarkdownView.vue` 用 `marked` 把 Markdown 渲染成 HTML，再经 `DOMPurify` 清洗后交给 `v-html`。不要绕过这层清洗，也不要把未清洗的用户文本直接插入 DOM。
- 图片不是外链代理：只渲染保存的相对 `/api/images/{id}` 或用户输入的 Markdown 中的其他 URL；后者仍受浏览器同源/混合内容等常规限制。

### 样式与可访问性

- 全部视觉规则集中在 `frontend/src/styles.css`。设计方向是 **Mineral Workbench**：墨蓝侧栏、矿物灰画布、米白卡片、钴蓝强调色。
- 颜色语义、间距、圆角、阴影、组件规则见 [DESIGN.md](../DESIGN.md)。
- 断点覆盖桌面、平板和手机：窄屏下看板横向滚动、侧栏变顶部条、工具栏与抽屉重新排版。
- 功能文字最小 12px；状态不仅靠颜色表达，还提供文字、圆点和位置；焦点样式使用 `:focus-visible`；支持 `prefers-reduced-motion`。
- 构建时 Element Plus 整包引入，Vite 会给出单个 chunk 超过 500 kB 的提示，这是已知折衷；当前版本不拆包，也不引入按需自动导入。

### 开发服务器

`frontend/vite.config.js` 把 `/api` 代理到 `http://127.0.0.1:8765`（可用 `DEVBOARD_API_TARGET` 覆盖），因此 `pnpm dev` 时前端代码可以热更新，数据仍然来自本地后端。生产构建输出 `frontend/dist/`，由后端直接托管。

## 打包与版本

- `scripts/build-portable.ps1` 读取 `backend/server.py` 的 `APP_VERSION`，校验版本格式和前端构建存在，创建隔离的 PyInstaller 虚拟环境，调用 `scripts/devboard.spec` 构建 onedir 目录，然后压缩为 `release/DevBoard-<版本>-windows-x64.zip`。
- spec 会嵌入 `frontend/dist`、应用图标和 Windows 版本资源，排除 `tkinter`、`unittest`、`pydoc`、`doctest`；不打包 `data/`、测试或仓库外的任何内容。
- ZIP 内包含 `README.txt`、`LICENSE`、`THIRD_PARTY_NOTICES.md`；`SHA256SUMS.txt` 记录 ZIP 的 SHA256。
- 版本号需要在 `backend/server.py` 与 `frontend/package.json` 保持一致；发布流程见 [发布流程](RELEASE.md)，流水线细节见 [CI/CD 规范](CI_CD.md)。

## 扩展指引

增加一个字段或能力时，按以下顺序检查：

1. 在 `SCHEMA` 中为新表或新列提供 `CREATE TABLE IF NOT EXISTS`，并在 `ensure_schema_columns()` 中为旧数据库追加列；不要用破坏性迁移。当前没有降级迁移，迁移前应备份。
2. 在业务函数中做输入校验（`text_value`、`validate_choice`），处理活动/历史事件，并按需更新导出。
3. 在 `_dispatch_api()` 中增加路由；返回结构化 JSON，错误用 `ApiError`。
4. 在 `frontend/src/api.js` 和相应组件中接入；如果是用户可见操作，补历史类型、颜色与文案解析。
5. 增加后端回归测试、API 文档、README/CHANGELOG，并人工验证桌面与窄屏布局。
6. 若涉及新依赖，更新锁文件、`THIRD_PARTY_NOTICES.md`，并说明为何不能只用现有依赖。

## 已知取舍

- 单人本地工具：没有认证、授权、多租户、审计合规或远程访问加固。
- SQLite 单文件：简单、易备份，但不适合多人并发写入；图片以 BLOB 保存会增大数据库和 JSON 导出。
- 无前端单元测试框架；前端目前通过生产构建、后端 API 测试、打包冒烟测试和手工/浏览器验证保障。
- 发布包只构建 Windows x64，且未签名；源码可在其他平台运行。
- 没有自动更新、插件系统、标签、通用附件或 JSON 导入界面。
- 服务用字符串匹配做路由，没有 API 版本前缀；兼容性靠版本号、测试和发布说明约束。
