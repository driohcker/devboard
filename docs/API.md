# API 参考

DevBoard 的所有业务接口都位于同一个本地 HTTP 服务下，默认地址是 `http://127.0.0.1:8765`。接口没有认证、授权或 API 版本前缀，面向单人本机使用。**不要把这个服务直接暴露到不可信网络。**

- 所有请求和响应使用 UTF-8；请求体是 JSON 对象，响应是 JSON（图片接口返回二进制）。
- 请求体缺省时等价于 `{}`；超过约 12 MB 的请求体返回 413。
- 时间戳是 UTC ISO 8601，格式为 `YYYY-MM-DDTHH:MM:SSZ`，界面按浏览器本地时区显示。
- 资源编号是从 1 开始的整数。接口不分页；列表一次返回全部记录。
- 不认识的 JSON 字段会被忽略。请求 `Content-Type` 不作为业务校验条件。
- 错误统一为 `{"error": "中文错误信息"}`，HTTP 状态码含义见下文。
- `/api/*` 只接受文档列出的方法；方法不匹配或路径不存在时返回 404。服务不提供 CORS 或 OPTIONS 预检。

## 错误状态

| 状态 | 含义 |
| --- | --- |
| 400 | 缺少参数、文本为空/过长、枚举值非法、无效 JSON、不合法的状态转换（例如未完成就重新打开） |
| 404 | 系统、需求、里程碑、图片不存在，或接口不存在 |
| 409 | 同名系统、重复/非法合并、已合并或已完成状态的写操作冲突、数据库约束冲突 |
| 413 | 请求体超过 12 MB 或单张图片超过 8 MB |
| 500 | 未预期异常；错误细节写入启动日志，响应只给出通用消息 |

`POST /api/requirements`、`POST /api/images`、`POST /api/systems`、`POST /api/demo` 以及新增里程碑成功时返回 201；其余成功响应通常是 200。

## 公共对象

### SystemSummary（系统）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 系统编号 |
| `name` | string | 系统名称，唯一且不区分大小写 |
| `description` | string | 系统描述 |
| `project_url` | string | 规范化的项目地址，可为空 |
| `project_meta` | object | 最近一次成功获取的仓库信息；从未获取时为 `{}` |
| `project_meta_checked_at` | string/null | 最近一次尝试获取的时间 |
| `created_at`, `updated_at` | string | 创建/更新时间 |
| `total_count` | integer | 全部需求数（含完成和已合并） |
| `open_count` | integer | 未完成且未合并的需求数 |
| `doing_count` | integer | 状态为进行中的需求数 |
| `done_count` | integer | 状态为已完成的需求数 |

`project_meta` 成功获取后通常包含：`provider`、`provider_label`、`full_name`、`description`、`default_branch`、`language`、`stars`、`forks`、`open_issues`、`latest_update`、`fetched_at`。不同平台可能缺少某些统计值（`null` 或 `""`）。失败获取不会覆盖已有值。

### Requirement（需求列表行）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 需求编号 |
| `system_id` | integer | 所属系统 |
| `title` | string | 标题 |
| `description` | string | Markdown 描述 |
| `type` | string | `feature` / `bug` / `improvement` / `research` / `testing` / `deployment` / `security` / `docs` / `other` |
| `priority` | string | `P0` / `P1` / `P2` / `P3` |
| `status` | string | `inbox` / `planned` / `doing` / `review` / `paused` / `done` / `merged` |
| `merged_into_id` | integer/null | 合并目标；非 `merged` 时通常为 `null` |
| `pre_merge_status` | string/null | 合并前的活动状态，用于解除合并 |
| `pre_complete_status` | string/null | 完成前的活动状态，用于重新打开 |
| `completed_at` | string/null | 完成时间 |
| `completion_note` | string | 完成情况（Markdown） |
| `completed_by` | string | 完成人 |
| `created_at`, `updated_at` | string | 时间戳 |
| `merged_source_count` | integer | 直接合并到本需求的来源数量 |
| `milestone_count` | integer | 下一步记录数量 |
| `merged_into_title`, `merged_into_status` | string/null | 合并目标标题与状态 |

