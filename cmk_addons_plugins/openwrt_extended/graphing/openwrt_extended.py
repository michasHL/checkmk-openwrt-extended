#!/usr/bin/env python3
# Copyright (C) 2026 Michael Kranz <michasHL> - License: GNU General Public License v2
"""Checkmk graphing v1 definitions (metrics, graphs, perfometers) for openwrt_extended."""

from __future__ import annotations

from cmk.graphing.v1 import Title
from cmk.graphing.v1.graphs import Graph
from cmk.graphing.v1.metrics import (
    AutoPrecision,
    Color,
    DecimalNotation,
    Metric,
    StrictPrecision,
    Unit,
)
from cmk.graphing.v1.perfometers import (
    Closed,
    FocusRange,
    Open,
    Perfometer,
)

UNIT_COUNT = Unit(DecimalNotation(""), StrictPrecision(0))
UNIT_DBM = Unit(DecimalNotation("dBm"), StrictPrecision(0))
UNIT_MBPS = Unit(DecimalNotation("MBit/s"), AutoPrecision(1))

metric_openwrt_wifi_clients = Metric(
    name="openwrt_wifi_clients",
    title=Title("Associated Wi-Fi clients"),
    unit=UNIT_COUNT,
    color=Color.BLUE,
)

metric_openwrt_wifi_signal = Metric(
    name="openwrt_wifi_signal",
    title=Title("Wi-Fi signal"),
    unit=UNIT_DBM,
    color=Color.GREEN,
)

metric_openwrt_wifi_noise = Metric(
    name="openwrt_wifi_noise",
    title=Title("Wi-Fi noise floor"),
    unit=UNIT_DBM,
    color=Color.ORANGE,
)

metric_openwrt_wifi_txpower = Metric(
    name="openwrt_wifi_txpower",
    title=Title("Wi-Fi Tx power"),
    unit=UNIT_DBM,
    color=Color.PURPLE,
)

metric_openwrt_wifi_bitrate = Metric(
    name="openwrt_wifi_bitrate",
    title=Title("Wi-Fi bit rate"),
    unit=UNIT_MBPS,
    color=Color.CYAN,
)

metric_openwrt_ipset_elements = Metric(
    name="openwrt_ipset_elements",
    title=Title("nftables ipset elements"),
    unit=UNIT_COUNT,
    color=Color.CYAN,
)

metric_openwrt_upgradable_packages = Metric(
    name="openwrt_upgradable_packages",
    title=Title("OpenWrt upgradable packages"),
    unit=UNIT_COUNT,
    color=Color.YELLOW,
)

graph_openwrt_wifi_rf = Graph(
    name="openwrt_wifi_rf",
    title=Title("OpenWrt Wi-Fi Signal and Noise"),
    simple_lines=["openwrt_wifi_signal", "openwrt_wifi_noise"],
)

perfometer_openwrt_wifi_clients = Perfometer(
    name="openwrt_wifi_clients",
    focus_range=FocusRange(Closed(0), Open(30)),
    segments=["openwrt_wifi_clients"],
)

perfometer_openwrt_ipset_elements = Perfometer(
    name="openwrt_ipset_elements",
    focus_range=FocusRange(Closed(0), Open(50)),
    segments=["openwrt_ipset_elements"],
)

perfometer_openwrt_upgradable_packages = Perfometer(
    name="openwrt_upgradable_packages",
    focus_range=FocusRange(Closed(0), Open(50)),
    segments=["openwrt_upgradable_packages"],
)
