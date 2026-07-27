# Progress

- 2026-07-28：克隆上游 `soxoj/maigret`，冻结提交 `0fd5bf66e8da32f866c0ee7f4af0eeccd60dc250`。
- 2026-07-28：确认 3,221 sites、15 engines；核心为 JSON 规则库 + Checker + asyncio 队列 + 四态判定 + socid_extractor + 多格式报告。
- 2026-07-28：上游基线 374 passed / 3 external-network failed / 4 skipped；本地 HTTP 测试通过，外网失败由 Google Play 与 Cloudflare 连接超时导致。
- 2026-07-28：真实烟测 QQ、Bilibili、Weibo、X 均返回 claimed；Weibo/X 提取到公开资料字段。
- 2026-07-28：验证小红书稳定用户 ID 页面为真实 200、虚构 ID 404；抖音/快手虚构 ID 与真实 ID 返回同壳 200；陌陌旧邀请页当前重定向首页。
- 2026-07-28：实现 15 平台能力注册表、多标识符/URL 解析、`maigret-social plan|scan`、JSON/Markdown 报告和 `maigret-social-intel` Skill；站点库增至 3,222 条。
- 2026-07-28：新增小红书直接检查；修正 HTTP 429 判定为 `unknown`/`Rate limited`，避免把限流误报为账号不存在。
- 2026-07-28：新增测试 19 passed；完整非网络回归 393 passed / 4 skipped / 3 external probes deselected；整体覆盖率 71%，`maigret/social.py` 84%。
- 2026-07-28：Black、Flake8 致命规则、Mypy、JSON/YAML 解析、Skill quick validator 和 `git diff --check` 全部通过。
- 2026-07-28：真实 Social Bridge 烟测得到小红书、Bilibili、微博、QQ、X 共 5 个 claimed；微信保留 `manual_only`，飞书保留 `requires_auth`；虚构小红书 ID 返回 404/available。
- 2026-07-28：下游 CI 保留 Python 测试与 CodeQL；DockerHub、PyPI、自动 Release 和站点榜单更新改为手动触发，避免冒用上游发布权限。
- 2026-07-28：公开仓库发布至 <https://github.com/ljy6206202022-eng/maigret-social-bridge>；默认分支 `main`，代码验收提交 `01e1bb1`。
- 2026-07-28：匿名仓库页、Raw Skill、Raw 平台注册表均为 HTTP 200；GitHub Python 3.10–3.14、最小依赖安装 6 个作业全部通过，CodeQL 通过。
- 当前状态：实现、测试、Skill 校验、发布与匿名复核全部完成。
- 最大风险：平台反爬和标识符不是用户名；必须保持受限状态，不能为追求覆盖制造假阳性。
