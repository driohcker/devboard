# Changelog

本项目的显著变更记录在此。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [Semantic Versioning](https://semver.org/)。

## [Unreleased]

### 计划中

- 暂无。欢迎通过 Issue 讨论符合项目定位的改进。

## [1.3.0] - 2026-12-30

首个公开开源版本。此前 1.1.0 / 1.2.0 是内部迭代，没有公开 Release。

### Added

- 完成需求与重新打开：独立的完成动作、必填完成情况（Markdown/图片）、完成记录、只读详情、完成前状态恢复，以及从顶部“已完成”统计进入列表。
- 下一步 / 里程碑：无限追加、编辑、删除；支持可选标题、Markdown 和图片；写入历史时间线。
- Markdown 编辑器与安全预览：描述、完成情况和里程碑共用编辑/预览；支持格式工具栏、图片上传、粘贴和拖入；`marked` + `DOMPurify` 渲染。
- 图片存储：图片以 BLOB 保存在本机 SQLite，支持 PNG/JPEG/GIF/WebP、单张 8 MB 上限、服务端 MIME/魔数校验；JSON 导出包含 base64 图片。
- 重要级视图：按 P0 → P3 分组，只显示未完成且未合并的需求；卡片、列表与详情使用更醒目的实心重要级徽标。
- 开源工程：MIT License、README、架构/API/开发/测试/贡献/分支/CI/CD/发布文档、Issue 与 PR 模板、行为准则、安全策略、第三方许可和 Dependabot。
- CI/CD：GitHub Actions CI（后端跨平台测试、前端构建、Windows 打包与冒烟测试）及标签触发的 Release 工作流。
- Windows 发布：`DevBoard-<版本>-windows-x64.zip`（onedir exe + 运行时）、`SHA256SUMS.txt`、版本资源、可复现构建脚本和打包冒烟脚本。

### Changed

- 看板改为五个活动状态列；已完成不再作为可拖拽状态，改由完成动作进入完成列表。
- 提交时间线重构：操作类型改为大号彩色文字，重要级/状态/类型变化解析为高亮前后徽标，事件行高度随内容自适应，移除统一高度的大卡片。
- 界面文案统一为“重要级”，覆盖看板、列表、详情、筛选与重要级视图。
- 源码启动脚本不再依赖特定运行环境，自动探测 Python 3；`start.ps1` 支持 `-Port`、`-NoOpen`、`-Foreground`。
- 服务端支持 PyInstaller 冻结运行，区分资源目录与可写数据目录；完成窗口化构建的错误提示与日志。

### Fixed

- 已完成需求的详情中，状态字段改为“完成前状态”，避免与头部“已完成”徽标混淆。
- 修正高对比度文本问题，保留 Element Plus 自带复选框缓动作为已知的非阻断建议。
- 普通需求更新接口不再接受 `done`，必须通过完成动作进入终态；合并/完成状态下的写操作继续被服务端拒绝。

### Security

- 图片上传校验 base64、MIME 与文件头，限制 8 MB；请求体限制约 12 MB。
- 服务保持仅监听 `127.0.0.1`、无 CORS/跨域支持的本地模型；文档明确不得直接暴露到不可信网络。
- 发布工作流仅由版本标签触发，使用最小 GitHub Actions 权限；不依赖仓库 Secrets 中的人工令牌。
- 仓库不包含真实用户数据库、备份、日志或含真实项目信息的截图。

## [1.2.0] - 2026-12-30

内部迭代，未公开发布。

### Added

- 系统项目地址以及 GitHub / Gitee / GitLab 公开仓库信息获取、缓存与强制刷新。
- 可追溯的提交时间线、按事件类型筛选、操作人与短指纹、合并主需求/来源需求的角色展示。
- 合并与解除合并流程；合并后的来源保留，并可在列表中查看和解除。
- 示例数据与 JSON 导出。

### Changed

- 界面改用 Mineral Workbench 视觉系统：墨蓝侧栏、矿物灰画布、米白卡片、钴蓝强调；响应式覆盖平板和手机。
- 历史视图由普通卡片列表改为带纵向时间线的记录视图。

## [1.1.0] - 2026-12-29

内部迭代，未公开发布。

### Added

- 初版单机需求管理工具：系统分组、看板与列表、需求类型、重要级、状态流转、搜索筛选。
- Python 标准库 + SQLite 后端、Vue 3 + Element Plus + Vite 前端；Windows 启动脚本。
- 本地 JSON 备份与示例数据入口。

[Unreleased]: https://github.com/driohcker/devboard/compare/v1.3.0...main
[1.3.0]: https://github.com/driohcker/devboard/releases/tag/v1.3.0
