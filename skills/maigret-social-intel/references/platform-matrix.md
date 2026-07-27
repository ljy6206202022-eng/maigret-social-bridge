# Platform capability matrix

## Contents

1. Status definitions
2. Required platforms
3. Additional platforms
4. Evidence notes

Checked on 2026-07-28. The machine-readable source of truth is
`maigret/resources/social_platforms.json`.

## Status definitions

- `auto_username`: anonymous public username check through Maigret.
- `auto_identifier`: anonymous check with a stable platform-specific ID.
- `profile_url_only`: build/parse a public URL, but do not infer existence.
- `requires_auth`: official lookup requires application/user authorization.
- `manual_only`: no anonymous public profile lookup.

## Required platforms

| Platform | Input | Capability | Implementation |
|---|---|---|---|
| 抖音 | `sec_uid` or profile URL | `profile_url_only` | Real and fake IDs return the same JS shell; official profile API needs `access_token` + `open_id` |
| 小红书 | 24-hex profile ID or URL | `auto_identifier` | Added `Xiaohongshu` Maigret status-code rule with curl-cffi TLS impersonation |
| Bilibili | numeric `mid` | `auto_identifier` | Reuses upstream `Bilibili` rule and public user-card probe |
| 微博 | screen name | `auto_username` | Reuses upstream visitor-cookie activation and AJAX profile probe |
| QQ/Qzone | numeric QQ ID | `auto_identifier` | Reuses upstream Qzone portrait probe |
| 陌陌 | numeric Momo ID/share URL | `profile_url_only` | Legacy invite routes currently redirect anonymous traffic to the homepage |
| 微信 | WeChat ID | `manual_only` | Personal IDs have no anonymous public profile; OpenID/UnionID are scoped |
| X | handle | `auto_username` | Reuses upstream Twitter guest-token rule; X API is an authenticated alternative |
| 飞书 | `user_id`/`open_id`/`union_id` | `requires_auth` | IDs are tenant/app/developer scoped and contact lookup requires access token + permissions |

## Additional platforms

| Platform | Capability | Source |
|---|---|---|
| 快手 | `profile_url_only` | Stable profile URL parsing; anonymous real/fake pages share a JS shell |
| 知乎 | `auto_username` | Upstream Maigret `Zhihu` rule |
| 豆瓣 | `auto_username` | Upstream Maigret `Douban` rule |
| Telegram | `auto_username` | Upstream Maigret `Telegram` rule |
| Threads | `auto_username` | Upstream Maigret TLS-impersonated `Threads` rule |
| Bluesky | `auto_username` | Upstream Maigret public API rule |

## Evidence notes

- Douyin official user-info API:
  <https://partner.open-douyin.com/docs/resource/zh-CN/dop/develop/openapi/account-permission/get-account-open-info>
- Xiaohongshu share platform:
  <https://agora.xiaohongshu.com/doc>
- Feishu user lookup and scoped identifiers:
  <https://open.feishu.cn/document/server-docs/contact-v3/user/get?lang=zh-CN>
- X users-by-usernames API:
  <https://developer.twitter.com/apitools/api?endpoint=%2F2%2Fusers%2Fby&method=get>
- WeChat Pay explanation of OpenID and UnionID scope:
  <https://pay.wechatpay.cn/doc/v3/merchant/4012068676>
- Kuaishou open platform:
  <https://open.kuaishou.com/>

Empirical HTTP checks are recorded in `PROGRESS.md`. A future response change
must downgrade the capability if real and fabricated identifiers stop being
distinguishable.
