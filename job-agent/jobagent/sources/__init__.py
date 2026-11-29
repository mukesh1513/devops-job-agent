"""Job source registry."""
from __future__ import annotations

from typing import Any, Callable

from . import (
    adzuna,
    amazon,
    arbeitnow,
    ashby,
    cutshort,
    greenhouse,
    himalayas,
    jobicy,
    jooble,
    lever,
    remotive,
    workday,
)

REGISTRY: dict[str, Callable[..., list[dict[str, Any]]]] = {
    "greenhouse": greenhouse.fetch,
    "ashby": ashby.fetch,
    "lever": lever.fetch,
    "remotive": remotive.fetch,
    "jobicy": jobicy.fetch,
    "himalayas": himalayas.fetch,
    "amazon": amazon.fetch,
    "workday": workday.fetch,
    "cutshort": cutshort.fetch,
    "arbeitnow": arbeitnow.fetch,
    "adzuna": adzuna.fetch,
    "jooble": jooble.fetch,
}

DEFAULT_ENABLED = {
    "greenhouse": True,
    "ashby": True,
    "lever": True,
    "remotive": True,
    "jobicy": True,
    "himalayas": True,
    "amazon": True,
    "workday": True,
    "cutshort": True,
    "arbeitnow": False,
    "adzuna": True,
    "jooble": True,
}


def collect(
    config: dict[str, Any],
    only: list[str] | None = None,
    log=print,
) -> list[dict[str, Any]]:
    enabled_cfg = config.get("sources", {})
    results: list[dict[str, Any]] = []

    for name, fetch in REGISTRY.items():
        if only and name not in only:
            continue
        enabled = enabled_cfg.get(name, DEFAULT_ENABLED.get(name, True))
        if not enabled:
            continue
        log(f"  [{name}] fetching...")
        try:
            jobs = fetch(
                config,
                timeout=int(config.get("request_timeout", 30)),
                log=log,
            )
        except Exception as exc:  # noqa: BLE001
            log(f"  [{name}] FAILED: {type(exc).__name__}: {exc}")
            continue
        log(f"  [{name}] {len(jobs)} jobs")
        results.extend(jobs)

    return results


def search_links(config: dict[str, Any]) -> list[dict[str, str]]:
    return [
        {"name": name, "url": url}
        for name, url in (config.get("search_links") or {}).items()
    ]
