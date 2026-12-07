<p align="right">
  <img src="docs/images/icon.png" alt="openwrt_extended icon" width="80" height="80">
</p>

# `openwrt_extended` for Checkmk

This extension monitors OpenWrt routers and access points and reports Wi-Fi radios and associated clients, firewall4 nftables ipsets, and available firmware (owut) and package (apk/opkg) updates as native Checkmk 2.4+ and 2.5+ services. It includes Setup rulesets, graphs, perfometers, and a BusyBox-compatible POSIX shell agent plugin.

> Community extension, not supported by Checkmk GmbH. Licensed under [GNU GPLv2](LICENSE).

## Compatibility

| Requirement | Supported versions |
| :--- | :--- |
| Checkmk | 2.4.0+, 2.5.0+ (Raw, Enterprise, Cloud) |
| Checkmk plugin APIs | `cmk.agent_based.v2`, `cmk.rulesets.v1`, `cmk.graphing.v1` |
| Target system | OpenWrt 24.10 (`opkg`) and 25.12+ (`apk`) with the Checkmk OpenWrt agent. Each section needs its tool: `iwinfo` for Wi-Fi, `uci` + `nft` (firewall4) for ipsets, `owut` for firmware releases |

## Monitored services

| Service | Data source | Metrics and graphs | Setup ruleset |
| :--- | :--- | :--- | :--- |
| `OpenWrt Wi-Fi <iface>` | `iwinfo <iface> info` and `assoclist` | Associated clients, signal, noise, Tx power, bit rate (RF graph, client perfometer) | `OpenWrt Wi-Fi radio` |
| `OpenWrt ipset <name>` | UCI `firewall.*=ipset` sections and `nft list set` | nftables element count (perfometer) | `OpenWrt firewall4 nftables ipset` |
| `OpenWrt Firmware` | `/etc/openwrt_release` and `owut versions` | None | `OpenWrt Firmware (owut)` |
| `OpenWrt Packages` | `apk list --upgradable` (25.12+) or `opkg list-upgradable` (24.10) | Upgradable package count (perfometer) | `OpenWrt Packages (apk/opkg)` |

The service details show the ESSID, channel, frequency and HT mode for each radio, and up to five upgradable package names.

