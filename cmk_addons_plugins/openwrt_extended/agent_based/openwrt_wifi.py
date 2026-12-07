#!/usr/bin/env python3
# Copyright (C) 2026 Michael Kranz <michasHL> - License: GNU General Public License v2
"""Checkmk agent_based v2 plugin for OpenWrt Wi-Fi radios and associated clients."""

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
class WifiRadio:
    iface: str
    essid: str
    channel: int | None
    freq_ghz: float | None
    ht_mode: str
    txpower_dbm: int | None
    signal_dbm: int | None
    noise_dbm: int | None
    bitrate_mbps: float | None
    clients: int | None


def _opt_int(val: str) -> int | None:
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _opt_float(val: str) -> float | None:
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def parse_openwrt_wifi(string_table: StringTable) -> dict[str, WifiRadio]:
    parsed: dict[str, WifiRadio] = {}
    for row in string_table:
        if len(row) == 9:
            # Checkmk strips a trailing empty client column unless the section uses nostrip().
            row = [*row, ""]
        if len(row) < 10:
            continue
        if len(row) > 10:
            # Older agents copied tabs in the ESSID verbatim; the last eight columns are fixed.
            row = [row[0], " ".join(row[1:-8]), *row[-8:]]
        iface = row[0].strip()
        if not iface:
            continue
        parsed[iface] = WifiRadio(
            iface=iface,
            essid=row[1].strip() or "unknown",
            channel=_opt_int(row[2]),
            freq_ghz=_opt_float(row[3]),
            ht_mode=row[4].strip(),
            txpower_dbm=_opt_int(row[5]),
            signal_dbm=_opt_int(row[6]),
            noise_dbm=_opt_int(row[7]),
            bitrate_mbps=_opt_float(row[8]),
            clients=_opt_int(row[9]),
        )
    return parsed


def discover_openwrt_wifi(section: Mapping[str, WifiRadio]) -> DiscoveryResult:
    for iface in sorted(section):
        yield Service(item=iface)


def check_openwrt_wifi(
    item: str,
    params: Mapping[str, Any],
    section: Mapping[str, WifiRadio],
) -> CheckResult:
    radio = section.get(item)
    if radio is None:
        return

    parts = [f'ESSID "{radio.essid}"']
    if radio.channel is not None:
        ch_info = f"Ch {radio.channel}"
        if radio.freq_ghz is not None:
            ch_info += f" ({radio.freq_ghz:.3f} GHz"
            if radio.ht_mode:
                ch_info += f", {radio.ht_mode}"
            ch_info += ")"
        parts.append(ch_info)
    if radio.txpower_dbm is not None:
        parts.append(f"Tx {radio.txpower_dbm} dBm")
    if radio.signal_dbm is not None and radio.signal_dbm != 0:
        parts.append(f"Signal {radio.signal_dbm} dBm")
    if radio.noise_dbm is not None:
        parts.append(f"Noise {radio.noise_dbm} dBm")

    yield Result(state=State.OK, summary=", ".join(parts))

    if radio.clients is None:
        yield Result(state=State.UNKNOWN, summary="Clients: iwinfo returned no station data")
    else:
        yield from check_levels(
            value=radio.clients,
            levels_upper=params.get("clients_upper"),
            levels_lower=params.get("clients_lower"),
            metric_name="openwrt_wifi_clients",
            label="Clients",
            render_func=lambda v: str(int(v)),
        )

    if radio.signal_dbm is not None and radio.signal_dbm != 0:
        yield Metric("openwrt_wifi_signal", radio.signal_dbm)
    if radio.noise_dbm is not None:
        yield Metric("openwrt_wifi_noise", radio.noise_dbm)
    if radio.txpower_dbm is not None:
        yield Metric("openwrt_wifi_txpower", radio.txpower_dbm)
    if radio.bitrate_mbps is not None:
        yield Metric("openwrt_wifi_bitrate", radio.bitrate_mbps)


agent_section_openwrt_wifi = AgentSection(
    name="openwrt_wifi",
    parse_function=parse_openwrt_wifi,
)

check_plugin_openwrt_wifi = CheckPlugin(
    name="openwrt_wifi",
    service_name="OpenWrt Wi-Fi %s",
    discovery_function=discover_openwrt_wifi,
    check_function=check_openwrt_wifi,
    check_default_parameters={},
    check_ruleset_name="openwrt_wifi",
)
