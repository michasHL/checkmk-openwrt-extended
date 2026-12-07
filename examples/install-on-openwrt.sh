#!/bin/sh
# Copyright (C) 2026 Michael Kranz <michasHL> - License: GNU General Public License v2
#
# Install the Checkmk OpenWrt agent and the mk_openwrt_extended plugin on an OpenWrt device,
# keep both across sysupgrade, and authorize a forced-command SSH key so the Checkmk site can
# pull agent output without getting a shell. Safe to run again; it only changes what differs.
#
# Copy these files to the device first (for example to /tmp):
#   check_mk_agent.openwrt   from the Checkmk site: ~/share/check_mk/agents/check_mk_agent.openwrt
#   mk_openwrt_extended      from the Checkmk site: ~/local/share/check_mk/agents/plugins/mk_openwrt_extended
#   checkmk.pub              public half of the SSH key the Checkmk site uses
#
# Usage (as root on the OpenWrt device):
#   sh install-on-openwrt.sh /tmp/check_mk_agent.openwrt /tmp/mk_openwrt_extended /tmp/checkmk.pub
set -eu

if [ "$#" -ne 3 ]; then
  echo "Usage: $0 <check_mk_agent.openwrt> <mk_openwrt_extended> <checkmk.pub>" >&2
  exit 1
fi

AGENT_SRC=$1
PLUGIN_SRC=$2
PUBKEY_FILE=$3

AGENT=/usr/bin/check_mk_agent
PLUGIN=/usr/lib/check_mk_agent/plugins/mk_openwrt_extended
KEYS=/etc/dropbear/authorized_keys
SYSUPGRADE=/etc/sysupgrade.conf

install_file() {
  # install_file <src> <dest>
  if ! cmp -s "$1" "$2"; then
    mkdir -p "${2%/*}"
    cp "$1" "$2"
    echo "updated $2"
  fi
  chmod 0755 "$2"
}

keep_on_sysupgrade() {
  grep -qxF "$1" "$SYSUPGRADE" 2>/dev/null || {
    echo "$1" >> "$SYSUPGRADE"
    echo "added $1 to $SYSUPGRADE"
  }
}

install_file "$AGENT_SRC" "$AGENT"
install_file "$PLUGIN_SRC" "$PLUGIN"

# /usr/bin and /usr/lib are not preserved by sysupgrade unless listed here.
keep_on_sysupgrade "$AGENT"
keep_on_sysupgrade "$PLUGIN"

# The key may only run the agent: no shell, no port/agent/X11 forwarding, no pty.
# dropbear keeps /etc/dropbear/authorized_keys across sysupgrade by default.
PUBKEY=$(head -n 1 "$PUBKEY_FILE")
KEY_BLOB=$(printf '%s\n' "$PUBKEY" | awk '{print $2}')
if [ -z "$KEY_BLOB" ]; then
  echo "error: $PUBKEY_FILE does not look like an SSH public key" >&2
  exit 1
fi
OPTIONS="command=\"$AGENT\",no-port-forwarding,no-agent-forwarding,no-X11-forwarding,no-pty"
[ -e "$KEYS" ] || { touch "$KEYS"; chmod 0600 "$KEYS"; }
# Check every active line with this key, ignoring the comment. dropbear uses the first match,
# so any line without exactly these options would give the key more access than the agent.
# Prints "ok" if all lines are restricted, "conflict" if one is not, nothing if the key is absent.
state=$(awk -v blob="$KEY_BLOB" -v opts="$OPTIONS" '
  /^[ \t]*(#|$)/ { next }
  {
    for (i = 1; i <= NF; i++) if ($i == blob) break
    if (i > NF) next
    found = 1
    if (!(i == 3 && $1 == opts)) bad = 1
  }
  END { if (bad) print "conflict"; else if (found) print "ok" }
' "$KEYS")
case "$state" in
  conflict)
    echo "error: this key is in $KEYS with other options; remove those lines and run again" >&2
    exit 1
    ;;
  ok) ;;
  *)
    echo "$OPTIONS $PUBKEY" >> "$KEYS"
    echo "authorized the Checkmk key in $KEYS"
    ;;
esac

echo "Test it: $PLUGIN | head"
