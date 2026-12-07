#!/usr/bin/env python3
# Copyright (C) 2026 Michael Kranz <michasHL> - License: GNU General Public License v2
"""Unit tests for the openwrt_extended Checkmk MKP."""

from __future__ import annotations

import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import time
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

    def test_tab_in_essid_and_missing_client_data(self) -> None:
        raw = [
            ["phy0-ap0", "Ex", "ample", "1", "2.412", "HE20", "30", "-42", "-92", "54.0", "5"],
            ["phy1-ap0", "Guest", "36", "5.180", "HE160", "23", "0", "-92", "", ""],
            ["phy2-ap0", "Stripped", "36", "5.180", "HE160", "23", "0", "-92", ""],
        ]
        section = openwrt_wifi.parse_openwrt_wifi(raw)
        self.assertEqual(section["phy0-ap0"].essid, "Ex ample")
        self.assertEqual(section["phy0-ap0"].clients, 5)
        self.assertEqual(section["phy0-ap0"].bitrate_mbps, 54.0)

        res = list(openwrt_wifi.check_openwrt_wifi("phy1-ap0", {}, section))
        self.assertIn(State.UNKNOWN, [r.state for r in res if isinstance(r, Result)])
        self.assertNotIn("openwrt_wifi_clients", [m.name for m in res if isinstance(m, Metric)])
        self.assertIsNone(section["phy2-ap0"].clients)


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

    def test_element_levels_only_apply_with_a_rule(self) -> None:
        section = openwrt_ipset.parse_openwrt_ipset([["small", "1", "2", "2"]])
        params = dict(openwrt_ipset.check_plugin_openwrt_ipset.check_default_parameters)
        res = list(openwrt_ipset.check_openwrt_ipset("small", params, section))
        self.assertTrue(all(r.state == State.OK for r in res if isinstance(r, Result)))

        res = list(
            openwrt_ipset.check_openwrt_ipset(
                "small", {"elements_lower": ("fixed", (10, 1))}, section
            )
        )
        self.assertIn(State.WARN, [r.state for r in res if isinstance(r, Result)])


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
        self.assertTrue(fw[0].summary.endswith("(owut upgrade)"))

        # Suppressed while firmware is outdated
        pkg = list(
            openwrt_updates.check_openwrt_packages(
                {"suppress_when_firmware_outdated": True}, section
            )
        )
        self.assertTrue(all(r.state == State.OK for r in pkg if isinstance(r, Result)))

    def test_firmware_cross_branch_upgrade_names_version(self) -> None:
        section = openwrt_updates.parse_openwrt_updates([["FIRMWARE", "24.10.5", "25.12.6", "ok"]])
        fw = list(openwrt_updates.check_openwrt_firmware({}, section))
        self.assertEqual(fw[0].state, State.WARN)
        self.assertIn("owut upgrade --version-to 25.12.6", fw[0].summary)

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

    def test_firmware_newer_than_latest_ok_and_packages_not_suppressed(self) -> None:
        raw = [
            ["FIRMWARE", "25.12.7", "25.12.6", "ok"],
            ["PACKAGES", "3", "ok", "curl,openssl,ca-bundle"],
        ]
        section = openwrt_updates.parse_openwrt_updates(raw)
        fw = list(openwrt_updates.check_openwrt_firmware({}, section))
        self.assertEqual(fw[0].state, State.OK)
        self.assertIn("newer than the latest stable release", fw[0].summary)

        pkg = list(openwrt_updates.check_openwrt_packages({}, section))
        self.assertIn(State.WARN, [r.state for r in pkg if isinstance(r, Result)])

    def test_firmware_numeric_version_compare(self) -> None:
        raw = [
            ["FIRMWARE", "25.12.10", "25.12.9", "ok"],
            ["PACKAGES", "3", "ok", "curl,openssl,ca-bundle"],
        ]
        section = openwrt_updates.parse_openwrt_updates(raw)
        fw = list(openwrt_updates.check_openwrt_firmware({}, section))
        self.assertEqual(fw[0].state, State.OK)
        self.assertIn("newer than the latest stable release", fw[0].summary)

        pkg = list(openwrt_updates.check_openwrt_packages({}, section))
        self.assertIn(State.WARN, [r.state for r in pkg if isinstance(r, Result)])

    def test_firmware_rc_is_outdated_against_final(self) -> None:
        raw = [
            ["FIRMWARE", "25.12.0-rc2", "25.12.0", "ok"],
            ["PACKAGES", "3", "ok", "curl,openssl,ca-bundle"],
        ]
        section = openwrt_updates.parse_openwrt_updates(raw)
        fw = list(openwrt_updates.check_openwrt_firmware({}, section))
        self.assertEqual(fw[0].state, State.WARN)

        pkg = list(openwrt_updates.check_openwrt_packages({}, section))
        self.assertTrue(all(r.state == State.OK for r in pkg if isinstance(r, Result)))

    def test_firmware_snapshot_is_ok_and_packages_not_suppressed(self) -> None:
        for installed in ("SNAPSHOT", "25.12-SNAPSHOT"):
            with self.subTest(installed=installed):
                raw = [
                    ["FIRMWARE", installed, "25.12.6", "ok"],
                    ["PACKAGES", "3", "ok", "curl,openssl,ca-bundle"],
                ]
                section = openwrt_updates.parse_openwrt_updates(raw)
                fw = list(openwrt_updates.check_openwrt_firmware({}, section))
                self.assertEqual(fw[0].state, State.OK)
                self.assertIn("not a release build", fw[0].summary)

                pkg = list(openwrt_updates.check_openwrt_packages({}, section))
                self.assertIn(State.WARN, [r.state for r in pkg if isinstance(r, Result)])

    def test_firmware_and_package_error_paths(self) -> None:
        raw = [
            ["FIRMWARE", "25.12.6", "", "err"],
            ["PACKAGES", "0", "err", ""],
        ]
        section = openwrt_updates.parse_openwrt_updates(raw)
        fw = list(openwrt_updates.check_openwrt_firmware({}, section))
        self.assertEqual(fw[0].state, State.UNKNOWN)
        self.assertIn("owut versions failed", fw[0].summary)

        pkg = list(openwrt_updates.check_openwrt_packages({}, section))
        self.assertEqual(pkg[0].state, State.UNKNOWN)
        self.assertIn("Package update check failed", pkg[0].summary)

    def test_invalid_package_count_and_unknown_installed_release(self) -> None:
        raw = [
            ["FIRMWARE", "unknown", "25.12.6", "ok"],
            ["PACKAGES", "N/A", "ok", ""],
        ]
        section = openwrt_updates.parse_openwrt_updates(raw)
        fw = list(openwrt_updates.check_openwrt_firmware({}, section))
        self.assertEqual(fw[0].state, State.UNKNOWN)

        pkg = list(openwrt_updates.check_openwrt_packages({}, section))
        self.assertEqual(pkg[0].state, State.UNKNOWN)


