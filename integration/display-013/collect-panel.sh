#!/bin/sh
# Run through adb shell in TWRP. Read-only; no panel command, GPIO or PMIC writes.
set -eu
printf 'DISPLAY_013_PANEL_READONLY\n'
for d in /sys/class/lcd/panel /sys/class/lcd/lcd /sys/class/backlight/* /sys/class/graphics/fb0; do
    [ -d "$d" ] || continue
    printf '\n[%s]\n' "$d"
    for k in lcd_type window_type panel_id type brightness actual_brightness max_brightness bl_power name virtual_size bits_per_pixel modes; do
        [ -r "$d/$k" ] || continue
        printf '%s=' "$k"
        # Bounded read; some vendor attributes may not be implemented in recovery.
        head -c 512 "$d/$k" 2>/dev/null || true
        printf '\n'
    done
done
