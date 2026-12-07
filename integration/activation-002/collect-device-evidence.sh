#!/bin/sh
# Run on the actual device using an available local console/recovery shell only.
# Read-only collector. Does not assume ADB, modify partitions, or dump user data.
set -eu
printf '=== kernel / boot ===\n'; uname -r; cat /proc/cmdline; cat /proc/uptime; cat /proc/sys/kernel/random/boot_id
printf '\n=== input ===\n'; cat /proc/bus/input/devices 2>/dev/null || true
for f in /sys/class/input/event*/device/name; do [ -r "$f" ] && printf '%s: %s\n' "$f" "$(cat "$f")"; done
printf '\n=== display ===\n'; for f in /sys/class/graphics/fb0/mode /sys/class/graphics/fb0/virtual_size /sys/class/graphics/fb0/bits_per_pixel /sys/class/graphics/fb0/blank; do [ -r "$f" ] && printf '%s: %s\n' "$f" "$(cat "$f")"; done
printf '\n=== power ===\n'; for p in /sys/class/power_supply/*; do for k in type online status capacity health voltage_now current_now temp; do f="$p/$k"; [ -r "$f" ] && printf '%s: %s\n' "$f" "$(cat "$f")"; done; done
for f in /sys/power/state /sys/power/mem_sleep /sys/devices/system/cpu/cpufreq/policy*/scaling_governor /sys/devices/system/cpu/cpu*/cpuidle/state*/name; do [ -r "$f" ] && printf '%s: %s\n' "$f" "$(cat "$f")"; done
printf '\n=== services / filtered kernel evidence ===\n'; systemctl --no-pager status spyder-device-lifecycle.service spyder-shell.service 2>/dev/null || true
journalctl -b -u spyder-device-lifecycle.service -u spyder-shell.service --no-pager -n 100 2>/dev/null || true
dmesg 2>/dev/null | grep -Ei 's6sy761|touchscreen|gpio-keys|max77705|max170|fuel.gauge|battery|charger|panfrost|drm|decon|suspend|resume|watchdog|brownout|regulator|ufs.*error' | tail -100 || true
for f in /var/lib/spyder-device/last.txt /var/lib/spyder-device/previous-boot.txt; do [ -r "$f" ] && cat "$f"; done
