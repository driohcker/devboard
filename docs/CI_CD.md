# CI/CD 规范

DevBoard 是本地桌面/本机服务，没有服务器部署环节。这里的 CD 指：标签触发的可复现构建、验证和 GitHub Release 发布。工作流定义在：

- [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)
- [`.github/workflows/release.yml`](../.github/workflows/release.yml)

两者都调用仓库中的同一份脚本（`scripts/build-portable.ps1`、`scripts/smoke-package.ps1`），避免 CI 与本地构建行为不一致。

## CI 工作流

### 触发条件

- 推送到 `main`。
- 任意 Pull Request。
- 手动 `workflow_dispatch`。

同一分支的并发运行会取消旧运行（`cancel-in-progress: true`），避免浪费 runner；PR 上只读取仓库内容（`permissions: contents: read`），不接触发布凭据。

### 任务

| Job | 运行环境 | 做什么 |
| --- | --- | --- |
| `backend` | 矩阵：`ubuntu-latest` / `windows-latest`，Python 3.12 | 运行 `python backend/tests/test_api.py -v`；矩阵 `fail-fast: false`，一个平台失败仍会完成另一个平台的测试 |
| `frontend` | `ubuntu-latest`，Node 24，pnpm 11.28.5 | `pnpm install --frozen-lockfile` 后执行 `pnpm build` |
| `package` | `windows-latest`，依赖前两个任务成功 | 重新构建前端，调用 `scripts/build-portable.ps1`，用 `scripts/smoke-package.ps1` 启动 exe 做真实冒烟测试，上传 ZIP 与 `SHA256SUMS.txt` 作为短期构建产物（保留 7 天） |

### 缓存与工具版本

- pnpm 通过 `pnpm/action-setup@v6` 安装，版本固定为 `11.28.5`，与 `frontend/package.json` 的 `packageManager` 一致。
- Node.js 固定为 24；Python 固定为 3.12。
- `actions/setup-node` 缓存 pnpm store，缓存键由 `frontend/pnpm-lock.yaml` 决定。**锁文件必须提交**；更新依赖时要提交锁文件改动。
- 前端安装始终使用 `--frozen-lockfile`，锁文件与 `package.json` 不一致时 CI 直接失败。
- PyInstaller 固定为 `6.22.3`，由构建脚本安装到 `.build/pyinstaller-venv`。它不属于后端运行时依赖。

### 构建产物

- CI 的 `package` 任务上传 `devboard-windows-x64` artifact，包含：
  - `DevBoard-<版本>-windows-x64.zip`
  - `SHA256SUMS.txt`
- Artifact 仅用于调试和审阅，保留 7 天；**对外发布的唯一渠道是 GitHub Release**。
- Release 中的源码 zip/tar.gz 由 GitHub 自动生成；我们自己不重复上传源码归档。

### 失败处理

1. 打开失败任务的日志，区分“代码/测试失败”和“runner/网络基础设施失败”。
2. 本地复现：

   ```powershell
   python backend/tests/test_api.py -v
   cd frontend; pnpm install --frozen-lockfile; pnpm build; cd ..
   pwsh -File scripts/build-portable.ps1
   pwsh -File scripts/smoke-package.ps1 -ExecutablePath <产物exe> -DataDir .build\smoke-data
   ```

3. 修复后重新推送/更新 PR。测试失败不能通过跳过检查或删除测试来绕过；如确属环境问题，在 PR 中说明并重新运行。
4. 对已修复的基础设施失败，可以在 GitHub Actions 页面点击 “Re-run failed jobs”；不要为一次失败反复创建空提交。

## Release 工作流

### 触发条件与权限

- 仅由推送 `v*.*.*` 标签触发；不对 PR 或分支运行，避免未审核代码获取写入权限。
- 工作流权限为 `contents: write`，使用 GitHub 自动提供的 `GITHUB_TOKEN` 发布 Release；不需要、也不应在仓库 Secrets 中保存个人访问令牌。
- 同一标签的并发运行不取消，避免半发布状态。

### 发布前校验

工作流会先检查：

