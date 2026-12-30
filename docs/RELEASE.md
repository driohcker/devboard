# 发布流程

本文是维护者发布 DevBoard 新版本的操作清单。日常分支与提交规则见 [分支管理规范](BRANCHING.md)，流水线任务和权限见 [CI/CD 规范](CI_CD.md)。

## 版本规则

- 使用 `MAJOR.MINOR.PATCH` 语义化版本；标签为 `vX.Y.Z`（annotated tag）。
- **MAJOR**：不兼容的 API/数据语义、需要人工迁移的数据结构或破坏性行为变化。
- **MINOR**：向后兼容的新功能；**PATCH**：向后兼容的修复、文档和小改进。
- 预发布标签格式 `vX.Y.Z-rc.N`；需要同时提供 `docs/releases/vX.Y.Z-rc.N.md` 和对应的版本元数据。当前正式计划只包含稳定发布。
- 标签发布后不可移动、不可复用。错误只能通过新的 patch 版本修正。

发布前必须一致的四处版本：

1. `backend/server.py` 的 `APP_VERSION`
2. `frontend/package.json` 的 `version`
3. `CHANGELOG.md` 中的版本标题与日期
4. Git 标签 `vX.Y.Z` 与 `docs/releases/vX.Y.Z.md`（带 `v`）

`frontend/package.json` 的 `packageManager` 写入 pnpm 版本，升级 pnpm 时与 CI 的 `pnpm/action-setup` 版本、开发文档和 README 同步。

## 发布前检查

- [ ] `main` 工作区干净，已同步远端，最新 CI 全部通过。
- [ ] 后端接口测试、前端构建、打包和打包冒烟测试在本地通过。
- [ ] 如数据库 schema/迁移有变化：旧数据库副本升级验证通过，迁移可重复执行；发布说明中说明备份/兼容方式。
- [ ] 如依赖或 Python 运行时版本有变化：重新生成/更新 `THIRD_PARTY_NOTICES.md` 和 `docs/ARCHITECTURE.md` 中的版本描述（如适用）。
- [ ] 新接口/字段已更新 [API 参考](API.md)；架构、开发、测试、分支或 CI 流程变化已更新对应文档。
- [ ] 公开文件扫描：不包含 `data/`、备份、日志、令牌、真实用户名/项目名、本机绝对路径或旧的真实截图。
- [ ] 截图全部来自“示例系统”和演示用户，读取 `screenshots/` 即可确认可用。

## 版本号与变更记录

以发布 `1.3.0` 为例：

1. 修改 `backend/server.py`：

   ```python
   APP_VERSION = "1.3.0"
   ```

2. 修改 `frontend/package.json` 的 `"version": "1.3.0"`。`pnpm-lock.yaml` 不需要为根版本单独改。
3. 更新 `CHANGELOG.md`：新增 `## [1.3.0] - YYYY-MM-DD`，按 Added / Changed / Fixed / Security 分类。不要把未发布的内部讨论写进公开 changelog。
4. 新建 `docs/releases/v1.3.0.md`，作为 GitHub Release 正文。可参考下面的模板。
5. 提交并走 PR/主分支流程，等待 CI 通过：

   ```powershell
   git switch main
   git pull --ff-only origin main
   git add backend/server.py frontend/package.json CHANGELOG.md docs/releases/v1.3.0.md
   git commit -m "chore(release): prepare v1.3.0"
   git push
   ```

## 本地预检

```powershell
python backend/tests/test_api.py -v

cd frontend
pnpm install --frozen-lockfile
pnpm build
cd ..

pwsh -File scripts/build-portable.ps1

pwsh -File scripts/smoke-package.ps1 `
  -ExecutablePath release\DevBoard-1.3.0-windows-x64\DevBoard.exe `
  -DataDir .build\smoke-data
```

然后检查：

- `release/DevBoard-1.3.0-windows-x64.zip` 可以正常解压，内含 `DevBoard.exe`、`_internal/`、`LICENSE`、`README.txt`、`THIRD_PARTY_NOTICES.md`。
- `Get-FileHash release\DevBoard-1.3.0-windows-x64.zip -Algorithm SHA256` 与 `release/SHA256SUMS.txt` 一致。
- 在独立数据目录或干净机器上手工启动 exe，确认真实界面、导出和退出；不要用真实数据库做首轮验证。

