#!/usr/bin/env python3
# Copyright (C) 2026 Michael Kranz <michasHL> - License: GNU General Public License v2
"""Checkmk agent_based v2 plugin for OpenWrt firmware (owut) and package (apk/opkg) updates."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from cmk.agent_based.v2 import (
    AgentSection,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    Metric,
    Result,
    Service,
    State,
    StringTable,
    check_levels,
)


@dataclass(frozen=True)
class OpenWrtUpdates:
    installed: str | None = None
    latest: str | None = None
    fw_ok: bool = False
    pkg_count: int = 0
    pkg_ok: bool = False
    pkg_samples: tuple[str, ...] = ()


def parse_openwrt_updates(string_table: StringTable) -> OpenWrtUpdates:
    installed: str | None = None
    latest: str | None = None
    fw_ok = False
    pkg_count = 0
    pkg_ok = False
    pkg_samples: tuple[str, ...] = ()

    for row in string_table:
        if not row:
            continue
        if row[0] == "FIRMWARE" and len(row) >= 4:
            installed = row[1].strip() or "unknown"
            latest = row[2].strip() or None
            fw_ok = row[3].strip() == "ok"
        elif row[0] == "PACKAGES" and len(row) >= 3:
            try:
                pkg_count = int(row[1])
            except ValueError:
                pkg_count = 0
            pkg_ok = row[2].strip() == "ok"
            if len(row) >= 4 and row[3].strip():
                pkg_samples = tuple(p.strip() for p in row[3].split(",") if p.strip())

    return OpenWrtUpdates(
        installed=installed,
        latest=latest,
        fw_ok=fw_ok,
        pkg_count=pkg_count,
        pkg_ok=pkg_ok,
        pkg_samples=pkg_samples,
    )


def discover_openwrt_firmware(section: OpenWrtUpdates) -> DiscoveryResult:
    if section.installed is not None:
        yield Service()


def check_openwrt_firmware(
    params: Mapping[str, Any],
    section: OpenWrtUpdates,
) -> CheckResult:
    if section.installed is None:
        return
    if not section.fw_ok or not section.latest:
        yield Result(
            state=State.UNKNOWN,
            summary=f"owut versions failed (installed: {section.installed})",
        )
        return

    if section.latest == section.installed:
        yield Result(
            state=State.OK,
            summary=f"{section.installed} is the latest release",
        )
    else:
        avail_state = State(params.get("update_available_state", State.WARN.value))
        yield Result(
            state=avail_state,
            summary=f"{section.installed} installed, {section.latest} available (owut upgrade)",
        )


def discover_openwrt_packages(section: OpenWrtUpdates) -> DiscoveryResult:
    if section.installed is not None:
        yield Service()


def check_openwrt_packages(
    params: Mapping[str, Any],
    section: OpenWrtUpdates,
) -> CheckResult:
    if not section.pkg_ok:
        yield Result(state=State.UNKNOWN, summary="Package index update failed")
        return

    fw_outdated = bool(
        section.fw_ok
        and section.latest
        and section.installed
        and section.latest != section.installed
    )
    if fw_outdated and params.get("suppress_when_firmware_outdated", True):
        yield Metric("openwrt_upgradable_packages", section.pkg_count)
        suffix = (
            f" (included in {section.latest} firmware upgrade)" if section.pkg_count > 0 else ""
        )
        yield Result(
            state=State.OK,
            summary=f"{section.pkg_count} package(s) upgradable{suffix}",
        )
        return

    yield from check_levels(
        value=section.pkg_count,
        levels_upper=params.get("upgradable_levels", ("fixed", (1, 50))),
        metric_name="openwrt_upgradable_packages",
        label="Upgradable packages",
        render_func=lambda v: str(int(v)),
    )
    if section.pkg_samples:
        yield Result(
            state=State.OK,
            summary=f"Examples: {', '.join(section.pkg_samples)}",
        )


agent_section_openwrt_updates = AgentSection(
    name="openwrt_updates",
    parse_function=parse_openwrt_updates,
)

check_plugin_openwrt_firmware = CheckPlugin(
    name="openwrt_firmware",
    sections=["openwrt_updates"],
    service_name="OpenWrt Firmware",
    discovery_function=discover_openwrt_firmware,
    check_function=check_openwrt_firmware,
    check_default_parameters={"update_available_state": State.WARN.value},
    check_ruleset_name="openwrt_firmware",
)

check_plugin_openwrt_packages = CheckPlugin(
    name="openwrt_packages",
    sections=["openwrt_updates"],
    service_name="OpenWrt Packages",
    discovery_function=discover_openwrt_packages,
    check_function=check_openwrt_packages,
    check_default_parameters={
        "upgradable_levels": ("fixed", (1, 50)),
        "suppress_when_firmware_outdated": True,
    },
    check_ruleset_name="openwrt_packages",
)
