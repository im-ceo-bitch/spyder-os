# Device validation / no flashing in Block 01A

Run `python3 tools/device_audit.py --output starlte-audit.json` on the Mac with the Galaxy S9 attached and authorized for ADB. Results are from current Android, not the future OS; missing permissions are evidence gaps, not a reason to root. Check target model and bootloader state. Next review exact boot chain, stock restoration artifacts, partition layout, DTB, GPU/display, charging, Wi-Fi firmware and suspend support. Do not unlock or flash in this block. Bootloader unlock can erase data.

## Physical acceptance

Use only the actual Spyder OS image with immutable build ID on the designated target. Store raw logs separately with test conditions. `acceptance.py` evaluates a manually populated measurement summary; it does not authenticate measurements or collect the data itself. `devices/starlte/acceptance-template.json` deliberately contains nulls. Run:

```sh
python3 tools/acceptance.py devices/starlte/acceptance-template.json
```

Expected result for untouched template: blocked (exit 1).

- Memory: after 10 min settled idle, UI open, default services, record 60 samples and enter worst used memory (MemTotal - MemAvailable). Target <=500 MiB (working interpretation of 500 MB requirement, confirm unit before final release).
- Display: 60 Hz target, measure presented frames over repeated scrolling/transitions, 10 min, not a UI timer. Aim for 60 FPS; provisional gate mean >=59.5 FPS and p99 <=20 ms; record missed frames, panel refresh and trace. No fake FPS field in shell.
- Deep sleep: unplugged, display off, no USB cable, controlled radios and comparable ambient conditions, >=8 hours. Record battery percentage-point drop and elapsed hours, verify actual suspend-to-RAM with kernel suspend/resume counters and wake reason logs. Target <=0.5 percentage points/hour. Repeated runs recommended; charge-counter/power instrumentation preferred over integer battery gauge.
- CPU scaling and idle: record cpufreq policy transitions and cpuidle residency; GPU runtime PM: record actual idle power state and resume. Never disable thermal protection.
- Wake / display / Wi-Fi: repeated suspend/resume cycles (initial target 100), test touch and Wi-Fi reconnect without reboot. Confirm display really powers down. Charging: observe normal charge and discharge with known-good charger. Thermal: verify sensor validity, passive/active throttling, stable temperatures under ordinary stress, no kernel warnings or runaway. These booleans must be backed by logs, not simply set true.
- Final boot and recovery: reproducible build, restore strategy proven, no data loss or uncontrolled writes; assess kernel security, firmware licensing and update integrity. These release gates are additional to the numeric checker.

## Current verification status

Python tooling and archive structure can be checked in this environment. Rust and Qt builds require toolchains not installed here. No S9 access, no boot test, no performance or battery measurements. Do not report 0.1 as release-ready based on a host run or fixture test.
