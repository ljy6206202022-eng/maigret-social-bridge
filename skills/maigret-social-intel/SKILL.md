---
name: maigret-social-intel
description: Plan and run evidence-aware public username and platform-ID scans with Maigret, including Douyin, Xiaohongshu, Bilibili, Weibo, QQ/Qzone, Momo, WeChat, X, Feishu, Kuaishou and other social platforms. Use for cross-platform account discovery, public-profile correlation, Maigret scan planning, Chinese social-platform identifier parsing, or JSON/Markdown OSINT reports where blocked, authenticated and manual checks must remain explicit.
---

# Maigret Social Intel

Use the bundled adapter to combine Maigret's site database with a capability
matrix for platforms that do not expose a stable anonymous username page.

## Workflow

1. Read [platform-matrix.md](references/platform-matrix.md) before promising
   coverage for Chinese platforms or authenticated APIs.
2. Build a plan before scanning:

   ```bash
   python scripts/run_social_scan.py plan \
     --username USERNAME \
     --id bilibili=NUMERIC_MID \
     --id qq=QQ_NUMBER \
     --id xhs=XIAOHONGSHU_PROFILE_ID
   ```

3. Inspect every plan item:
   - `ready`: safe to execute with the bundled public checker.
   - `needs_identifier`: request the platform ID or a public profile URL.
   - `profile_url_only`: preserve the URL as a lead; do not claim existence.
   - `requires_auth`: stop at the documented authorization boundary.
   - `manual_only`: record the identifier without automated existence claims.
4. Run only after the plan matches the supplied inputs:

   ```bash
   python scripts/run_social_scan.py scan \
     --username USERNAME \
     --id bilibili=NUMERIC_MID \
     --id qq=QQ_NUMBER \
     --json-out report.json \
     --markdown-out report.md
   ```

5. Add `--top-sites 500` only when the user wants the ordinary broad Maigret
   username scan in addition to the named social adapters.
6. Report `claimed`, `available`, `unknown`, `illegal`, and restricted states
   separately. Never turn 403, 429, 5xx, CAPTCHA, login, timeout,
   `requires_auth`, or `manual_only` into `available`.
7. Treat extracted profile fields and cross-links as public clues, not proof
   that two accounts belong to the same person. Preserve the source URL and
   query for every relationship.

## Identifier rules

- Accept `--id PLATFORM=VALUE` repeatedly.
- Accept a supported public profile URL in place of `VALUE`; the adapter
  extracts and validates the stable identifier.
- Do not treat a display name as a QQ number, Bilibili `mid`, Xiaohongshu
  profile ID, Douyin `sec_uid`, Momo ID, or Feishu scoped ID.
- Do not request passwords, session cookies, contact lists, tenant exports, or
  private profile data.

## Maintenance

Read [architecture.md](references/architecture.md) before modifying the
registry or checker code. Validate changes with:

```bash
python /path/to/skill-creator/scripts/quick_validate.py .
pytest -q tests/test_social.py
```

For a new automatic platform rule, require a known-existing and a fabricated
identifier with distinguishable responses. If both responses are the same
shell, keep the platform `profile_url_only` or `requires_auth`.
