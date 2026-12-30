# 分支管理规范

DevBoard 使用基于主干的 **GitHub Flow**：`main` 始终保持可发布，功能、修复和文档在短生命周期分支上完成，通过 Pull Request 合入 `main`，需要发布时在 `main` 的提交上打语义化版本标签。

## 长期分支

| 分支 | 规则 |
| --- | --- |
| `main` | 唯一长期分支；始终通过 CI，可构建并发布。禁止强推和删除。 |
| `release/x.y.z` | 可选，仅在需要集中稳定版本时短期存在；只接受修复和发布元数据变更，最终合入 `main`。 |
| `hotfix/x.y.z` | 可选，从最近发布标签或 `main` 创建，用于已发布版本的关键修复；后向 `main` 回合。 |

当前是单人维护项目，`main` 上可能由维护者直接推送小改动；多人协作或允许外部贡献后，应要求所有改动通过 PR，并在仓库设置中启用 `main` 保护：至少要求 CI 通过、禁止 force push/删除分支、要求 PR 评审（维护者自己的 PR 也应经过评审或至少保留 CI 门禁）。

## 工作分支命名

所有工作分支从最新 `main` 创建，尽量在 1–3 天内合入；长期分支持续 rebase 或合并 `main`，避免大范围冲突。

| 前缀 | 用途 | 示例 |
| --- | --- | --- |
| `feat/` | 新功能或用户可见能力 | `feat/requirement-tags` |
| `fix/` | 缺陷修复 | `fix/markdown-image-paste` |
| `docs/` | 仅文档 | `docs/api-examples` |
| `refactor/` | 不改变行为的重构 | `refactor/history-parser` |
| `perf/` | 性能优化 | `perf/export-stream` |
| `test/` | 测试补充 | `test/milestone-history` |
| `build/` | 构建、打包脚本 | `build/portable-zip` |
| `ci/` | 工作流与 CI 配置 | `ci/add-release-job` |
| `chore/` | 维护、依赖、非功能杂项 | `chore/update-lockfile` |

命名使用小写字母、数字和连字符；不要包含用户名、日期或“final”“new”等无意义后缀。一个分支只解决一个主题，避免把版本升级、格式化和功能混在一起。

## 标准流程

```powershell
git switch main
git pull --ff-only origin main
git switch -c feat/requirement-tags

# 编辑、构建、测试
python backend/tests/test_api.py -v
cd frontend; pnpm install --frozen-lockfile; pnpm build; cd ..

git add <有意义的文件>
git commit -m "feat(requirements): support custom tags"
git push -u origin feat/requirement-tags
```

然后在 GitHub 创建 PR：

1. 填写变更背景、改动内容、验证方式、截图/录屏（如有）。
2. 确认 CI 的 `Backend`、`Frontend`、`Windows package` 等检查通过。
3. 根据评审意见在**同一分支**继续提交；必要时合并或 rebase `main`，不要强推已有人评审的分支（除非标明并通知评审者）。
4. 合并时默认使用 **Squash and merge**，让 `main` 保持一个 PR 一个清晰的提交；合并后的提交信息由 PR 标题和描述决定。
5. 合并后删除远端工作分支。可以继续使用本地分支并在之后清理。

### 紧急修复

- 生产/已发布版本的严重问题从对应标签创建 `hotfix/x.y.z`；修复、测试后合入 `main`，再发布新的 patch 版本。
- 不要在标签或发布分支上直接做不可追溯的修改；修复必须回到 `main`，标签只打在 `main` 的提交上（或先合入 `release/x.y.z` 再合入 `main`，然后在新 `main` 提交上打标签）。
- 不能修改已发布的版本标签；需要修正时发布新的 patch 版本。

## 提交规范（Conventional Commits）

格式：

```text
<type>(<scope>): <subject>

<body：解释为什么、做了什么、数据或 API 影响>

<footer：BREAKING CHANGE、Fixes #123 等>
```

类型：

| type | 含义 |
| --- | --- |
| `feat` | 新功能 |
| `fix` | 缺陷修复 |
| `docs` | 文档 |
| `style` | 格式、空白、无行为变化的样式调整 |
| `refactor` | 重构，不新增功能、不修复缺陷 |
| `perf` | 性能优化 |
| `test` | 测试 |
| `build` | 构建系统、依赖、打包 |
| `ci` | CI/CD 配置 |
| `chore` | 维护杂项 |
| `revert` | 回滚已有提交 |

