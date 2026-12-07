#!/bin/sh
set -eu
if [ "$#" -eq 1 ]; then
 config=$(systemd-analyze --root="$1" cat-config /etc/systemd/system/spyder-shell.service)
else
 config=$(systemd-analyze cat-config /etc/systemd/system/spyder-shell.service)
fi
last() {
 printf '%s\n' "$config" | awk -v key="$1" 'BEGIN {v=""} /^[[:space:]]*\[/ {s=$0} s=="[Service]" && $0 ~ "^[[:space:]]*" key "=" {sub("^[[:space:]]*" key "=", "");v=$0} END {print v}'
}
[ "$(last WatchdogSec)" = 0 ]
[ "$(last NotifyAccess)" = none ]
[ "$(last RestartSec)" = 15s ]
[ "$(last ExecStart)" = /opt/spyder-major-review/bin/spyder-shell-supervisor ]
printf 'SPYDER_011_SHELL_POLICY_OK\n'
