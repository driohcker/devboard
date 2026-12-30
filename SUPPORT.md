# 支持说明

DevBoard 是开源的个人项目，维护者以业余时间尽力维护，**没有商业支持、SLA 或付费服务**。

## 获取帮助

1. 阅读 [README](README.md)：下载、运行方式、数据位置和功能边界。
2. 查阅 [文档目录](README.md#文档)：架构、API、开发、测试、分支与发布规则。
3. 搜索 [现有 Issues](https://github.com/driohcker/devboard/issues)，确认问题是否已被报告或解答。
4. 如果仍无法解决，按模板新建 Issue：
   - 缺陷：[缺陷报告](https://github.com/driohcker/devboard/issues/new?template=bug_report.yml)
   - 功能建议：[功能建议](https://github.com/driohcker/devboard/issues/new?template=feature_request.yml)

提交时请提供：DevBoard 版本、运行方式（exe 或源码）、操作系统/浏览器、Python/Node 版本（源码模式）、可复现步骤、脱敏后的日志或截图。请使用“示例系统”或合成数据复现；**不要粘贴真实数据库、令牌、客户项目名或含个人信息的截图。**

## 不建议公开提问的情况

- **安全漏洞**：请按 [SECURITY.md](SECURITY.md) 私下报告，不要创建公开 Issue。
- **行为准则问题**：请按 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) 处理的私密渠道。
- **真实数据的丢失/损坏**：先停止写入并复制 `devboard.db` 和备份到安全位置，再在 Issue 中说明结构/版本和已脱敏的复现；不要上传真实数据库。
- **无法公开的私有项目集成**：请先移除项目名称、地址和需求内容，仅描述技术现象。

## 支持范围

欢迎报告：

- 可复现的缺陷和回归；
- 安装、打包或升级问题；
- 文档错误和开发体验改进；
- 符合定位的功能建议（会评估，不保证实现）。

以下不属于当前支持范围：为团队协作/公网部署提供安全加固、提供账号/权限系统、托管用户数据、为修改过的第三方构建提供支持。

## 维护者响应预期

维护是 best-effort。维护者会优先处理安全问题和影响数据安全、无法启动的缺陷；由于时间有限，Issue 可能不会立即回复或被接受为路线图项。如果希望推动某个功能，欢迎在遵守 [贡献指南](CONTRIBUTING.md) 的前提下提交实现或草稿 PR。
