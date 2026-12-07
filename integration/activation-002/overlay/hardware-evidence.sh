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
 printf '\n-- Sleep and wake --\n'
 for k in state mem_sleep wakeup_count; do
   if [ -r "/sys/power/$k" ]; then printf '%s=' "$k"; cat "/sys/power/$k"; fi
 done
 printf '\n-- Display and GPU --\n'
 ls -l /dev/dri /sys/class/drm /sys/class/graphics 2>/dev/null || true
 for p in /sys/class/graphics/fb*; do
   [ -d "$p" ] || continue
   for k in name virtual_size bits_per_pixel blank; do
     if [ -r "$p/$k" ]; then printf '%s/%s=' "${p##*/}" "$k"; cat "$p/$k"; fi
   done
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