`GET /api/requirements/{id}` 和所有修改需求/里程碑的接口返回 **RequirementDetail**：在列表行字段之外增加：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `merged_sources` | Requirement[] | 直接合并到本需求的来源行 |
| `activities` | object[] | 旧版活动记录：`id`、`action`、`detail`、`created_at`，按时间倒序 |
| `milestones` | Milestone[] | 下一步记录，按创建顺序（`created_at, id`）正序 |

### Milestone（下一步 / 里程碑）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 里程碑编号 |
| `requirement_id` | integer | 所属需求 |
| `title` | string | 可选标题 |
| `content` | string | Markdown 正文，不能为空 |
| `actor` | string | 记录人 |
| `created_at`, `updated_at` | string | 创建/更新时间（未编辑时相同） |

步骤号不在字段里：它由同一需求中的 `id` 顺序计算，供 UI 显示“第 N 步”和历史描述使用。

### HistoryEvent（历史事件）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 事件编号 |
| `type` | string | `created` / `updated` / `deleted` / `completed` / `reopened` / `milestone` / `merged` / `unmerged` |
| `hash` | string | 7 位 SHA-1 短指纹，仅便于核对，不是签名 |
| `actor` | string | 操作人（`DEVBOARD_ACTOR` 或系统用户） |
| `description` | string | 可读描述；更新事件使用“字段：旧值 → 新值；……”格式 |
| `created_at` | string | 时间 |
| `participants` | object[] | 相关需求：`id`、`title`、`role`、`exists` |

`role` 可为 `subject`（被操作需求）、`target`（合并主需求）、`source`（合并来源）或 `former_target`（解除合并前的主需求）。需求删除后，保留的历史事件中参与者 `exists` 为 `false`。`GET /api/systems/{id}/history` 不返回原始 `payload`；`GET /api/export` 返回原始事件行。

### 图片上传响应

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 图片编号 |
| `requirement_id` | integer/null | 绑定需求；草稿图片可为 `null` |
| `filename` | string | 清理后的安全文件名 |
| `mime_type` | string | `image/png` / `image/jpeg` / `image/gif` / `image/webp` |
| `byte_size` | integer | 字节数，不超过 8 MB |
| `url` | string | 相对地址 `/api/images/{id}` |

## 系统

### `GET /api/health`

无需请求体。返回：

```json
{"ok": true, "app": "DevBoard", "version": "1.3.0"}
```

### `GET /api/systems`

返回全部 SystemSummary，按创建时间、编号升序。

### `POST /api/systems`

```json
{"name": "示例项目", "description": "可选描述", "project_url": "https://github.com/example/demo"}
```

- `name`：必填，去首尾空白后 1–60 字符；同名（不区分大小写）返回 409。
- `description`：可选，最多 2000 字符。
- `project_url`：可选，最多 600 字符；缺少协议时补 `https://`；只接受 `http` / `https` 且有主机名。现在不会自动获取元数据，可随后调用刷新接口。
- 成功返回 201 + SystemSummary（统计数为 0）。

### `GET /api/systems/{id}`

返回 SystemSummary；不存在返回 404。

### `PATCH /api/systems/{id}`

接受 `name`、`description`、`project_url` 的任意子集，未提供的字段保持原值。修改 `project_url` 会清空 `project_meta` 和 `project_meta_checked_at`，下一次读取/刷新会重新获取。返回更新后的 SystemSummary。

### `DELETE /api/systems/{id}`

删除系统，并级联删除其需求、活动、历史、里程碑和图片。返回 `{"ok": true}`。此操作不可恢复，删除前请在界面中确认或先导出备份。

### `GET /api/systems/{id}/requirements`

返回该系统的全部 Requirement 列表，包含已完成和已合并需求。排序是固定的看板顺序：进行中 → 待评估 → 待处理 → 待验证 → 已完成 → 已搁置 → 其他状态，再按更新时间和编号倒序。

### `GET /api/systems/{id}/history`

返回该系统的 HistoryEvent 列表，新的在前（`created_at DESC, id DESC`）。历史为空时返回 `[]`。时间线可能为已删除的需求保留事件（参与者 `exists: false`）。