- 标签去掉前缀 `v` 后与 `backend/server.py` 的 `APP_VERSION`、`frontend/package.json` 的 `version` 完全一致；
- `docs/releases/<tag>.md` 存在，作为 Release 正文；
- 前端依赖按锁文件安装、API 回归测试通过、前端构建成功、Windows 打包与冒烟测试通过。

任何一步失败都不会发布 Release。

### 发布步骤

1. 检出标签提交。
2. `pnpm install --frozen-lockfile` → `pnpm build`。
3. `python backend/tests/test_api.py -v`。
4. `scripts/build-portable.ps1` 生成并压缩便携包、生成 SHA256。
5. `scripts/smoke-package.ps1` 启动打包后的 exe，验证健康检查、静态资源、API 写入与导出。
6. `softprops/action-gh-release@v3` 创建或更新该标签对应的 Release：
   - 标题：`DevBoard <tag>`；
   - 正文：`docs/releases/<tag>.md`；
   - 资产：`DevBoard-<版本>-windows-x64.zip`、`SHA256SUMS.txt`；
   - `fail_on_unmatched_files: true`（预期的资产缺失时失败）；
   - 稳定标签作为 latest；带连字符的预发布标签（如 `v1.4.0-rc.1`）标记为 prerelease 且不抢占 latest。

> 预发布标签同样需要对应的 `docs/releases/<tag>.md` 和版本元数据；当前项目只计划发布稳定版本，预发布仅作为未来扩展约定。

### 预发布与回滚

- 已发布的标签不得移动或覆盖；要修复发布内容只能发布新的 patch 版本，再让 Release 工作流创建新 Release。
- GitHub Release 创建后如发现附件错误，可以在不删除标签的前提下重新运行 Release 工作流；`softprops/action-gh-release` 会更新已有 Release 并覆盖同名附件（仅限维护者操作）。
- 如工作流在创建 Release 后失败，检查是否已有半成品 Release，不要直接删除标签；按 [发布流程](RELEASE.md) 处理。

## 本地等价与脚本

| CI 步骤 | 本地等价 |
| --- | --- |
| 后端测试 | `python backend/tests/test_api.py -v` |
| 前端安装/构建 | `cd frontend; pnpm install --frozen-lockfile; pnpm build` |
| Windows 打包 | `pwsh -File scripts/build-portable.ps1` |
| 打包后冒烟 | `pwsh -File scripts/smoke-package.ps1 -ExecutablePath <exe> -DataDir .build\smoke-data` |
| 版本/标签校验 | 见 [发布流程](RELEASE.md) 的检查清单 |

本地脚本不会自动启动 GitHub Release、上传资产或修改标签；它们用于构建和验证。发布 Actions 是发布环节的唯一自动化入口；维护者也可以按发布流程中的“人工兜底”步骤，用 GitHub API/UI 上传同一份本地验证过的产物。

## 安全与供应链

- 工作流不使用 `pull_request_target`，不向不可信 PR 暴露写权限或仓库 Secrets。
- Release 只从受保护标签触发；标签权限由仓库 write 权限控制。建议在分支保护中限制 `main` 的推送和标签创建。
- Actions 固定到主版本标签（如 `actions/checkout@v7`、`actions/setup-node@v7`、`pnpm/action-setup@v6`、`softprops/action-gh-release@v3`），由 Dependabot 跟踪更新。对更高安全要求的场景，应由维护者评估改为按 commit SHA 固定。
- 不打印 `GITHUB_TOKEN`、PyPI token 或环境变量；当前工作流不接收外部输入来拼接 shell 命令，版本值来自受控标签和仓库文件。
- `.github/dependabot.yml` 每周检查 frontend 的 npm 依赖和 GitHub Actions。Dependabot PR 必须通过完整 CI，且依赖变更需要更新锁文件和（如适用）`THIRD_PARTY_NOTICES.md`。
- Release 资产未签名；SHA256 只能帮助核对完整性，不能替代代码签名。签名/公证不在当前流水线范围内，若要加入需单独设计密钥保管和验证流程。

## 不需要的设置

- 不需要部署服务器、数据库服务、容器或环境 Secrets。
- 不需要外部包发布（npm/PyPI）；前端包是私有应用，后端不是 Python 包。
- 不需要 Discord/Slack 通知；状态以 GitHub Actions 和 Release 页面为准。