- `scope` 可选，推荐 `backend`、`frontend`、`history`、`markdown`、`release`、`docs`、`deps`。
- `subject` 用祈使语气，首字母小写（英文），不超过约 72 个字符；不要以句号结尾。
- 中文描述也可以，但 `type(scope):` 前缀保持英文，例如 `feat(frontend): 增加重要级视图`。
- 破坏性变更在类型后加 `!`（如 `feat(api)!: ...`），并在 footer 用 `BREAKING CHANGE:` 说明迁移方式。
- 关联 Issue 使用 `Closes #123` / `Fixes #123`。
- PR 内可以有多条提交；squash 后应保留最终意图的 type/scope。

## 版本与标签

版本号采用 [Semantic Versioning](https://semver.org/)：`MAJOR.MINOR.PATCH`。

- **MAJOR**：不兼容的对外接口/数据语义、无法自动迁移的数据库变化或需要用户操作的行为变更。
- **MINOR**：向后兼容的新功能。
- **PATCH**：向后兼容的缺陷修复、文档或小改进。
- 预发布可使用 `v1.4.0-rc.1`，但 GitHub Release 默认应将稳定标签作为最新版本。
- 标签格式为 `vX.Y.Z`，必须是**annotated tag**，指向 `main` 上已经通过 CI 的版本提交：

  ```powershell
  git switch main
  git pull --ff-only origin main
  git tag -a v1.3.0 -m "DevBoard v1.3.0"
  git push origin v1.3.0
  ```

- 推送 `v*.*.*` 标签会触发 Release 工作流；不要在未准备好的提交上打标签。
- 标签、CHANGELOG、`docs/releases/vX.Y.Z.md`、`backend/server.py` 的 `APP_VERSION` 和 `frontend/package.json` 的 `version` 必须一致。详见 [发布流程](RELEASE.md)。

### 发布分支策略

默认不创建常驻发布分支；单人维护时直接在 `main` 上打标签最简单。只有在需要冻结功能、同时准备多个补丁时：

1. 从准备发布的状态创建 `release/x.y.z`。
2. 该分支只接受缺陷、文档和发布元数据修复，不再合入新功能。
3. 发布前运行完整测试与打包冒烟；在最终状态（通常合入 `main` 后）打标签。
4. 将 `release/x.y.z` 的修复合回 `main`并删除分支。
5. 之后若发布版本出现严重问题，从标签或 `main` 创建 `hotfix/x.y.z`，发布 patch 后回合。

## 合并策略

- 功能/修复 PR：默认 **Squash merge**，保持 `main` 历史线性、可读、可 bisect。
- 大型重构或需要保留多个独立提交历史的 PR：经维护者同意可以使用 Rebase merge；不推荐在 `main` 上制造无意义的合并提交。
- 禁止直接强推到 `main` 或已发布的标签。
- 合并前必须更新分支并重跑 CI，不要合并长期落后或检查失败的 PR。
- 解决冲突时保留双方意图，重新运行测试；不要为了消除冲突而删除新增功能或安全校验。

## 评审要求

- PR 作者应在描述中说明如何验证，并在需要时提供截图/录屏；涉及数据库迁移时写明备份和回滚/兼容说明。
- 评审至少检查：功能是否正确、数据是否安全、状态机是否被破坏、是否引入个人数据、测试/文档是否同步、是否有不必要的依赖或范围膨胀。
- 安全或数据迁移类改动需要更谨慎的评审；不要通过删除历史校验/测试来“修复”问题。
- 评审讨论结束时，由维护者确认合并；外部分支由维护者执行 squash。

## 清理与安全

- 合并后删除分支和本地引用：`git branch -d <branch>`、`git push origin --delete <branch>`。
- 定期清理陈旧分支和仓库 Releases 中已被取代的临时资产，但不要删除已公开发布的版本标签。
- 不提交：`data/`、`frontend/dist/`、`node_modules/`、`.build/`、`release/`、`.verify/`、日志、真实用户截图、令牌或私钥。
- 如果发现某次提交误包含敏感信息，立即按 [安全策略](../SECURITY.md) 处理；**从最新提交删除不等于从 Git 历史中删除**，必要时应重写历史和轮换凭据。
