#!/bin/sh
set -eu
umask 077
out=/var/lib/spyder-hardware-003
mkdir -p "$out"
# Keep the previous boot and a bounded current snapshot; do not read secrets or raw blocks.
if [ -f "$out/current.txt" ]; then mv -f "$out/current.txt" "$out/previous.txt"; fi
{
 uname -a
 printf '\n-- INPUT --\n'; cat /proc/bus/input/devices || true
 printf '\n-- TOUCH --\n'; for d in /sys/bus/i2c/devices/*-0048; do [ -d "$d" ] || continue; ls -ld "$d/driver"; cat "$d/name" 2>/dev/null || true; done
 printf '\n-- USB --\n'; ls -l /sys/class/udc 2>/dev/null || true
 printf '\n-- POWER --\n'; for d in /sys/class/power_supply/*; do [ -d "$d" ] || continue; printf '%s\n' "${d##*/}"; for k in type status online capacity health voltage_now current_now temp; do if [ -r "$d/$k" ]; then printf '%s=' "$k"; cat "$d/$k"; fi; done; done
 printf '\n-- SLEEP --\n'; cat /sys/power/state /sys/power/mem_sleep 2>/dev/null || true
 printf '\n-- KERNEL --\n'; dmesg 2>/dev/null | tail -n 500 || true
} > "$out/current.new" 2>&1
mv -f "$out/current.new" "$out/current.txt"
# Keep an independent, bounded capability report. A node's presence is not a physical test.
{
 printf 'kernel='; uname -r
 printf '\n-- CPU topology --\n'; cat /sys/devices/system/cpu/online /sys/devices/system/cpu/possible 2>/dev/null || true
 printf '\n-- CPU frequency policies --\n'
 for p in /sys/devices/system/cpu/cpufreq/policy*; do
   [ -d "$p" ] || continue
   printf '%s\n' "${p##*/}"
   for k in scaling_driver scaling_governor scaling_available_governors scaling_min_freq scaling_max_freq scaling_cur_freq; do
     if [ -r "$p/$k" ]; then printf '%s=' "$k"; cat "$p/$k"; fi
   done
 done
 printf '\n-- CPU idle states (CPU0) --\n'
 for p in /sys/devices/system/cpu/cpu0/cpuidle/state*; do
   [ -d "$p" ] || continue
   for k in name disable usage time; do
     if [ -r "$p/$k" ]; then printf '%s/%s=' "${p##*/}" "$k"; cat "$p/$k"; fi
   done
 done
 printf '\n-- CPU014 transition telemetry --\n'
 for k in transitions_enabled transition_fault pll_lock_timeouts temp_little boost idle_floor; do
   p=/sys/module/s9p_cpufreq/parameters/$k
   if [ -r "$p" ]; then printf '%s=' "$k"; cat "$p"; fi
 done
 for d in /sys/devices/system/cpu/cpu[0-9]*/cpuidle/state*; do
   [ -d "$d" ] || continue
   for k in name usage time; do
     if [ -r "$d/$k" ]; then printf '%s/%s=' "$d" "$k"; cat "$d/$k"; fi
   done
 done
 printf '\n-- Sleep and wake --\n' 
 for k in state mem_sleep wakeup_count; do
   if [ -r "/sys/power/$k" ]; then printf '%s=' "$k"; cat "/sys/power/$k"; fi
 done
 printf '\n-- Sleep015 engineering status --\n'
 for p in /sys/power/pm_test /sys/devices/system/cpu/online /sys/class/watchdog/watchdog*/state /sys/class/rtc/rtc*/device/power/wakeup /sys/bus/platform/devices/gpio-keys/power/wakeup; do
   [ -r "$p" ] || continue; printf '%s=' "$p"; cat "$p"; done
 for p in /var/lib/spyder-sleep-015/last.txt /var/lib/spyder-sleep-015/previous.txt; do
   [ -r "$p" ] || continue; printf '%s\n' "$p"; head -c 4096 "$p"; done
 printf '\n-- Suspend statistics --\n'
 for k in success fail failed_freeze failed_prepare failed_suspend failed_suspend_noirq failed_resume failed_resume_noirq last_failed_dev last_failed_errno last_failed_step; do
   if [ -r "/sys/power/suspend_stats/$k" ]; then printf '%s=' "$k"; cat "/sys/power/suspend_stats/$k"; fi
 done
 printf '\n-- Display and GPU --\n'
 ls -l /dev/dri /sys/class/drm /sys/class/graphics 2>/dev/null || true
 for p in /sys/class/graphics/fb*; do
   [ -d "$p" ] || continue
   for k in name virtual_size bits_per_pixel blank; do
     if [ -r "$p/$k" ]; then printf '%s/%s=' "${p##*/}" "$k"; cat "$p/$k"; fi
   done
 done
 printf '\n-- Graphics driver binding --\n'
 for p in /sys/class/drm/renderD* /sys/class/drm/card[0-9]; do
   [ -d "$p" ] || continue
   printf '%s driver=' "${p##*/}"; readlink "$p/device/driver" || true
 done
 for p in /sys/class/devfreq/*; do
   [ -d "$p" ] || continue
   for k in name governor cur_freq min_freq max_freq; do
     if [ -r "$p/$k" ]; then printf '%s/%s=' "${p##*/}" "$k"; cat "$p/$k"; fi
   done
 done
 printf '\n-- Panel DCS FIFO state (not optical or power readback) --\n'
 for p in /sys/bus/platform/drivers/s9p-decon/*/spyder_panel_state; do
   [ -r "$p" ] || continue
   cat "$p"
 done
 printf '\n-- Display backlight interface --\n' 
 for p in /sys/class/backlight/*; do
   [ -d "$p" ] || continue
   for k in type brightness actual_brightness max_brightness bl_power; do
     if [ -r "$p/$k" ]; then printf '%s/%s=' "${p##*/}" "$k"; cat "$p/$k"; fi
   done
 done
 printf '\n-- Service restart counters --\n'
 for unit in spyder-shell.service spyder-device-lifecycle.service; do
   systemctl show "$unit" --property=Id,ActiveState,SubState,NRestarts,Result --no-pager 2>/dev/null || true
 done
 printf '\n-- Thermal zones --\n'
 for p in /sys/class/thermal/thermal_zone*; do
   [ -d "$p" ] || continue
   for k in type temp; do
     if [ -r "$p/$k" ]; then printf '%s/%s=' "${p##*/}" "$k"; cat "$p/$k"; fi
   done
 done
} > "$out/capabilities.new" 2>&1
mv -f "$out/capabilities.new" "$out/capabilities.txt"
