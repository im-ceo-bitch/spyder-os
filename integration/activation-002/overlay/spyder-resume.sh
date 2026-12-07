#!/bin/sh
# systemd-sleep runs this after returning from the kernel; not proof of deep sleep.
set -eu
[ "${1:-}" = post ] && [ "${2:-}" = suspend ] || exit 0
[ -d /run/spyder-device ] || exit 0
umask 077
cat /proc/sys/kernel/random/boot_id /proc/uptime > /run/spyder-device/resume-event.new
mv -f /run/spyder-device/resume-event.new /run/spyder-device/resume-event
