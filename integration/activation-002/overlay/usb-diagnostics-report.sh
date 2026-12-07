#!/bin/sh
# Engineering-only USB CDC ACM output. No input, commands, logs or identifiers.
set -eu
snapshot() {
    printf 'SPYDER_DIAG_V1 BEGIN\n'
    printf 'kernel=%s\n' "$(uname -r)"
    printf 'uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
    for s in spyder-shell.service spyder-device-lifecycle.service; do
        v=$(timeout 2 systemctl show -p ActiveState --value "$s" 2>/dev/null || true)
        case "$v" in active|inactive|failed|activating|deactivating) ;; *) v=unknown;; esac
        printf '%s=%s\n' "$s" "$v"
    done
    v=$(cat /run/spyder-device/state 2>/dev/null || true)
    case "$v" in awake|wake-display-unverified|screen-dark|blank-requested|wake-failed|suspend-requested|resume-hook-observed|power-action-unverified|power-action-failed|poweroff-requested|reboot-requested|menu|menu-off|menu-restart|diagnostics|input-resync|panel-blank-unavailable|display-stop-failed|menu-unavailable) ;; *) v=unknown;; esac
    printf 'lifecycle=%s\n' "$v"
    panel=missing
    for p in /sys/bus/platform/drivers/s9p-decon/*/spyder_panel_state; do
        [ -r "$p" ] || continue
        v=$(cat "$p" 2>/dev/null || true)
        case "$v" in unobserved|on-fifo-complete|off-fifo-complete|command-failed) panel=$v;; *) panel=unknown;; esac
        break
    done
    printf 'panel_fifo=%s\n' "$panel"
    v=$(sed -n 's/^phase=//p' /var/lib/spyder-sleep-015/last.txt 2>/dev/null || true)
    case "$v" in started|failed|cleanup-failed|returned-device-test|returned-s2idle-unverified) ;; *) v=unknown;; esac
    printf 'sleep015_phase=%s\n' "$v"
    for k in transitions_enabled transition_fault pll_lock_timeouts temp_little; do
        v=$(cat "/sys/module/s9p_cpufreq/parameters/$k" 2>/dev/null || true)
        case "$k:$v" in transition_fault:Y|transition_fault:N|transitions_enabled:Y|transitions_enabled:N) ;; transition_fault:*|transitions_enabled:*) v=unknown;; *) case "$v" in ''|*[!0-9-]*) v=unknown;; esac;; esac
        [ "${#v}" -le 12 ] || v=unknown
        printf 'cpu_%s=%s\n' "$k" "$v"
    done
    touch=0; keys=0
    for d in /sys/class/input/event*/device; do
        [ -d "$d" ] || continue
        v=$(cat "$d/name" 2>/dev/null || true)
        case "$v" in sec_touchscreen|s6sy761|S6SY761*) touch=1;; gpio-keys|gpio_keys) keys=1;; esac
    done
    printf 'touch_name_observed=%s\nkeys_name_observed=%s\n' "$touch" "$keys"
    for d in /sys/class/power_supply/*; do
        [ -d "$d" ] || continue
        [ "$(cat "$d/type" 2>/dev/null || true)" = Battery ] || continue
        for k in capacity temp voltage_now; do
            v=$(cat "$d/$k" 2>/dev/null || true)
            case "$v" in ''|*[!0-9-]*) v=unknown;; esac
            [ "${#v}" -le 12 ] || v=unknown
            printf 'battery_%s=%s\n' "$k" "$v"
        done
        break
    done
    printf 'SPYDER_DIAG_V1 END\n'
}
case "${1:-}" in
    snapshot) snapshot; exit 0;;
    run) ;;
    *) exit 2;;
esac
case "$(uname -r)" in *spyder-hardware-005-touch-power-review*|*spyder-hardware-006-cpufreq-review*|*spyder-hardware-007-gpu-review*|*spyder-hardware-013-display-review*|*spyder-hardware-014-cpu-power-review*|*spyder-hardware-015-system-sleep-review*) ;; *) exit 0;; esac
[ -f /etc/spyder-device/usb-diagnostics-enabled ] || exit 0
# Never open an arbitrary device. Host input is not read or interpreted.
while :; do
    if [ -c /dev/ttyGS0 ]; then
        # A disconnected host or missing DTR must not stall the daemon or boot.
        if timeout -k 1 2 stty -F /dev/ttyGS0 raw -echo 2>/dev/null; then
            timeout -k 1 5 sh -c 'exec /usr/local/lib/spyder/usb-diagnostics-report.sh snapshot > /dev/ttyGS0' 2>/dev/null || true
        fi
    fi
    sleep 5
done
