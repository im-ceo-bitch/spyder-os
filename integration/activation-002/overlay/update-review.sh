#!/bin/sh
# Fixed check/stage commands only. No install or reboot action.
set -eu
op=${1:-}
case "$op" in check|stage) ;; *) exit 2;; esac
state=/run/spyder-update
conf=/etc/spyder-update/config.json
exec 9>/var/lib/spyder-update/operation.lock
flock -n 9 || exit 1
status(){ printf '%s\n' "$1" > "$state/.status.tmp"; chmod 0644 "$state/.status.tmp"; mv -f "$state/.status.tmp" "$state/status"; }
if [ ! -f "$conf" ]; then status not-configured; exit 0; fi
# Don't fill the 2GiB system image; require dedicated staging volume and fixed config location.
if [ "$op" = stage ] && ! mountpoint -q /var/lib/spyder-update/staging; then status storage-required; exit 1; fi
status "${op}-running"
# Previous status never authorizes writing. A killed service may leave running; next check refreshes it.
trap 'status failed' HUP INT TERM
if /opt/spyder-major-review/bin/spyder-update-review "ota-$op" "$conf"; then
  if [ "$op" = check ]; then status available-review; else status staged-review; fi
else
  status failed; exit 1
fi
