#!/bin/sh
# Local engineering command only. No automatic activation, no remote trigger.
# Never invokes mem/deep, touches PMIC registers or disables watchdogs.
set -eu
umask 077
PATH=/usr/sbin:/usr/bin:/sbin:/bin; export PATH
has_token() { case " $1 " in *" $2 "*) return 0;; *) return 1;; esac; }
uint() { case "$1" in ''|*[!0-9]*) return 1;; esac; [ "${#1}" -le 10 ]; }
battery_ok() { uint "$1" && uint "$2" && [ "$1" -ge 50 ] && [ "$1" -le 100 ] && [ "$2" -ge 100 ] && [ "$2" -le 350 ] && [ "$3" = Good ]; }
readval() { cat "$1" 2>/dev/null || true; }
refuse() { printf 'Sleep015 blocked: %s\n' "$*" >&2; exit 1; }
mode=${1:-probe}
[ "$#" -le 1 ] || refuse 'unexpected arguments'
case "$mode" in probe|devices|s2idle) ;; *) refuse 'unsupported mode';; esac
release=$(uname -r)
boot=$(readval /proc/sys/kernel/random/boot_id)
state=$(readval /sys/power/state)
mem=$(readval /sys/power/mem_sleep)
if [ "$mode" = probe ]; then
 printf 'kernel=%s\nstate=%s\nmem_sleep=%s\npm_test=%s\n' "$release" "$state" "$mem" "$(readval /sys/power/pm_test)"
 printf 'automatic_suspend=disabled\ndeep_suspend=unapproved\n'
 for p in /sys/class/watchdog/watchdog*/state /sys/class/rtc/rtc*/device/power/wakeup /sys/bus/platform/devices/gpio-keys/power/wakeup; do
  [ -r "$p" ] || continue; printf '%s=%s\n' "$p" "$(readval "$p")"
 done
 exit 0
fi
[ "$(id -u)" = 0 ] || refuse 'local root required'
case "$release" in *-spyder-hardware-015-system-sleep-review|*-spyder-hardware-015-system-sleep-review+) ;; *) refuse 'wrong kernel';; esac
[ -n "$boot" ] || refuse 'boot identity missing'
[ "$(readval /sys/devices/system/cpu/online)" = 0 ] || refuse 'unexpected online CPUs'
has_token "$state" freeze && has_token "$mem" '[s2idle]' || refuse 'freeze unavailable or wrong selection'
has_token "$(readval /sys/power/pm_test)" '[none]' || refuse 'pm_test already active or unavailable'
[ "$(readval /sys/bus/platform/devices/gpio-keys/power/wakeup)" = enabled ] || refuse 'Power wake route not enabled'
# Do not disable a watchdog. Unknown status also fails closed.
watchdogs=0
for p in /sys/class/watchdog/watchdog*; do
 [ -d "$p" ] || continue; watchdogs=$((watchdogs+1))
 [ "$(readval "$p/state")" = inactive ] || refuse 'watchdog active or unknown; validate watchdog suspend handling first'
