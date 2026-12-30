# 贡献指南

感谢你愿意改进 DevBoard！无论是缺陷报告、使用反馈、文档修正、翻译建议还是代码贡献，都欢迎。

参与本项目即表示你同意遵守 [行为准则](CODE_OF_CONDUCT.md)。安全漏洞请不要创建公开 Issue，按 [安全策略](SECURITY.md) 私下报告。

## 先了解项目边界

DevBoard 是一个**单人、本地、无登录**的需求管理工具，重点是快速记录、清晰的看板和可追溯的历史。新增功能前，请先确认它符合 [产品说明](PRODUCT.md) 和 [架构说明](docs/ARCHITECTURE.md)：

- 不引入云依赖、账号体系或向第三方上传用户数据的默认行为。
- 不破坏旧数据库、历史事件、合并规则或完成记录。
- 运行时后端只使用 Python 标准库；前端新增依赖需要理由。
- 不提交 `data/`、日志、真实用户数据、令牌或带真实项目名的截图。

较大的功能建议先开一个 Issue 讨论目标、数据模型和界面影响，再投入实现。团队协作、云同步、权限等通常超出当前版本范围，但欢迎说明具体使用场景。

## 报告问题

### 缺陷

使用 [缺陷报告模板](https://github.com/driohcker/devboard/issues/new?template=bug_report.yml)，并提供：

- 版本号、运行方式（Windows 包或源码）和操作系统/浏览器；
- 使用“示例系统”或合成数据的最小复现步骤；
- 期望行为和实际行为；
- 脱敏后的日志、控制台错误或截图。

提交前请搜索现有 Issue，避免重复。**不要在 Issue 中粘贴真实数据库、令牌、本机路径中的用户名或客户项目内容。**

### 功能建议

使用 [功能建议模板](https://github.com/driohcker/devboard/issues/new?template=feature_request.yml)，说明要解决的问题、当前替代做法、建议方案及对 API/数据兼容性的影响。功能建议不是承诺；维护者会结合定位和精力评估。

### 安全问题

不要创建公开 Issue。请通过仓库的 GitHub Security Advisories 私下报告，详见 [SECURITY.md](SECURITY.md)。

## 开发环境

完整步骤见 [开发指南](docs/DEVELOPMENT.md)。最短路径：

```powershell
git clone https://github.com/driohcker/devboard.git
cd devboard

cd frontend
pnpm install --frozen-lockfile
pnpm build
cd ..

python backend/tests/test_api.py -v
python backend/server.py --port 8765 --open
```

需要 Python 3.10+、Node.js 20+、pnpm 11.28.5；CI 使用 Python 3.12 和 Node 24。Windows 打包需要 PowerShell 7（`pwsh`）。后端运行时不需要安装第三方 Python 包。

## 分支与提交

- 从最新 `main` 创建主题分支：`feat/...`、`fix/...`、`docs/...`、`refactor/...`、`test/...`、`chore/...` 等。规则见 [分支管理规范](docs/BRANCHING.md)。
- 一个 PR 只做一个主题；不要混入无关格式化、依赖升级或重命名。
- 提交信息使用 [Conventional Commits](https://www.conventionalcommits.org/)：`type(scope): subject`，说明为什么以及数据/API 影响；破坏性变更使用 `!` 和 `BREAKING CHANGE:` footer。
- 修改状态机、历史事件、合并、完成、数据库迁移或发布流程时，在 PR 中明确说明行为变化和迁移/兼容方式。

## 编码、测试与文档

- 遵循 [开发规范](docs/CODING_STANDARDS.md) 和 [测试规范](docs/TESTING.md)。
- 后端行为变化必须新增/更新 `backend/tests/test_api.py`；前端至少通过 `pnpm build`，涉及界面交互的改动请附上手工验证记录（浏览器、视口、步骤）。
- 涉及打包脚本、spec、依赖或工作流时，请运行 `scripts/build-portable.ps1` 和 `scripts/smoke-package.ps1`。
- 用户可见变化更新 `README.md`、`docs/API.md`（接口变化）和 `CHANGELOG.md`；架构/流程变化更新对应文档。
- 不提交 `frontend/node_modules/`、`frontend/dist/`、`.build/`、`.verify/`、`release/`、`data/`、`*.log`。
- 截图使用“示例系统”和演示用户；遮挡真实项目名、用户名和路径。

## Pull Request 流程

1. 按 [贡献指南](#贡献指南) 创建分支并开发。
2. 填写 [PR 模板](.github/PULL_REQUEST_TEMPLATE.md)：背景、改动、验证命令和结果、截图、数据/安全影响。
3. 推送分支并创建 PR，等待 CI 的 Backend、Frontend 和 Windows package 任务通过。
4. 根据评审意见在同一分支更新；保持提交/PR 描述准确，不要强制推送已评审分支。
5. 合并默认使用 **Squash and merge**；合并后删除工作分支。
6. 维护者按 [发布流程](docs/RELEASE.md) 打标签和发布，贡献者无需手动创建 Release。

评审重点是：功能正确性、数据安全、状态转换、历史完整性、迁移兼容性、安全边界、测试和文档同步。维护者时间有限，但会尽力给出可执行的反馈；不完整的 PR 可能会被标记为 Draft 或请求补充信息。

## 许可与贡献归属

本项目采用 [MIT License](LICENSE)。提交 PR 即表示你同意你的贡献以 MIT 许可授权，并确认你有权提交相关内容。**不需要额外的 CLA 或 DCO 签署**；请不要提交来自其他项目且许可不兼容的代码或素材。

如果你使用 AI 辅助工具生成内容，请自行审阅、测试并对其正确性和许可负责；在 PR 中披露可能影响评审判断的自动化生成部分。

## 文档语言

界面目前只有中文。文档以中文为主；Issue 和 PR 可以用中文或英文提交。新增界面文案使用中文，代码标识和提交类型使用英文。

## 维护与支持

- 发布与兼容性规则：[docs/RELEASE.md](docs/RELEASE.md)
- 安全策略：[SECURITY.md](SECURITY.md)
- 行为准则：[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- 使用与支持说明：[SUPPORT.md](SUPPORT.md)

感谢你的贡献！
