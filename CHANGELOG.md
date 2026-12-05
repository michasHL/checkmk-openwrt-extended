# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.1] - 2026-12-05

### Fixed
- `mk_openwrt_extended` now matches the `FIRMWARE` status field with `awk` instead of `grep`, so a failed `owut versions` lookup uses the 30 minute error cache instead of the 6 hour normal cache.
- `OpenWrt Firmware` and `OpenWrt Packages` now parse and compare OpenWrt versions numerically (`X.Y.Z` and `X.Y.Z-rcN`). Non-release builds such as `SNAPSHOT` and releases newer than the latest stable release report OK and no longer suppress package update alerts.

## [1.0.0] - 2026-12-04

First public release.

### Added
- POSIX shell agent plugin `mk_openwrt_extended` for BusyBox `ash`, with sections `openwrt_wifi`, `openwrt_ipset` and `openwrt_updates`.
- Check plugins `OpenWrt Wi-Fi <iface>`, `OpenWrt ipset <name>`, `OpenWrt Firmware` and `OpenWrt Packages` for Checkmk 2.4+ (`cmk.agent_based.v2`, `cmk.rulesets.v1`, `cmk.graphing.v1`), with Setup rulesets, metrics, graphs, perfometers and check manual pages.
- Cached `owut` firmware and `apk`/`opkg` package update checks, with package alerts suppressed while a newer firmware release is available.
- `examples/install-on-openwrt.sh`, which installs the agent and plugin, keeps them across sysupgrade, and authorizes a forced-command SSH key.
- `examples/openwrt_extended.cfg.example` with all plugin settings and their defaults.
- CI with lint, unit tests, a deterministic MKP build, and a verification step that installs the package in a Checkmk 2.4 container.

WireGuard is not part of this package. Use the upstream [`wireguard` MKP](https://github.com/HeinleinSupport/check_mk_extensions/tree/cmk2.5/wireguard) from HeinleinSupport, version 2.1.0 or later, which runs on OpenWrt.