done
[ "$watchdogs" -gt 0 ] || refuse 'watchdog telemetry absent'
# Driver health is not a load test. Operator must independently verify the battery.
batteries=0
for p in /sys/class/power_supply/*; do
 [ "$(readval "$p/type")" = Battery ] || continue
 batteries=$((batteries+1))
 battery_ok "$(readval "$p/capacity")" "$(readval "$p/temp")" "$(readval "$p/health")" || refuse 'battery telemetry outside engineering range'
 [ "$(readval "$p/status")" = Discharging ] || refuse 'disconnect external power for standalone test'
done
[ "$batteries" = 1 ] || refuse 'ambiguous battery'
# Local root-only, per-boot, per-mode authorization. Never included in the image.
run=/run/spyder-sleep-015; store=/var/lib/spyder-sleep-015
[ ! -L "$run" ] && [ ! -L "$store" ] || refuse 'unexpected symlink'
install -d -m0700 "$run" "$store"
[ "$(stat -c '%u:%a' "$run")" = 0:700 ] && [ "$(stat -c '%u:%a' "$store")" = 0:700 ] || refuse 'unsafe directories'
exec 9>"$run/lock"; flock -n 9 || refuse 'test already active'
approval=$run/approved
[ -f "$approval" ] && [ ! -L "$approval" ] && [ "$(stat -c '%u:%a:%h' "$approval")" = 0:600:1 ] || refuse 'one-shot authorization missing'
[ "$(readval "$approval")" = "$release|$boot|$mode" ] || refuse 'authorization mismatch'
# A real freeze requires a verified same-boot device test and an independent wake alarm.
rtc=; alarm=; pm_changed=0; alarm_changed=0; phase=started; stats=/sys/power/suspend_stats
before_ok=$(readval "$stats/success"); before_fail=$(readval "$stats/fail")
uint "$before_ok" && uint "$before_fail" || refuse 'suspend statistics unavailable'
if [ "$mode" = devices ]; then
 has_token "$(readval /sys/power/pm_test)" devices || refuse 'driver test unsupported'
else
 [ "$(readval "$store/devices-boot")" = "$boot" ] || refuse 'same-boot driver test has not returned cleanly'
 for p in /sys/class/rtc/rtc*; do
  [ -w "$p/wakealarm" ] && [ -r "$p/since_epoch" ] && [ "$(readval "$p/device/power/wakeup")" = enabled ] || continue
  [ -z "$rtc" ] || refuse 'ambiguous wake RTC'; rtc=$p
 done
 [ -n "$rtc" ] || refuse 'no enabled RTC wake alarm'
 [ -z "$(readval "$rtc/wakealarm")" ] || refuse 'existing RTC alarm must be preserved'
 now=$(readval "$rtc/since_epoch"); uint "$now" || refuse 'invalid RTC clock'; alarm=$((now+30))
fi
# Log before mutating sysfs; a reset leaves a durable started record, not a pass.
rm -- "$approval"
if [ -f "$store/last.txt" ]; then cp "$store/last.txt" "$store/previous.txt"; fi
record() {
 { printf 'phase=%s\nmode=%s\nkernel=%s\nboot_id=%s\n' "$phase" "$mode" "$release" "$boot"; printf 'success_before=%s\nfail_before=%s\n' "$before_ok" "$before_fail"; printf 'success_after=%s\nfail_after=%s\n' "$(readval "$stats/success")" "$(readval "$stats/fail")"; printf 'last_failed_dev=%s\nlast_failed_step=%s\nlast_failed_errno=%s\n' "$(readval "$stats/last_failed_dev")" "$(readval "$stats/last_failed_step")" "$(readval "$stats/last_failed_errno")"; } > "$store/last.new" || return 1
 sync -f "$store/last.new" && mv -f "$store/last.new" "$store/last.txt" && sync -f "$store"
}
cleanup() {
 rc=$?; trap - EXIT HUP INT TERM; set +e
 [ "$pm_changed" = 0 ] || { printf 'none\n' > /sys/power/pm_test && has_token "$(readval /sys/power/pm_test)" '[none]' || phase=cleanup-failed; }
 if [ "$alarm_changed" = 1 ]; then
  current=$(readval "$rtc/wakealarm")
  if [ "$current" = "$alarm" ]; then printf '0\n' > "$rtc/wakealarm" || phase=cleanup-failed
  elif [ -n "$current" ]; then phase=cleanup-failed; fi
 fi
 [ "$phase" != started ] || phase=failed
 [ "$rc" = 0 ] && [ "$phase" != cleanup-failed ] || rc=1
 record || rc=1
 if [ "$phase" = returned-device-test ] && [ "$rc" = 0 ]; then
  { printf '%s\n' "$boot" > "$store/devices-boot" && sync -f "$store/devices-boot"; } || { rm -f "$store/devices-boot"; rc=1; }
 fi
 exit "$rc"
}
trap cleanup EXIT; trap 'exit 1' HUP INT TERM
if [ "$mode" = devices ]; then rm -f "$store/devices-boot"; fi
record
if [ "$mode" = devices ]; then
 pm_changed=1; printf 'devices\n' > /sys/power/pm_test
 has_token "$(readval /sys/power/pm_test)" '[devices]' || refuse 'pm_test readback mismatch'
else
 alarm_changed=1; printf '%s\n' "$alarm" > "$rtc/wakealarm"
 [ "$(readval "$rtc/wakealarm")" = "$alarm" ] || refuse 'RTC alarm readback mismatch'
fi
# Abort on a pending wake event; no retry loop, no mem fallback.
count=$(timeout 3 cat /sys/power/wakeup_count) || refuse 'pending wake event'
uint "$count" || refuse 'invalid wakeup counter'
printf '%s\n' "$count" > /sys/power/wakeup_count || refuse 'wakeup race'
printf 'freeze\n' > /sys/power/state || refuse 'kernel suspend returned error'
after_ok=$(readval "$stats/success"); after_fail=$(readval "$stats/fail")
uint "$after_ok" && uint "$after_fail" && [ "$after_ok" -eq "$((before_ok+1))" ] && [ "$after_fail" -eq "$before_fail" ] || refuse 'kernel suspend statistics did not confirm clean return'
if [ "$mode" = devices ]; then phase=returned-device-test; else phase=returned-s2idle-unverified; fi
# Return does not certify electrical sleep, RTC wake or screen/touch recovery.