## 打标签与触发发布

确认 `main` 上已有版本提交并通过 CI：

```powershell
git switch main
git pull --ff-only origin main
git status
git log -1 --oneline

git tag -a v1.3.0 -m "DevBoard v1.3.0"
git push origin v1.3.0
```

推送标签会触发 [Release 工作流](../.github/workflows/release.yml)。不要向 `main` 推送不带标签的“发布提交”后就让发布悬空；标签必须指向已包含在 `main` 历史中的提交。

## 监控与验收

1. 打开 GitHub → Actions → Release，确认标签版本、笔记文件检查通过，后端测试、前端构建、Windows 打包和冒烟测试全部通过。
2. 打开 Release 页面，确认：
   - 标题为 `DevBoard v1.3.0`；
   - 正文与 `docs/releases/v1.3.0.md` 一致；
   - Assets 包含 `DevBoard-1.3.0-windows-x64.zip` 和 `SHA256SUMS.txt`；
   - Source code (zip/tar.gz) 由 GitHub 自动生成；
   - 稳定版本标记为 Latest（预发布不会抢占 Latest）。
3. 从 Release 下载 ZIP，校验 SHA256，解压并启动，在干净的用户数据目录验证可创建/完成需求、上传图片、导出和退出。
4. 复核发布说明中的数据位置、升级说明和未签名提示是否准确。
5. 如果发布工作流失败但 Release 尚未创建：修复问题后重新运行失败任务，或按人工兜底步骤上传本地构建并验证的同一份产物。**不要删除或移动已推送的标签。**

## Release 正文模板

```markdown
# DevBoard vX.Y.Z

一句话摘要。

## 亮点 / 修复
- ...

## 下载

- Windows x64：`DevBoard-X.Y.Z-windows-x64.zip`
- 校验：`SHA256SUMS.txt`
- 源码：本 Release 的 Source code 归档

## 运行

1. 解压整个文件夹后双击 `DevBoard.exe`。
2. 浏览器打开 http://127.0.0.1:8765/。
3. 数据默认在 `%LOCALAPPDATA%\DevBoard\devboard.db`，可用 `--db` 指定。
4. 退出使用页面左下角“退出工具”。

## 数据与升级
- ...

## 已知说明
- 可执行文件未签名；如遇 SmartScreen，请先核对 SHA256。
- 当前是单人、本机、无登录工具；不要暴露到不可信网络。
```

## 人工兜底

如果 GitHub Actions 不可用或发布工作流在创建 Release 前失败，而本地已经按上面的验证流程得到产物：

1. 使用 `scripts/build-portable.ps1` 生成并验证 ZIP、`SHA256SUMS.txt`。
2. 在 GitHub 的 Releases 页面手动创建与标签同名的 Release，正文使用 `docs/releases/vX.Y.Z.md`，上传这两个文件；也可以使用 GitHub CLI（若已安装并登录）：

   ```powershell
   gh release create v1.3.0 `
     release\DevBoard-1.3.0-windows-x64.zip `
     release\SHA256SUMS.txt `
     --title "DevBoard v1.3.0" `
     --notes-file docs\releases\v1.3.0.md
   ```

3. 随后重新运行/确认 Release 工作流成功，避免后续标签运行与当前 Release 不一致。
4. 人工上传的资产必须来自本地完整验证；不要上传未通过冒烟测试的包。人工操作后仍需完成上面的验收清单。

## 发布后记录

- 在 GitHub Release 中保留 SHA256 核对方式（`SHA256SUMS.txt`）；不要把某次 CI 的哈希硬编码进通用文档，因为不同运行时的 ZIP 可能因环境不同而变化。
- 新的版本说明文件保留在 `docs/releases/`，作为历史记录的一部分。
- 不要在公开仓库中记录维护者的真实数据库路径、令牌或未脱敏变更。