### `POST /api/systems/{id}/refresh-project`

```json
{"force": true}
```

- 没有项目地址时返回 200：`{"system": {...}, "fetched": false, "error": "未设置项目地址"}`。
- 成功获取后更新缓存，返回 `fetched: true`、`error: null`。
- 非强制调用在 10 分钟缓存期内直接返回现有数据（`fetched: false`、`error: null`）。
- 网络错误、404、权限错误或不支持的网站在 200 响应中通过 `error` 说明，不修改已有 `project_meta`，但更新检查时间。
- 对每个上游最多等待约 7 秒，读取最多约 3 MB。

## 需求

### `POST /api/requirements`

```json
{
  "system_id": 1,
  "title": "给列表增加筛选",
  "description": "支持 **状态** 筛选。",
  "type": "feature",
  "priority": "P2",
  "status": "inbox"
}
```

- `system_id` 必填且存在。
- `title` 必填，1–200 字符。
- `description` 可选，最多 20000 字符。
- `type` 默认 `feature`，`priority` 默认 `P2`，`status` 默认 `inbox`；只接受公共对象表中列出的活动状态，不能直接创建为 `done` 或 `merged`。
- 描述中的图片地址会在保存时认领未绑定需求的图片。
- 成功返回 201 + RequirementDetail，并写入 `created` 历史。

### `GET /api/requirements/{id}`

返回 RequirementDetail（含里程碑、活动、合并来源）。不存在返回 404。

### `PATCH /api/requirements/{id}`

部分更新，可提供 `title`、`description`、`type`、`priority`、`status`、`system_id`。所有校验在写入前完成；没有任何字段变化时直接返回当前详情，不产生历史。

- 已合并（`merged_into_id` 非空）或已完成（`status = done`）的需求返回 409，必须先解除合并/重新打开。
- `status` 只能是五个活动状态；在普通更新中传 `done` 返回 400，传 `merged` 也会被拒绝。完成和合并必须使用专用接口。
- `system_id` 只允许与当前值相同；跨系统移动返回 400。请到目标系统重新创建。
- `title` 必须非空；`description` 最多 20000 字符。
- 变化会写成一条 `updated` 历史，描述按 `；` 拼接字段变化，例如 `重要级：高 → 紧急；状态：进行中 → 待验证`。
- 成功返回更新后的 RequirementDetail。

### `DELETE /api/requirements/{id}`

删除需求。若它是其他需求的主需求，会先把直接来源解除合并、恢复原状态并写入历史；它自己的里程碑、图片和活动级联删除；已写入的历史事件保留。返回 `{"ok": true}`。

### `POST /api/requirements/merge`

```json
{"ids": [12, 13, 14], "target_id": 12, "note": "重复需求，保留主需求"}
```

- `ids` 是去重后的需求编号数组，至少两条；`target_id` 必须在数组中。
- 所有需求必须存在、属于同一系统，且均不能已合并。主需求不能已完成；来源需求不能已完成。
- 失败返回 400 或 409，不写入任何变更。
- 成功时来源状态变为 `merged`、`merged_into_id` 指向主需求、保存 `pre_merge_status`；返回主需求的 RequirementDetail，并写入 `merged` 历史。来源原有的下级合并链会转移到新主需求。

### `POST /api/requirements/{id}/unmerge`

需求必须处于已合并状态。清空合并目标，恢复到 `pre_merge_status`（不合法时回退为 `planned`），写 `unmerged` 历史，返回该需求的 RequirementDetail。未合并需求返回 400。

### `POST /api/requirements/{id}/complete`

```json
{"note": "## 完成情况\n\n已验证并通过。\n\n![截图](/api/images/12)"}
```

- `note` 必填，去首尾空白后不能为空，最多 50000 字符。
- 已合并需求返回 409；已完成需求再次完成返回 409。
- 将当前活动状态保存为 `pre_complete_status`，设置 `completed_at`、`completed_by`、`completion_note`，状态改为 `done`；写入 `completed` 历史并认领 note 中引用的草稿图片。
- 已合并需求的合并目标不会自动改变；完成前请先解除合并。
- 返回 RequirementDetail。

