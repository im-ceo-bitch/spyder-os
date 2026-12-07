#!/bin/sh
set -eu
g=/sys/kernel/config/usb_gadget/spyder-review
cleanup() {
 [ -d "$g" ] || return 0
 printf '\n' > "$g/UDC" 2>/dev/null || true
 rm -f "$g/configs/c.1/acm.usb0"
 rmdir "$g/configs/c.1/strings/0x409" "$g/configs/c.1" "$g/functions/acm.usb0" "$g/strings/0x409" "$g" 2>/dev/null || true
}
case "${1:-}" in
 stop) cleanup; exit 0;;
 start) ;;
 *) exit 2;;
esac
case "$(uname -r)" in *spyder-hardware-005-touch-power-review*|*spyder-hardware-006-cpufreq-review*|*spyder-hardware-007-gpu-review*|*spyder-hardware-013-display-review*|*spyder-hardware-014-cpu-power-review*|*spyder-hardware-015-system-sleep-review*) ;; *) exit 0;; esac
[ -f /etc/spyder-device/usb-diagnostics-enabled ]
# Wait for one controller only; never steal a controller already owned by another gadget.
i=0
while [ "$i" -lt 10 ]; do set -- /sys/class/udc/*; [ "$#" = 1 ] && [ -e "$1" ] && break; i=$((i+1)); sleep 1; done
[ "$#" = 1 ] && [ -e "$1" ] && [ -d /sys/kernel/config/usb_gadget ]
udc=${1##*/}
[ ! -e "$g" ] || exit 1
mkdir "$g"
trap cleanup EXIT
# Linux Foundation composite gadget test identity; never a production VID/PID.
printf '0x1d6b\n' > "$g/idVendor"; printf '0x0104\n' > "$g/idProduct"
mkdir "$g/strings/0x409" "$g/configs/c.1" "$g/configs/c.1/strings/0x409" "$g/functions/acm.usb0"
printf 'Spyder hardware review\n' > "$g/strings/0x409/product"
printf 'Development only\n' > "$g/configs/c.1/strings/0x409/configuration"
ln -s "$g/functions/acm.usb0" "$g/configs/c.1/acm.usb0"
printf '%s\n' "$udc" > "$g/UDC"
trap - EXIT
# No getty, shell, storage gadget or ADB is created.
