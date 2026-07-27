"""Evidence-aware social-platform planning and scanning on top of Maigret."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional
from urllib.parse import quote

from .checking import maigret as maigret_search
from .result import MaigretCheckStatus
from .sites import MaigretDatabase

REGISTRY_PATH = Path(__file__).parent / "resources" / "social_platforms.json"
DEFAULT_DB_PATH = Path(__file__).parent / "resources" / "data.json"


def load_registry(path: Optional[str | Path] = None) -> Dict[str, Any]:
    registry_path = Path(path) if path else REGISTRY_PATH
    with registry_path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    validate_registry(data)
    return data


def validate_registry(registry: Mapping[str, Any]) -> None:
    if registry.get("schema_version") != 1:
        raise ValueError("Unsupported social platform registry schema")
    platforms = registry.get("platforms")
    if not isinstance(platforms, list) or not platforms:
        raise ValueError("Registry must contain a non-empty platforms list")

    allowed = set((registry.get("capability_states") or {}).keys())
    seen: set[str] = set()
    aliases: set[str] = set()
    for spec in platforms:
        key = spec.get("key")
        if not isinstance(key, str) or not re.fullmatch(r"[a-z0-9-]+", key):
            raise ValueError(f"Invalid platform key: {key!r}")
        if key in seen:
            raise ValueError(f"Duplicate platform key: {key}")
        seen.add(key)
        if spec.get("capability") not in allowed:
            raise ValueError(f"Invalid capability for {key}: {spec.get('capability')}")
        try:
            re.compile(spec["identifier_regex"])
            for pattern in spec.get("url_patterns", []):
                compiled = re.compile(pattern, re.IGNORECASE)
                if "identifier" not in compiled.groupindex:
                    raise ValueError(f"URL pattern for {key} needs an identifier group")
        except (KeyError, re.error) as exc:
            raise ValueError(f"Invalid identifier pattern for {key}: {exc}") from exc
        for alias in [key, *spec.get("aliases", [])]:
            normalized = alias.casefold()
            if normalized in aliases:
                raise ValueError(f"Duplicate platform alias: {alias}")
            aliases.add(normalized)


def _platform_index(registry: Mapping[str, Any]) -> Dict[str, Dict[str, Any]]:
    index: Dict[str, Dict[str, Any]] = {}
    for spec in registry["platforms"]:
        for alias in [spec["key"], *spec.get("aliases", [])]:
            index[alias.casefold()] = spec
    return index


def canonical_platform(platform: str, registry: Mapping[str, Any]) -> Dict[str, Any]:
    try:
        return _platform_index(registry)[platform.casefold()]
    except KeyError as exc:
        raise ValueError(f"Unknown platform: {platform}") from exc


def parse_identifier(spec: Mapping[str, Any], raw_value: str) -> str:
    value = raw_value.strip()
    for pattern in spec.get("url_patterns", []):
        match = re.search(pattern, value, re.IGNORECASE)
        if match:
            value = match.group("identifier")
            break
    if spec["identifier_type"] == "username":
        value = value.lstrip("@")
    if not re.fullmatch(spec["identifier_regex"], value):
        raise ValueError(
            f"Invalid {spec['display_name']} {spec['identifier_type']}: {raw_value!r}"
        )
    return value


def make_profile_url(spec: Mapping[str, Any], identifier: str) -> Optional[str]:
    template = spec.get("profile_url_template")
    if not template:
        return None
    return template.format(identifier=quote(identifier, safe="@._-"))


def parse_id_assignments(
    assignments: Iterable[str], registry: Mapping[str, Any]
) -> Dict[str, str]:
    parsed: Dict[str, str] = {}
    for assignment in assignments:
        platform, separator, raw_value = assignment.partition("=")
        if not separator or not platform.strip() or not raw_value.strip():
            raise ValueError(f"Identifier must use PLATFORM=VALUE: {assignment!r}")
        spec = canonical_platform(platform.strip(), registry)
        parsed[spec["key"]] = parse_identifier(spec, raw_value)
    return parsed


def build_scan_plan(
    username: Optional[str],
    identifiers: Mapping[str, str],
    registry: Mapping[str, Any],
    selected_platforms: Optional[Iterable[str]] = None,
) -> List[Dict[str, Any]]:
    selected_keys = None
    if selected_platforms:
        selected_keys = {
            canonical_platform(name, registry)["key"] for name in selected_platforms
        }

    plan: List[Dict[str, Any]] = []
    for spec in registry["platforms"]:
        key = spec["key"]
        if selected_keys is not None and key not in selected_keys:
            continue

        capability = spec["capability"]
        identifier = identifiers.get(key)
        identifier_error = None
        if capability == "auto_username" and username:
            try:
                identifier = parse_identifier(spec, username)
            except ValueError as exc:
                identifier = username
                identifier_error = str(exc)

        item = {
            "platform": key,
            "display_name": spec["display_name"],
            "capability": capability,
            "identifier_type": spec["identifier_type"],
            "identifier": identifier,
            "maigret_sites": list(spec.get("maigret_sites", [])),
            "reason": spec["reason"],
            "evidence_urls": list(spec.get("evidence_urls", [])),
            "runnable": False,
            "state": capability,
            "profile_url": None,
        }

        if identifier and not identifier_error:
            item["profile_url"] = make_profile_url(spec, identifier)

        if identifier_error:
            item["state"] = "illegal"
            item["reason"] = identifier_error
        elif capability == "auto_username":
            if identifier:
                item["runnable"] = True
                item["state"] = "ready"
            else:
                item["state"] = "needs_username"
        elif capability == "auto_identifier":
            if identifier:
                item["runnable"] = True
                item["state"] = "ready"
            else:
                item["state"] = "needs_identifier"
        elif capability == "profile_url_only" and not identifier:
            item["state"] = "needs_identifier"

        plan.append(item)
    return plan


def _serialize_site_result(
    platform: str,
    query: str,
    identifier_type: str,
    site_name: str,
    result: Mapping[str, Any],
) -> Dict[str, Any]:
    status_obj = result.get("status")
    raw_status = getattr(status_obj, "status", MaigretCheckStatus.UNKNOWN)
    status = {
        MaigretCheckStatus.CLAIMED: "claimed",
        MaigretCheckStatus.AVAILABLE: "available",
        MaigretCheckStatus.UNKNOWN: "unknown",
        MaigretCheckStatus.ILLEGAL: "illegal",
    }.get(raw_status, "unknown")
    error = getattr(status_obj, "error", None)
    ids_data = getattr(status_obj, "ids_data", None) or result.get("ids_data") or {}
    return {
        "platform": platform,
        "site": site_name,
        "query": query,
        "identifier_type": identifier_type,
        "status": status,
        "url": result.get("url_user") or getattr(status_obj, "site_url_user", None),
        "http_status": result.get("http_status"),
        "public_data": ids_data,
        "error": str(error) if error else None,
    }


def _restricted_result(item: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "platform": item["platform"],
        "site": item["display_name"],
        "query": item.get("identifier"),
        "identifier_type": item["identifier_type"],
        "status": item["state"],
        "url": item.get("profile_url"),
        "http_status": None,
        "public_data": {},
        "error": item["reason"],
    }


async def execute_scan(
    plan: Iterable[Mapping[str, Any]],
    *,
    db_path: str | Path = DEFAULT_DB_PATH,
    username: Optional[str] = None,
    top_sites: int = 0,
    timeout: float = 15,
    max_connections: int = 50,
) -> Dict[str, Any]:
    db = MaigretDatabase().load_from_path(str(db_path))
    logger = logging.getLogger("maigret.social")
    logger.addHandler(logging.NullHandler())
    results: List[Dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    async def run_job(
        platform: str,
        query: str,
        identifier_type: str,
        site_names: Iterable[str],
    ) -> None:
        sites = db.ranked_sites_dict(
            names=list(site_names),
            disabled=False,
            id_type=identifier_type,
        )
        if not sites:
            results.append(
                {
                    "platform": platform,
                    "site": ", ".join(site_names),
                    "query": query,
                    "identifier_type": identifier_type,
                    "status": "configuration_error",
                    "url": None,
                    "http_status": None,
                    "public_data": {},
                    "error": "No enabled Maigret site matches this adapter.",
                }
            )
            return
        try:
            raw_results = await maigret_search(
                username=query,
                site_dict=sites,
                logger=logger,
                timeout=timeout,
                id_type=identifier_type,
                max_connections=max_connections,
                no_progressbar=True,
                is_parsing_enabled=True,
            )
        except Exception as exc:
            results.append(
                {
                    "platform": platform,
                    "site": ", ".join(sites),
                    "query": query,
                    "identifier_type": identifier_type,
                    "status": "unknown",
                    "url": None,
                    "http_status": None,
                    "public_data": {},
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
            return
        for site_name, raw_result in raw_results.items():
            key = (site_name, query, identifier_type)
            if key in seen:
                continue
            seen.add(key)
            results.append(
                _serialize_site_result(
                    platform, query, identifier_type, site_name, raw_result
                )
            )

    for item in plan:
        if item["runnable"]:
            await run_job(
                item["platform"],
                item["identifier"],
                item["identifier_type"],
                item["maigret_sites"],
            )
        else:
            results.append(_restricted_result(item))

    if top_sites and username:
        broad_sites = db.ranked_sites_dict(
            top=top_sites,
            disabled=False,
            id_type="username",
        )
        try:
            broad_results = await maigret_search(
                username=username,
                site_dict=broad_sites,
                logger=logger,
                timeout=timeout,
                id_type="username",
                max_connections=max_connections,
                no_progressbar=True,
                is_parsing_enabled=True,
            )
            for site_name, raw_result in broad_results.items():
                key = (site_name, username, "username")
                if key in seen:
                    continue
                seen.add(key)
                results.append(
                    _serialize_site_result(
                        "maigret", username, "username", site_name, raw_result
                    )
                )
        except Exception as exc:
            results.append(
                {
                    "platform": "maigret",
                    "site": f"top-{top_sites}",
                    "query": username,
                    "identifier_type": "username",
                    "status": "unknown",
                    "url": None,
                    "http_status": None,
                    "public_data": {},
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    counts = dict(Counter(item["status"] for item in results))
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "project": "soxoj/maigret",
            "database": str(db_path),
            "site_count": len(db.sites),
        },
        "inputs": {"username": username},
        "counts": counts,
        "results": results,
    }


def markdown_report(report: Mapping[str, Any]) -> str:
    lines = [
        "# Maigret Social Bridge Report",
        "",
        f"- Generated: {report['generated_at']}",
        f"- Username: {report['inputs'].get('username') or 'not supplied'}",
        f"- Source sites: {report['source']['site_count']}",
        "",
        "## Status counts",
        "",
    ]
    for status, count in sorted(report["counts"].items()):
        lines.append(f"- `{status}`: {count}")
    lines.extend(
        [
            "",
            "## Results",
            "",
            "| Platform | Site | Query | Status | URL |",
            "|---|---|---|---|---|",
        ]
    )
    for item in report["results"]:
        url = item.get("url") or ""
        url_cell = f"[open]({url})" if url else ""
        lines.append(
            "| {platform} | {site} | {query} | `{status}` | {url} |".format(
                platform=str(item["platform"]).replace("|", "\\|"),
                site=str(item["site"]).replace("|", "\\|"),
                query=str(item.get("query") or "").replace("|", "\\|"),
                status=item["status"],
                url=url_cell,
            )
        )
    lines.extend(
        [
            "",
            "Blocked, rate-limited, authenticated, and manual-only checks are not",
            "converted into negative findings.",
            "",
        ]
    )
    return "\n".join(lines)


def _add_common_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--username", help="Ordinary username/handle")
    parser.add_argument(
        "--id",
        action="append",
        default=[],
        metavar="PLATFORM=VALUE",
        help="Platform-specific ID or public profile URL; repeat as needed",
    )
    parser.add_argument(
        "--platform",
        action="append",
        default=[],
        help="Limit the platform matrix; repeat as needed",
    )
    parser.add_argument("--registry", default=str(REGISTRY_PATH))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="maigret-social",
        description="Evidence-aware social-platform adapter for Maigret.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    plan_parser = subparsers.add_parser("plan", help="Build a capability-aware plan")
    _add_common_arguments(plan_parser)

    scan_parser = subparsers.add_parser("scan", help="Execute runnable plan items")
    _add_common_arguments(scan_parser)
    scan_parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    scan_parser.add_argument("--top-sites", type=int, default=0)
    scan_parser.add_argument("--timeout", type=float, default=15)
    scan_parser.add_argument("--max-connections", type=int, default=50)
    scan_parser.add_argument("--json-out")
    scan_parser.add_argument("--markdown-out")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        registry = load_registry(args.registry)
        identifiers = parse_id_assignments(args.id, registry)
        plan = build_scan_plan(
            args.username,
            identifiers,
            registry,
            selected_platforms=args.platform or None,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.command == "plan":
        print(
            json.dumps(
                {"schema_version": 1, "plan": plan}, indent=2, ensure_ascii=False
            )
        )
        return 0

    report = asyncio.run(
        execute_scan(
            plan,
            db_path=args.db,
            username=args.username,
            top_sites=max(args.top_sites, 0),
            timeout=args.timeout,
            max_connections=max(args.max_connections, 1),
        )
    )
    json_text = json.dumps(report, indent=2, ensure_ascii=False, default=str)
    if args.json_out:
        Path(args.json_out).write_text(json_text + "\n", encoding="utf-8")
    if args.markdown_out:
        Path(args.markdown_out).write_text(markdown_report(report), encoding="utf-8")
    if not args.json_out and not args.markdown_out:
        print(json_text)
    return 0


def run() -> None:
    raise SystemExit(main())


if __name__ == "__main__":
    run()
