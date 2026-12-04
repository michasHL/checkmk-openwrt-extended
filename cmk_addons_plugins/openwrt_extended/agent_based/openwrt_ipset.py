#!/usr/bin/env python3
# Copyright (C) 2026 Michael Kranz <michasHL> - License: GNU General Public License v2
"""Checkmk agent_based v2 plugin for OpenWrt firewall4 nftables ipsets."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from cmk.agent_based.v2 import (
    AgentSection,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    Result,
    Service,
    State,
    StringTable,
    check_levels,
)


@dataclass(frozen=True)
class IpsetInfo:
    name: str
    present: bool
    nft_elements: int
    uci_entries: int


def parse_openwrt_ipset(string_table: StringTable) -> dict[str, IpsetInfo]:
    parsed: dict[str, IpsetInfo] = {}
    for row in string_table:
        if len(row) < 4:
            continue
        name = row[0].strip()
        if not name:
            continue
        try:
            present = row[1].strip() == "1"
            nft_elements = int(row[2])
            uci_entries = int(row[3])
        except ValueError:
            continue
        parsed[name] = IpsetInfo(
            name=name,
            present=present,
            nft_elements=nft_elements,
            uci_entries=uci_entries,
        )
    return parsed


def discover_openwrt_ipset(section: Mapping[str, IpsetInfo]) -> DiscoveryResult:
    for name in sorted(section):
        yield Service(item=name)


def check_openwrt_ipset(
    item: str,
    params: Mapping[str, Any],
    section: Mapping[str, IpsetInfo],
) -> CheckResult:
    info = section.get(item)
    if info is None:
        return

    if not info.present:
        yield Result(
            state=State.CRIT,
            summary=f"Set '{info.name}' missing from nftables table inet fw4 (UCI entries: {info.uci_entries})",
        )
        return

    yield from check_levels(
        value=info.nft_elements,
        levels_lower=params.get("elements_lower", ("fixed", (10, 1))),
        metric_name="openwrt_ipset_elements",
        label="nftables elements",
        render_func=lambda v: str(int(v)),
    )
    yield Result(state=State.OK, summary=f"UCI entries: {info.uci_entries}")


agent_section_openwrt_ipset = AgentSection(
    name="openwrt_ipset",
    parse_function=parse_openwrt_ipset,
)

check_plugin_openwrt_ipset = CheckPlugin(
    name="openwrt_ipset",
    service_name="OpenWrt ipset %s",
    discovery_function=discover_openwrt_ipset,
    check_function=check_openwrt_ipset,
    check_default_parameters={"elements_lower": ("fixed", (10, 1))},
    check_ruleset_name="openwrt_ipset",
)