class TestAgentPluginUpdatesCache(unittest.TestCase):
    PLUGIN = REPO_ROOT / "agents" / "plugins" / "mk_openwrt_extended"

    def _run_plugin(
        self,
        cache_content: str,
        age_minutes: int,
        apk_list_exit: int = 0,
        cache_is_symlink: bool = False,
        cache_links_to_dir: bool = False,
    ) -> tuple[str, str, bool]:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            conf_dir = tmp_path / "conf"
            bin_dir = tmp_path / "bin"
            conf_dir.mkdir()
            bin_dir.mkdir()

            cache_file = tmp_path / "updates.cache"
            marker_file = tmp_path / "stub_called"

            if cache_links_to_dir:
                victim_dir = tmp_path / "victim_dir"
                victim_dir.mkdir()
                cache_file.symlink_to(victim_dir)
            elif cache_is_symlink:
                victim = tmp_path / "victim"
                victim.write_text(cache_content, encoding="utf-8")
                cache_file.symlink_to(victim)
            else:
                cache_file.write_text(cache_content, encoding="utf-8")
                old_ts = time.time() - age_minutes * 60
                os.utime(cache_file, (old_ts, old_ts))

            (conf_dir / "openwrt_extended.cfg").write_text(
                f'ENABLE_WIFI=0\nENABLE_IPSET=0\nUPDATES_CACHE_FILE="{cache_file}"\n',
                encoding="utf-8",
            )

            owut_stub = bin_dir / "owut"
            owut_stub.write_text(
                f'#!/bin/sh\ntouch "{marker_file}"\necho " 25.12.6 (latest)"\n',
                encoding="utf-8",
            )
            owut_stub.chmod(owut_stub.stat().st_mode | stat.S_IXUSR)

            apk_stub = bin_dir / "apk"
            apk_stub.write_text(
                "#!/bin/sh\n"
                f'touch "{marker_file}"\n'
                'if [ "$1" = "update" ]; then exit 0; fi\n'
                f'if [ "$1" = "list" ]; then echo "curl-8.12.0-r0 x86_64 {{curl}} (MIT)"; exit {apk_list_exit}; fi\n'
                "exit 0\n",
                encoding="utf-8",
            )
            apk_stub.chmod(apk_stub.stat().st_mode | stat.S_IXUSR)

            env = os.environ.copy()
            env["MK_CONFDIR"] = str(conf_dir)
            env["PATH"] = f"{bin_dir}:{env.get('PATH', '/usr/bin:/bin')}"

            proc = subprocess.run(
                ["sh", str(self.PLUGIN)],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            if cache_links_to_dir:
                self.assertEqual(list(victim_dir.iterdir()), [])
                self.assertFalse(cache_file.is_symlink())
            if cache_is_symlink:
                self.assertFalse(cache_file.is_symlink())
                self.assertEqual(victim.read_text(encoding="utf-8"), cache_content)
            return proc.stdout, cache_file.read_text(encoding="utf-8"), marker_file.exists()

    def test_firmware_err_refreshes_after_30_minutes(self) -> None:
        stdout, cache, called = self._run_plugin(
            "FIRMWARE\t25.12.5\t\terr\nPACKAGES\t0\tok\t\n",
            age_minutes=60,
        )
        self.assertTrue(called)
        self.assertIn("FIRMWARE\tunknown\t25.12.6\tok", cache)
        self.assertIn("<<<openwrt_updates:sep(9)>>>", stdout)

    def test_ok_cache_is_reused_within_360_minutes(self) -> None:
        initial = "FIRMWARE\t25.12.6\t25.12.6\tok\nPACKAGES\t0\tok\t\n"
        stdout, cache, called = self._run_plugin(initial, age_minutes=60)
        self.assertFalse(called)
        self.assertEqual(cache, initial)
        self.assertIn("FIRMWARE\t25.12.6\t25.12.6\tok", stdout)

    def test_packages_err_refreshes_after_30_minutes(self) -> None:
        stdout, cache, called = self._run_plugin(
            "FIRMWARE\t25.12.6\t25.12.6\tok\nPACKAGES\t0\terr\t\n",
            age_minutes=60,
        )
        self.assertTrue(called)
        self.assertIn("PACKAGES\t1\tok\tcurl", cache)
        self.assertIn("<<<openwrt_updates:sep(9)>>>", stdout)

    def test_failed_package_listing_is_an_error(self) -> None:
        _stdout, cache, _called = self._run_plugin("", age_minutes=0, apk_list_exit=1)
        self.assertIn("PACKAGES\t0\terr\t", cache)

    def test_symlinked_cache_is_neither_trusted_nor_followed(self) -> None:
        stdout, cache, called = self._run_plugin(
            "FIRMWARE\t25.12.6\t25.12.6\tok\nPACKAGES\t7\tok\tfake\n",
            age_minutes=0,
            cache_is_symlink=True,
        )
        self.assertTrue(called)
        self.assertNotIn("fake", stdout)
        self.assertIn("PACKAGES\t1\tok\tcurl", cache)

    def test_symlink_to_directory_is_replaced(self) -> None:
        _stdout, cache, called = self._run_plugin("", age_minutes=0, cache_links_to_dir=True)
        self.assertTrue(called)
        self.assertIn("PACKAGES\t1\tok\tcurl", cache)

    def test_unknown_installed_release_refreshes_after_30_minutes(self) -> None:
        _stdout, _cache, called = self._run_plugin(
            "FIRMWARE\tunknown\t25.12.6\tok\nPACKAGES\t0\tok\t\n", age_minutes=60
        )
        self.assertTrue(called)


class TestAgentPluginWifiClients(unittest.TestCase):
    PLUGIN = REPO_ROOT / "agents" / "plugins" / "mk_openwrt_extended"

    def _clients(self, assoclist: str, assoclist_exit: int = 0) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            conf_dir = tmp_path / "conf"
            bin_dir = tmp_path / "bin"
            conf_dir.mkdir()
            bin_dir.mkdir()
            (conf_dir / "openwrt_extended.cfg").write_text(
                "ENABLE_IPSET=0\nENABLE_UPDATES=0\n", encoding="utf-8"
            )
            (tmp_path / "assoclist").write_text(assoclist, encoding="utf-8")
            iwinfo_stub = bin_dir / "iwinfo"
            iwinfo_stub.write_text(
                "#!/bin/sh\n"
                "if [ $# -eq 0 ]; then echo 'phy0-ap0  ESSID: \"Test\"'; exit 0; fi\n"
                'if [ "$2" = "info" ]; then echo \'          Channel: 36 (5.180 GHz)  HT Mode: HE80\'; exit 0; fi\n'
                f'if [ "$2" = "assoclist" ]; then cat "{tmp_path / "assoclist"}"; exit {assoclist_exit}; fi\n'
                "exit 0\n",
                encoding="utf-8",
            )
            iwinfo_stub.chmod(iwinfo_stub.stat().st_mode | stat.S_IXUSR)

            env = os.environ.copy()
            env["MK_CONFDIR"] = str(conf_dir)
            env["PATH"] = f"{bin_dir}:{env.get('PATH', '/usr/bin:/bin')}"
            proc = subprocess.run(
                ["sh", str(self.PLUGIN)], env=env, capture_output=True, text=True, check=True
            )
            rows = [line for line in proc.stdout.splitlines() if line.startswith("phy0-ap0\t")]
            self.assertEqual(len(rows), 1)
            return rows[0].split("\t")[9]

    def test_radio_without_stations_has_zero_clients(self) -> None:
        self.assertEqual(self._clients(""), "0")

    def test_no_station_connected_has_zero_clients(self) -> None:
        self.assertEqual(self._clients("No station connected\n"), "0")

    def test_stations_are_counted(self) -> None:
        assoclist = (
            "02:00:00:00:00:01  -62 dBm / -91 dBm (SNR 29)  100 ms ago\n"
            "\tRX: 72.2 MBit/s, MCS 7\n"
            "02:00:00:00:00:02  unknown  200 ms ago\n"
        )
        self.assertEqual(self._clients(assoclist), "2")

    def test_no_information_available_is_unknown(self) -> None:
        self.assertEqual(self._clients("No information available\n"), "")

    def test_failed_query_is_unknown(self) -> None:
        self.assertEqual(self._clients("", assoclist_exit=1), "")


if __name__ == "__main__":
    unittest.main()
