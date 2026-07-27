# Maigret Social Bridge 执行任务书

这是对 `soxoj/maigret` 的可安装扩展：保留其 3,221 条站点规则、并发检查器、四态判定和报告链路，补齐中文社交平台的多标识符规划、可验证入口和 Codex Skill。

优先级：不误报 > 能复核 > 覆盖平台 > 扫描速度。任何平台无法只靠公开用户名稳定核验时，必须返回 `needs_identifier`、`requires_auth` 或 `manual_only`，不得伪装成 `available` 或 `claimed`。

## 我替领导拍的板

- 仓库形态 → 保留上游历史的新公开仓库，仓库内同时提供 Python CLI 与 `skills/maigret-social-intel/` Codex Skill。
- 平台范围 → 抖音、小红书、Bilibili、微博、QQ、陌陌、微信、X、飞书为硬范围；快手、知乎、豆瓣、Telegram、Threads、Bluesky 为扩展范围。
- 自动化边界 → 现有 Maigret 规则继续自动扫描；小红书按稳定用户 ID 自动扫描；其余缺少稳定公开用户名入口的平台进入能力分级，不伪造站点规则。
- 发布方式 → 新建公开 GitHub 仓库，默认分支 `main`，保留 MIT 许可证和上游归属。

## 界限

- 只修改本仓库；不改本机已安装 Skill，不触碰其他项目。
- 不保存 Cookie、Token、手机号、联系人或私有目录；不绕过验证码、登录墙或平台权限。
- 不删、不放宽上游测试；依赖外部实时站点的探针必须单列，不能掩盖其失败；新增测试必须覆盖平台矩阵、URL/ID 解析、扫描计划、结果状态和 Skill 结构。

## 现状与任务 0

- 上游提交：`0fd5bf66e8da32f866c0ee7f4af0eeccd60dc250`，2026-07-27。
- 数据库：3,221 sites、15 engines。
- 已有并实测：QQ `qq_id`、Bilibili `bilibili_id`、Weibo username、Twitter/X username。
- 测试基线：374 passed、3 external-network failed、4 skipped；3 个失败均为当前网络访问 Google Play/Cloudflare 超时。

## 任务

1. 写清 Maigret 数据层、Checker 层、并发层、判定层、抽取与报告层。
2. 增加平台能力注册表和 URL/ID 解析器，硬范围平台全部有明确能力状态。
3. 增加小红书稳定用户 ID 规则和对应标识符类型；保留已有 QQ、Bilibili、Weibo、X。
4. 增加 `maigret-social` CLI：生成扫描计划、执行可自动任务、输出 JSON/Markdown，并保留未知状态。
5. 用官方文档与可复跑 HTTP 证据维护平台矩阵。
6. 初始化、编写、校验 `maigret-social-intel` Skill。
7. 跑新增测试、非网络上游测试、真实平台烟测；发布公开 GitHub 仓库并复核网页可访问。

## 规矩

- 禁止给新增测试加 `skip/todo`、mock 被测核心、删测试、改覆盖率阈值、`|| true`。
- 站点返回 403/429/5xx、验证码、登录墙、同壳页面时必须是 `unknown`/受限状态。
- 同一验收连败 3 次换路径并记录；结果比基线差则回滚该项。
- 每完成一项更新 `PROGRESS.md`；无阻塞也保留 `BLOCKED.md`。

## 完成条件

- 九个硬范围平台全部出现在机器可读矩阵中，至少 QQ、Bilibili、Weibo、X、小红书可由自动适配器执行，其余返回可解释的受限状态；新增测试 0 failed、0 skipped。
- 公共 GitHub 仓库包含可安装 Skill、CLI、架构文档、平台证据、MIT/上游归属，默认分支链接匿名 HTTP 200。
