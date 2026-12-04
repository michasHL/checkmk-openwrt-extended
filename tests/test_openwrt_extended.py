#!/usr/bin/env python3
# Copyright (C) 2026 Michael Kranz <michasHL> - License: GNU General Public License v2
"""Unit tests for the openwrt_extended Checkmk MKP."""

from __future__ import annotations

import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tests"))
sys.path.insert(0, str(REPO_ROOT / "cmk_addons_plugins"))

from _cmk_stub import ensure_cmk_v2  # noqa: E402

ensure_cmk_v2()

from cmk.agent_based.v2 import Metric, Result, Service, State  # noqa: E402
from openwrt_extended.agent_based import (  # noqa: E402
    openwrt_ipset,
    openwrt_updates,
    openwrt_wifi,
)


class TestOpenWrtWifi(unittest.TestCase):
    def test_parse_discover_and_check(self) -> None:
        raw = [
            ["phy0-ap0", "CorpWiFi", "1", "2.412", "HE20", "30", "-42", "-92", "54.0", "5"],
            ["phy1-ap0", "Guest", "36", "5.180", "HE160", "23", "0", "-92", "", "0"],
        ]
        section = openwrt_wifi.parse_openwrt_wifi(raw)
        services = list(openwrt_wifi.discover_openwrt_wifi(section))
        self.assertEqual([s.item for s in services], ["phy0-ap0", "phy1-ap0"])

        res = list(openwrt_wifi.check_openwrt_wifi("phy0-ap0", {}, section))
        results = [r for r in res if isinstance(r, Result)]
        metrics = {m.name: m.value for m in res if isinstance(m, Metric)}
        self.assertTrue(all(r.state == State.OK for r in results))
        self.assertEqual(metrics["openwrt_wifi_clients"], 5)
        self.assertEqual(metrics["openwrt_wifi_signal"], -42)

        warn_res = list(
            openwrt_wifi.check_openwrt_wifi(
                "phy0-ap0", {"clients_upper": ("fixed", (4, 10))}, section
            )
        )
        self.assertIn(State.WARN, [r.state for r in warn_res if isinstance(r, Result)])


class TestOpenWrtIpset(unittest.TestCase):
    def test_present_and_missing(self) -> None:
        raw = [
            ["allow_v4", "1", "14", "15"],
            ["broken_set", "0", "0", "5"],
        ]
        section = openwrt_ipset.parse_openwrt_ipset(raw)
        self.assertEqual(
            [s.item for s in openwrt_ipset.discover_openwrt_ipset(section)],
            ["allow_v4", "broken_set"],
        )
        ok_res = list(openwrt_ipset.check_openwrt_ipset("allow_v4", {}, section))
        self.assertTrue(all(r.state == State.OK for r in ok_res if isinstance(r, Result)))

        crit_res = list(openwrt_ipset.check_openwrt_ipset("broken_set", {}, section))
        self.assertEqual(crit_res[0].state, State.CRIT)


class TestOpenWrtUpdates(unittest.TestCase):
    def test_firmware_outdated_suppresses_pkg_warn(self) -> None:
        raw = [
            ["FIRMWARE", "25.12.5", "25.12.6", "ok"],
            ["PACKAGES", "12", "ok", "curl,ca-bundle"],
        ]
        section = openwrt_updates.parse_openwrt_updates(raw)
        self.assertEqual(list(openwrt_updates.discover_openwrt_firmware(section)), [Service()])
        fw = list(openwrt_updates.check_openwrt_firmware({}, section))
        self.assertEqual(fw[0].state, State.WARN)

        # Suppressed while firmware is outdated
        pkg = list(
            openwrt_updates.check_openwrt_packages(
                {"suppress_when_firmware_outdated": True}, section
            )
        )
        self.assertTrue(all(r.state == State.OK for r in pkg if isinstance(r, Result)))

    def test_firmware_current_warns_on_packages(self) -> None:
        raw = [
            ["FIRMWARE", "25.12.6", "25.12.6", "ok"],
            ["PACKAGES", "3", "ok", "curl,openssl"],
        ]
        section = openwrt_updates.parse_openwrt_updates(raw)
        fw = list(openwrt_updates.check_openwrt_firmware({}, section))
        self.assertEqual(fw[0].state, State.OK)

        pkg = list(openwrt_updates.check_openwrt_packages({}, section))
        self.assertIn(State.WARN, [r.state for r in pkg if isinstance(r, Result)])


if __name__ == "__main__":
    unittest.main()
