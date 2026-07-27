import json

import pytest

from maigret.social import (
    build_scan_plan,
    execute_scan,
    load_registry,
    main,
    markdown_report,
    parse_id_assignments,
    parse_identifier,
    validate_registry,
)
from maigret.sites import MaigretDatabase

HARD_SCOPE = {
    "douyin",
    "xiaohongshu",
    "bilibili",
    "weibo",
    "qq",
    "momo",
    "wechat",
    "x",
    "feishu",
}


def test_registry_covers_hard_scope_and_capabilities():
    registry = load_registry()
    platforms = {item["key"]: item for item in registry["platforms"]}

    assert HARD_SCOPE <= set(platforms)
    assert platforms["xiaohongshu"]["capability"] == "auto_identifier"
    assert platforms["wechat"]["capability"] == "manual_only"
    assert platforms["feishu"]["capability"] == "requires_auth"


def test_registry_rejects_duplicate_alias():
    registry = load_registry()
    registry["platforms"][1]["aliases"].append("抖音")

    with pytest.raises(ValueError, match="Duplicate platform alias"):
        validate_registry(registry)


@pytest.mark.parametrize(
    ("platform_index", "raw", "expected"),
    [
        (
            0,
            "https://www.douyin.com/user/MS4wLjABAAAAGpEHyWFG_CI0ZV6ImzoD9BkpB_6mrQHp6eom8nehKVo",
            "MS4wLjABAAAAGpEHyWFG_CI0ZV6ImzoD9BkpB_6mrQHp6eom8nehKVo",
        ),
        (
            1,
            "https://www.xiaohongshu.com/user/profile/641c60f7000000001400e17e?x=1",
            "641c60f7000000001400e17e",
        ),
        (2, "https://space.bilibili.com/2", "2"),
        (3, "@soxoj", "soxoj"),
        (4, "https://user.qzone.qq.com/10001", "10001"),
        (5, "https://www.immomo.com/invite/142116207?mark=personal", "142116207"),
        (7, "https://x.com/openai", "openai"),
        (9, "https://www.kuaishou.com/profile/3x4d4un4punj7vs", "3x4d4un4punj7vs"),
    ],
)
def test_identifier_and_profile_url_parsing(platform_index, raw, expected):
    registry = load_registry()
    assert parse_identifier(registry["platforms"][platform_index], raw) == expected


def test_invalid_platform_identifier_fails_closed():
    registry = load_registry()
    xiaohongshu = registry["platforms"][1]

    with pytest.raises(ValueError, match="Invalid"):
        parse_identifier(xiaohongshu, "not-a-24-hex-id")


def test_alias_assignments_are_canonicalized():
    registry = load_registry()
    parsed = parse_id_assignments(
        ["b站=2", "xhs=641c60f7000000001400e17e", "腾讯qq=10001"],
        registry,
    )

    assert parsed == {
        "bilibili": "2",
        "xiaohongshu": "641c60f7000000001400e17e",
        "qq": "10001",
    }


def test_plan_separates_runnable_and_restricted_states():
    registry = load_registry()
    identifiers = parse_id_assignments(
        ["bilibili=2", "xiaohongshu=641c60f7000000001400e17e"], registry
    )
    plan = build_scan_plan(
        "soxoj",
        identifiers,
        registry,
        selected_platforms=HARD_SCOPE,
    )
    by_platform = {item["platform"]: item for item in plan}

    assert by_platform["bilibili"]["state"] == "ready"
    assert by_platform["xiaohongshu"]["state"] == "ready"
    assert by_platform["weibo"]["state"] == "ready"
    assert by_platform["x"]["state"] == "ready"
    assert by_platform["qq"]["state"] == "needs_identifier"
    assert by_platform["douyin"]["state"] == "needs_identifier"
    assert by_platform["wechat"]["state"] == "manual_only"
    assert by_platform["feishu"]["state"] == "requires_auth"


def test_platform_specific_username_limit_does_not_abort_other_platforms():
    registry = load_registry()
    plan = build_scan_plan(
        "this_handle_is_too_long",
        {},
        registry,
        selected_platforms={"weibo", "x"},
    )
    by_platform = {item["platform"]: item for item in plan}

    assert by_platform["weibo"]["state"] == "ready"
    assert by_platform["x"]["state"] == "illegal"
    assert not by_platform["x"]["runnable"]