For WireGuard tunnels and peers, use the [`wireguard` MKP from HeinleinSupport/check_mk_extensions](https://github.com/HeinleinSupport/check_mk_extensions/tree/cmk2.5/wireguard). Version 2.1.0 and later ship a POSIX `/bin/sh` agent plugin that runs on stock OpenWrt.

## Installation

### 1. Install the `.mkp` on Checkmk

Download the latest `.mkp` from [GitHub Releases](https://github.com/michasHL/checkmk-openwrt-extended/releases) or [Checkmk Exchange](https://exchange.checkmk.com/).

From the CLI as the Checkmk site user (`omd su <site>`):

```bash
mkp add openwrt_extended-1.0.1.mkp
mkp enable openwrt_extended 1.0.1
omd reload apache
```

In the Web UI, open Setup, then Maintenance, then Extension packages. Upload `openwrt_extended-1.0.1.mkp`, enable it, and activate changes.

### 2. Create an SSH key for Checkmk

The OpenWrt agent has no listener of its own. Checkmk pulls it over SSH with a key that can only run the agent. As the site user, create a dedicated key:

```bash
ssh-keygen -t ed25519 -N '' -f ~/.ssh/id_openwrt -C checkmk@<site>
```

### 3. Install the agent, plugin and key on OpenWrt

OpenWrt has no Checkmk agent package, so take the agent from your Checkmk site. Both files must be executable and listed in `/etc/sysupgrade.conf`, or a firmware upgrade removes them.

| File on the Checkmk site | Destination on OpenWrt |
| :--- | :--- |
| `~/share/check_mk/agents/check_mk_agent.openwrt` | `/usr/bin/check_mk_agent` |
| `~/local/share/check_mk/agents/plugins/mk_openwrt_extended` | `/usr/lib/check_mk_agent/plugins/mk_openwrt_extended` |
| `~/.ssh/id_openwrt.pub` | a forced-command line in `/etc/dropbear/authorized_keys` |

[`examples/install-on-openwrt.sh`](examples/install-on-openwrt.sh) installs all three. It only changes what differs, so you can run it again after you update the MKP. Copy the files with your normal admin login, not the new key:

```sh
# From the Checkmk server
scp -O ~<site>/share/check_mk/agents/check_mk_agent.openwrt \
       ~<site>/local/share/check_mk/agents/plugins/mk_openwrt_extended \
       ~<site>/.ssh/id_openwrt.pub \
       install-on-openwrt.sh root@192.0.2.1:/tmp/
# On the OpenWrt device
sh /tmp/install-on-openwrt.sh /tmp/check_mk_agent.openwrt /tmp/mk_openwrt_extended /tmp/id_openwrt.pub
```

To do it by hand on the device:

```sh
cp /tmp/check_mk_agent.openwrt /usr/bin/check_mk_agent
chmod 0755 /usr/bin/check_mk_agent
mkdir -p /usr/lib/check_mk_agent/plugins
cp /tmp/mk_openwrt_extended /usr/lib/check_mk_agent/plugins/mk_openwrt_extended
chmod 0755 /usr/lib/check_mk_agent/plugins/mk_openwrt_extended
cat >> /etc/sysupgrade.conf <<'EOF'
/usr/bin/check_mk_agent
/usr/lib/check_mk_agent/plugins/mk_openwrt_extended
EOF
KEY=$(awk '{print $2; exit}' /tmp/id_openwrt.pub)
AK=/etc/dropbear/authorized_keys
if [ -z "$KEY" ]; then
  echo "No key found in /tmp/id_openwrt.pub" >&2
elif [ -e "$AK" ] && { grep -F -- "$KEY" "$AK"; [ $? -ne 1 ]; }; then
  echo "Key already in $AK, or $AK is unreadable. Nothing added." >&2
else
  echo "command=\"/usr/bin/check_mk_agent\",no-port-forwarding,no-agent-forwarding,no-X11-forwarding,no-pty $(cat /tmp/id_openwrt.pub)" \
    >> "$AK"
fi
```

Stock OpenWrt has no `install` command, so the steps use `cp` and `chmod`. Check that the agent is in place before you add the key line.

The key line restricts the key to the agent: no shell, no forwarding, no pty. dropbear uses the first line that matches a key, so the key must not already be in `authorized_keys`. The block above only adds the line when the key is not there yet. If it prints a matching line, remove that line by hand and run the block again. The install script stops with an error in the same case. dropbear keeps `/etc/dropbear/` across sysupgrade.

### 4. Point Checkmk at the agent

In Checkmk, open Setup, Agents, Other integrations, Individual program call instead of agent access. Create a rule for your OpenWrt hosts with this command line:

```text
ssh -i ~/.ssh/id_openwrt -o BatchMode=yes -o ConnectTimeout=10 -o StrictHostKeyChecking=accept-new root@$HOSTADDRESS$
```

Test it as the site user: `ssh -i ~/.ssh/id_openwrt root@192.0.2.1 | grep '^<<<openwrt_'`. The forced command ignores whatever command you pass and runs the agent.

### 5. Optional agent configuration

Create `/etc/check_mk/openwrt_extended.cfg` from [`examples/openwrt_extended.cfg.example`](examples/openwrt_extended.cfg.example) to change the defaults. Every section is on by default, and a section is skipped when its tool is missing, so most devices need no file at all.

```sh
ENABLE_WIFI=1
ENABLE_IPSET=1
ENABLE_UPDATES=1
IPSET_TABLE="inet fw4"
UPDATES_CACHE_FILE="/var/run/mk_openwrt_updates.cache"
UPDATES_CACHE_MIN=360
UPDATES_ERR_CACHE_MIN=30
```

If you create the file, add `/etc/check_mk/openwrt_extended.cfg` to `/etc/sysupgrade.conf` as well.

The plugin runs as root. Keep `UPDATES_CACHE_FILE` in a directory that only root can write, such as `/var/run`. The plugin ignores a cache file that is a symlink or that another user owns.

### 6. Discover services

Run service discovery in the Web UI under Setup, Hosts, `<host>`, Service configuration, or run it from the CLI:

```bash
cmk -IIv <openwrt-host>
cmk -O
```

## Checkmk UI configuration

The rulesets are under Setup, Services, Service monitoring rules:

- **Networking, OpenWrt Wi-Fi radio.** Matches by Wi-Fi interface, such as `phy0-ap0`.
  - Upper levels on associated clients are off by default and prefill 40 for WARN and 60 for CRIT.
  - Lower levels on associated clients are off by default and prefill 1 for WARN and 0 for CRIT.
  - A radio without stations counts 0 clients. When `iwinfo assoclist` fails or reports "No information available", the client count is UNKNOWN.
- **Networking, OpenWrt firewall4 nftables ipset.** Matches by ipset name, such as `allow_v4`.
  - Minimum number of nftables set elements is off by default and prefills 10 for WARN and 1 for CRIT.
  - A set that is configured in UCI but missing from nftables is always CRIT. Sets with `option enabled '0'` are skipped, because firewall4 does not create them.
- **Operating System, OpenWrt Firmware (owut).** Host rule. Versions are compared numerically (`X.Y.Z` and `X.Y.Z-rcN`). A newer stable OpenWrt release is WARN by default, including when a release candidate can move to the final release. If the newer release is on another release branch, such as 25.12 on a 24.10 device, the service names `owut upgrade --version-to <version>`, because plain `owut upgrade` stays on the installed branch. Non-release builds such as `SNAPSHOT` and releases newer than the latest stable release stay OK and do not suppress package alerts.
- **Operating System, OpenWrt Packages (apk/opkg).** Host rule.
  - Upgradable packages default to 1 for WARN and 50 for CRIT.
  - "Suppress package alerts when a newer firmware release is available" is on by default. A full `owut` sysupgrade brings the packages up to date anyway, so the package service stays OK while the firmware service warns.

## Sample agent output

Run `/usr/lib/check_mk_agent/plugins/mk_openwrt_extended` on the device, or run `cmk -d <host>` on the Checkmk site, to see the raw sections (tab separated):

```text
<<<openwrt_wifi:sep(9):nostrip()>>>
phy0-ap0	ExampleWiFi	1	2.412	HE20	30	-42	-92	54.0	5
phy1-ap0	ExampleGuest	36	5.180	HE160	23	0	-92		0
<<<openwrt_ipset:sep(9)>>>
allow_v4	1	14	15
<<<openwrt_updates:sep(9)>>>
FIRMWARE	25.12.5	25.12.6	ok
PACKAGES	12	ok	curl,ca-bundle
```

| Section | Columns |
| :--- | :--- |
| `openwrt_wifi` | interface, ESSID (tabs replaced by spaces), channel, frequency (GHz), HT mode, Tx power (dBm), signal (dBm), noise (dBm), bit rate (MBit/s), associated clients (empty if unknown) |
| `openwrt_ipset` | ipset name, present in nftables (`1`/`0`), nftables element count, UCI `entry` list items |
| `openwrt_updates` | `FIRMWARE` installed, latest, status (`ok`/`err`); `PACKAGES` upgradable count, status, up to five package names |

## Troubleshooting

- **No services discovered.** Run `/usr/lib/check_mk_agent/plugins/mk_openwrt_extended` on the device and check that it prints `<<<openwrt_...>>>` sections. Check `chmod 0755` on the plugin. From the Checkmk site, verify delivery with `cmk -d <host> | grep -A 10 '<<<openwrt_'` and test discovery with `cmk -IIv --detect-plugins=openwrt_wifi,openwrt_ipset,openwrt_firmware,openwrt_packages <host>`.
- **A section is missing.** Each section is skipped when its tool is not installed: `iwinfo` for Wi-Fi, `uci` and `nft` for ipsets. The ipset section also needs at least one enabled `config ipset` in `/etc/config/firewall`. A different firewall table can be set with `IPSET_TABLE`.
- **`OpenWrt Firmware` shows no latest release.** Install `owut` (`apk add owut` or `opkg install owut`) and check that the device can reach the OpenWrt sysupgrade server: `owut versions`.
- **Update results look old.** Firmware and package checks are cached in `/var/run/mk_openwrt_updates.cache` for 360 minutes (30 minutes after an error). Delete the file to refresh on the next agent run.
- **Plugin or agent gone after a firmware upgrade.** Add both paths to `/etc/sysupgrade.conf` (installation step 3).
- **SSH asks for a password or prints a banner.** Check that the key line in `/etc/dropbear/authorized_keys` starts with `command="/usr/bin/check_mk_agent"` and that the datasource rule uses `-o BatchMode=yes`.
- **Ruleset missing after `mkp enable`.** Run `omd reload apache` as the site user and reload the Setup page.
- **Check errors or tracebacks.** Run `cmk --debug -nv <host>` and inspect the package with `mkp list` and `mkp inspect openwrt_extended-1.0.1.mkp`.

## Development and contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for Checkmk API rules, local test commands, and pull request requirements. Report security issues through [SECURITY.md](SECURITY.md).

```bash
# Unit tests (no Checkmk installation required)
pytest -v

# Lint and format check
ruff check .
ruff format --check .
shellcheck agents/plugins/mk_openwrt_extended examples/install-on-openwrt.sh

# Build deterministic .mkp archive
python3 build_mkp.py --source-dir . --out-dir dist .
```

## License

Licensed under [GNU General Public License v2.0](LICENSE).
