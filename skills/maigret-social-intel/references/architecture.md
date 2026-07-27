# Architecture

## Contents

1. Upstream core
2. Request and verdict flow
3. Social Bridge extension
4. Failure semantics
5. Maintenance checklist

## Upstream core

The extension is based on `soxoj/maigret` commit
`0fd5bf66e8da32f866c0ee7f4af0eeccd60dc250` (2026-07-27).

| Layer | Source | Responsibility |
|---|---|---|
| CLI | `maigret/maigret.py` | Parse options, select identifiers/sites, coordinate recursion and reports |
| Database | `maigret/resources/data.json`, `maigret/sites.py` | Load engines and site rules, merge engine defaults, rank and filter sites |
| Request | `maigret/checking.py` | Construct profile/probe URLs and select aiohttp, curl-cffi, Tor/I2P/DNS or webgate checker |
| Concurrency | `maigret/executors.py` | Run bounded asyncio workers and stream partial results |
| Verdict | `process_site_result` in `maigret/checking.py` | Convert response markers/status/errors into Claimed, Available, Unknown or Illegal |
| Activation | `maigret/activation.py` | Refresh site-specific anonymous tokens/cookies such as Twitter and Weibo |
| Enrichment | `socid_extractor` calls in `maigret/checking.py` | Extract public fields, linked IDs and secondary profile URLs |
| Reports | `maigret/report.py` | Produce JSON, CSV, TXT, HTML, PDF, graph, XMind and Neo4j outputs |

## Request and verdict flow

```text
identifier
  -> MaigretDatabase.ranked_sites_dict(id_type)
  -> make_site_result(url, probe, headers, method)
  -> AsyncioQueueGeneratorExecutor
  -> Checker.check()
  -> error-page detection
  -> message/status-code/response-url verdict
  -> optional public-field extraction
  -> report and relationship graph
```

`Unknown` is a first-class outcome. Connection errors, WAF pages, timeouts and
rate limits must not become negative account findings.

## Social Bridge extension

`maigret/resources/social_platforms.json` is the capability registry.
`maigret/social.py` validates it, parses raw IDs/profile URLs, builds a plan,
executes only `ready` items through the upstream async API, and serializes
restricted states beside normal Maigret results.

The extension adds one direct rule:

- `xiaohongshu_id`: stable 24-hex profile ID, checked against
  `https://www.xiaohongshu.com/user/profile/{id}` with TLS impersonation.

QQ, Bilibili, Weibo and X reuse upstream rules. Douyin, Momo, WeChat, Feishu
and Kuaishou are represented without fake availability checks.

## Failure semantics

| Condition | Result |
|---|---|
| Positive marker or valid 2xx according to the site rule | `claimed` |
| Explicit absence marker or validated negative status | `available` |
| 403, 429, 5xx, timeout, CAPTCHA, WAF, login shell | `unknown` |
| Identifier violates the platform regex | `illegal` / validation error |
| Stable URL exists but anonymous verdict is unreliable | `profile_url_only` |
| Official API needs token/scope | `requires_auth` |
| No public web identity surface | `manual_only` |

## Maintenance checklist

1. Re-test a known-existing and fabricated identifier.
2. Compare status, redirect target, body length and unique markers.
3. Add a direct Maigret rule only when the pair is distinguishable.
4. Add the identifier type to `SUPPORTED_IDS` and documentation.
5. Add unit tests for URL parsing, plan state and real checker behavior.
6. Run the Skill validator and upstream non-network tests.