def test_extended_identifier_type_and_site_are_loadable():
    db = MaigretDatabase().load_from_path("maigret/resources/data.json")
    site = db.sites_dict["Xiaohongshu"]

    assert site.type == "xiaohongshu_id"
    assert site.check_type == "status_code"
    assert "tls_fingerprint" in site.protection


@pytest.mark.asyncio
async def test_execute_scan_uses_real_checker_against_local_site(
    httpserver, tmp_path, monkeypatch
):
    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1")
    monkeypatch.setenv("no_proxy", "localhost,127.0.0.1")
    httpserver.expect_request("/users/alice").respond_with_data("PROFILE:alice")
    base_url = httpserver.url_for("/")
    db_path = tmp_path / "db.json"
    db_path.write_text(
        json.dumps(
            {
                "sites": {
                    "LocalSocial": {
                        "urlMain": base_url,
                        "url": f"{base_url}users/{{username}}",
                        "checkType": "message",
                        "presenseStrs": ["PROFILE:"],
                        "absenceStrs": ["NOT_FOUND"],
                        "tags": ["social"],
                    }
                },
                "engines": {},
                "tags": ["social"],
            }
        ),
        encoding="utf-8",
    )
    plan = [
        {
            "platform": "local",
            "display_name": "Local",
            "capability": "auto_username",
            "identifier_type": "username",
            "identifier": "alice",
            "maigret_sites": ["LocalSocial"],
            "reason": "test",
            "evidence_urls": [],
            "runnable": True,
            "state": "ready",
            "profile_url": f"{base_url}users/alice",
        }
    ]

    report = await execute_scan(plan, db_path=db_path, username="alice", timeout=3)

    assert report["counts"] == {"claimed": 1}
    assert report["results"][0]["site"] == "LocalSocial"
    assert report["results"][0]["status"] == "claimed"


@pytest.mark.asyncio
async def test_execute_scan_preserves_rate_limit_as_unknown(
    httpserver, tmp_path, monkeypatch
):
    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1")
    monkeypatch.setenv("no_proxy", "localhost,127.0.0.1")
    httpserver.expect_request("/users/alice").respond_with_data(
        "Too many requests", status=429
    )
    base_url = httpserver.url_for("/")
    db_path = tmp_path / "db.json"
    db_path.write_text(
        json.dumps(
            {
                "sites": {
                    "RateLimitedSocial": {
                        "urlMain": base_url,
                        "url": f"{base_url}users/{{username}}",
                        "checkType": "status_code",
                        "tags": ["social"],
                    }
                },
                "engines": {},
                "tags": ["social"],
            }
        ),
        encoding="utf-8",
    )
    plan = [
        {
            "platform": "local",
            "display_name": "Local",
            "capability": "auto_username",
            "identifier_type": "username",
            "identifier": "alice",
            "maigret_sites": ["RateLimitedSocial"],
            "reason": "test",
            "evidence_urls": [],
            "runnable": True,
            "state": "ready",
            "profile_url": f"{base_url}users/alice",
        }
    ]

    report = await execute_scan(plan, db_path=db_path, username="alice", timeout=3)

    assert report["counts"] == {"unknown": 1}
    assert report["results"][0]["status"] == "unknown"
    assert "429" in report["results"][0]["error"]


@pytest.mark.asyncio
async def test_restricted_platform_is_reported_without_negative_claim():
    plan = [
        {
            "platform": "wechat",
            "display_name": "微信",
            "capability": "manual_only",
            "identifier_type": "wechat_id",
            "identifier": "example_id",
            "maigret_sites": [],
            "reason": "No anonymous public profile.",
            "evidence_urls": [],
            "runnable": False,
            "state": "manual_only",
            "profile_url": None,
        }
    ]

    report = await execute_scan(plan)

    assert report["counts"] == {"manual_only": 1}
    assert report["results"][0]["status"] not in {"claimed", "available"}
    assert "`manual_only`" in markdown_report(report)


def test_cli_writes_machine_readable_restricted_report(tmp_path):
    output_path = tmp_path / "report.json"
    exit_code = main(
        [
            "scan",
            "--platform",
            "wechat",
            "--id",
            "wechat=example_id",
            "--json-out",
            str(output_path),
        ]
    )

    assert exit_code == 0
    report = json.loads(output_path.read_text(encoding="utf-8"))
    assert report["counts"] == {"manual_only": 1}
    assert report["results"][0]["error"]
