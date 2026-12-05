# Foundation 011 — Block 04 Settings & System

Cumulative source update, NOT an installation image. Supersedes only the generated UI tree at build time. Previous releases 008–010 remain byte-identical. No changes to shared CI, boot image, partition table, recovery or existing sources.

## Implementation

- Settings: 12 searchable sections; live theme, reduced motion and transparency settings shared with Control Center. QSettings uses the shell's HOME (`/run/spyder-shell`) in the current RootFS, so persistence is only within the boot session. No claim of persistence across reboot.
- Device API: read-only Linux `/proc` and `/sys` sampling, per-core CPU utilization from two samples, memory, thermal zones, battery, cpufreq, GPU devfreq (when identifiable), network interfaces, root volume usage, process RSS, hardware-class enumeration and pstore entry count. Counts are not functional tests; unknown values remain unknown. Root volume usage is not total phone storage. RSS is not unique memory usage. Pstore metadata is not a crash diagnosis.
- Brightness: bounded request to a socket-activated root service accepting only the `spyder` uid and integers 5–100. Exactly one identifiable backlight required, nonzero brightness, readback verification. No arbitrary commands, path input, shell or block-device writes. On the read-only sysfs from Block 008, control remains disabled; a validated future platform policy must provide write access. No global remount is performed.
- System: navigation to CPU, Memory, Graphics, Thermal, Battery, Storage, Processes, Hardware diagnostics and System logs. Bounded 30-sample CPU history and 5-second active sampling, pause and manual refresh. Original Rust HAL is retained for baseline dashboard metrics. New reads run asynchronously via QProcess.
- Wi-Fi pairing, Bluetooth pairing, airplane mode, sound/vibration control, automatic brightness, display timeout, authentication, encryption/verified boot, app permission manager, locale/timezone control, advanced accessibility and OTA remain unimplemented or unverified. Do not label these as working. No raw crash logs, frame rate or GPU usage fabricated. No network credentials collected.

## Build contract

From merged repo root, generate an isolated stage using `python3 experience/foundation-011/tools/stage_apps.py . /tmp/spyder-apps-011` (new external destination). It verifies every 010 manifest file before invoking the earlier stage. Use `experience/foundation-011/Dockerfile` for the eventual ARM64 Buildx pipeline, `--target smoke` first, then `--target artifacts`. The smoke test now requires navigation through Settings Display and System Processor and back to Home, in addition to the existing frame and telemetry checks. Smoke is not a physical touch/GPU test. No change to shared workflow. The final release must make smoke a required predecessor to artifact export; this source update does not modify shared CI.

## Reproduce checks

```
python3 experience/foundation-011/tests/test_device.py
node experience/foundation-011/tests/model.test.js
python3 experience/foundation-011/tests/test_stage.py
```

Python tests write only temporary fixture files; host snapshot is read-only. Qt SDK, Docker and ARM64 runtime unavailable in current environment; CMake configuration attempted and blocked by missing Qt6Config.cmake. C++/QML compile, ARM64 image, systemd service activation, actual backlight, touch and GPU remain unverified. Do not flash 011; no boot container in this update. Previous physical Candidate 007 result does not validate Candidate 008 or Foundation shell.