### `POST /api/requirements/{id}/reopen`

仅对已完成需求有效。恢复 `pre_complete_status`（不合法时回退 `planned`），清空四个完成相关字段，写入 `reopened` 历史，返回 RequirementDetail。完成历史不会被删除。未完成需求返回 400。

## 下一步 / 里程碑

### `POST /api/requirements/{id}/milestones`

```json
{"title": "复现路径已确认", "content": "- 列表 → 搜索 → 刷新"}
```

- 需求必须存在、未合并、未完成，且处于活动状态，否则返回 409。
- `title` 可选，最多 200 字符；`content` 必填，最多 50000 字符。
- 创建后返回 201 + 父需求的 RequirementDetail，写 `milestone` 历史（新增下一步）。
- 数量没有硬限制；步骤号按父需求内 `id` 顺序显示。

### `PATCH /api/milestones/{id}`

接受 `title`、`content` 的任意子集；`content` 更新后不能为空。父需求必须处于可写状态。无变化时直接返回父需求详情；有变化时写 `milestone` 历史（编辑下一步）并返回父需求详情。

### `DELETE /api/milestones/{id}`

删除一个里程碑，写 `milestone` 历史（删除下一步），返回父需求详情。父需求已完成或已合并时返回 409。

## 图片

### `POST /api/images`

```json
{
  "requirement_id": 12,
  "filename": "screen.png",
  "data_url": "data:image/png;base64,iVBORw0KGgo..."
}
```

- `requirement_id` 可选；提供时必须存在。草稿图片可以不带需求，之后由描述/完成情况/里程碑正文中的 `/api/images/{id}` 认领。
- `filename` 可选；只保留最后一个路径段，移除控制字符和方括号，最长 200 字符。
- `data_url` 必须是 `data:image/<mime>;base64,<数据>`；支持 PNG、JPEG、GIF、WebP。MIME 会与文件头魔数比对，不匹配返回 400。
- 单张解码后不超过 8 MB（超过返回 413）；整个请求体不超过约 12 MB。
- 成功返回 201 + 图片上传响应。图片会立即写入 SQLite。

### `GET /api/images/{id}`

成功返回 200、对应 `Content-Type` 的二进制内容和长期不可变缓存头；不存在返回 404 + JSON 错误。该接口只按编号读取，没有按需求归属的访问控制——这是单用户本地工具的前提，不应把它当作多租户文件服务。

## 导出、示例与退出

### `GET /api/export`

返回一个完整 JSON 备份对象：

| 字段 | 说明 |
| --- | --- |
| `app`, `version` | 应用名与 `APP_VERSION` |
| `exported_at` | 导出时间（UTC） |
| `systems` | 系统行，`project_meta` 解析为对象 |
| `requirements` | 需求行（原始列） |
| `activities` | 旧版活动行 |
| `history_events` | 历史行，`payload` 为原始 JSON 字符串 |
| `milestones` | 里程碑行 |
| `images` | 图片元数据 + `data_url`（base64 data URL），不包含原始 BLOB 字段 |

导出没有对应的导入 API；备份文件包含完整图片，请妥善保管。

### `POST /api/demo`

创建名为“示例系统”的演示数据和配套历史。系统中包含 7 条需求，其中 1 条已完成、1 对已合并；不会包含任何真实用户数据。若示例系统已存在，返回 409。成功返回 201 + SystemSummary。

### `POST /api/shutdown`

返回 `{"ok": true}` 后在一个后台线程中关闭 HTTP 服务器。响应发出后连接可能很快断开，不能依赖后续请求。该接口没有确认参数；任何能访问本地端口的人都可以停止服务，这也符合单人本机模型。

## 快速调用示例

PowerShell 7（本地请求绕开系统代理）：

```powershell
curl.exe --noproxy "*" -s http://127.0.0.1:8765/api/health
curl.exe --noproxy "*" -s -X POST http://127.0.0.1:8765/api/systems `
  -H "Content-Type: application/json" `
  -d '{"name":"我的项目","description":"本地示例"}'
```

前端实际使用的调用封装见 `frontend/src/api.js`；接口回归用例见 `backend/tests/test_api.py`。
