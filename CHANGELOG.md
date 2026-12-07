# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.1] - 2026-12-07

### Fixed
- `OpenWrt Wi-Fi <iface>` reports 0 clients for a radio without stations. Current `iwinfo` prints nothing for an empty station list, which 1.0.0 treated as a failed query and reported as UNKNOWN. The client count is now UNKNOWN only when `iwinfo assoclist` fails or reports "No information available".

## [1.0.0] - 2026-12-07

First public release.

### Added
- POSIX shell agent plugin `mk_openwrt_extended` for BusyBox `ash`, with sections `openwrt_wifi`, `openwrt_ipset` and `openwrt_updates`.
- Check plugins `OpenWrt Wi-Fi <iface>`, `OpenWrt ipset <name>`, `OpenWrt Firmware` and `OpenWrt Packages` for Checkmk 2.4+ (`cmk.agent_based.v2`, `cmk.rulesets.v1`, `cmk.graphing.v1`), with Setup rulesets, metrics, graphs, perfometers and check manual pages.
- Cached `owut` firmware and `apk`/`opkg` package update checks, with package alerts suppressed while a newer firmware release is available.
- `examples/install-on-openwrt.sh`, which installs the agent and plugin, keeps them across sysupgrade, and authorizes a forced-command SSH key.
- `examples/openwrt_extended.cfg.example` with all plugin settings and their defaults.
- CI with lint, unit tests, a deterministic MKP build, and a verification step that installs the package in a Checkmk 2.4 container.

WireGuard is not part of this package. Use the upstream [`wireguard` MKP](https://github.com/HeinleinSupport/check_mk_extensions/tree/cmk2.5/wireguard) from HeinleinSupport, version 2.1.0 or later, which runs on OpenWrt.

### Changes since the first 1.0.0 build (2026-12-05)

#### Security
- The agent plugin writes the update cache through `mktemp` and ignores a cache file that is a symlink or owned by another user. A local user can no longer make the root-run plugin overwrite a file or report fake update data.
- The default update cache moved from `/tmp/mk_openwrt_updates.cache` to `/var/run/mk_openwrt_updates.cache`, which only root can write.
- The plugin replaces the cache with `mv -T`, so a cache path that is a symlink to a directory no longer receives the file inside that directory.
- `examples/install-on-openwrt.sh` checks every `authorized_keys` line with the Checkmk key, compared by key data rather than comment. It stops when any of them lacks the forced command, because dropbear uses the first matching line.
- CI pins every GitHub Action to a commit SHA and checks out without persisting the token.

#### Fixed
- `OpenWrt ipset` no longer warns about small sets when no rule is set. The minimum element levels are off by default, as the README says.
- Disabled UCI ipsets (`option enabled '0'`) are no longer discovered and reported as CRIT.
- UCI ipset entries with a space, such as `192.0.2.1 443`, count as one entry.
- A tab in a Wi-Fi ESSID no longer shifts the other columns of the `openwrt_wifi` section.
- The Wi-Fi client count includes stations without signal data. When `iwinfo` has no station data or fails, the client count is UNKNOWN instead of 0. The `openwrt_wifi` section uses `nostrip()`, so Checkmk keeps the empty client column.
- A failed `owut versions` or package listing is reported as an error instead of being cached as OK.
- An unreadable `/etc/openwrt_release` or an invalid package count makes the firmware or package service UNKNOWN. An unknown installed release is retried after 30 minutes like other errors.
- `OpenWrt Firmware` names `owut upgrade --version-to <version>` when the newer release is on another release branch.
- `OpenWrt Packages` reports "Package update check failed" for any failed index refresh or package listing.
- The missing-set message for ipsets no longer names `inet fw4` when `IPSET_TABLE` is set to another table.
- The README's manual install steps use `cp` and `chmod`, because stock OpenWrt has no `install` command.
- The README's manual install steps only add the key line when the key is not in `authorized_keys` yet.
- `build_mkp.py` sets the gzip compression level explicitly, so the `.mkp` checksum does not depend on the Python version.
- `shellcheck` in CI also covers `examples/install-on-openwrt.sh`.
