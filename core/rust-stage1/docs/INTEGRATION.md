# Major update — Stage I / native runtime candidate

This is an **inactive, review-only** userspace overlay, not an installable firmware.
Foundation 029 remains the unchanged default. Never copy this artifact to a block
partition, activate it on the S9, or substitute it for the Foundation 029 image.
There is no flash authorization. Source and executable are separate review artifacts.

## Local / VM review

After Rust CI succeeds, the binary supports:

```
spyder-native-runtime local capabilities
spyder-native-runtime local snapshot
spyder-native-runtime local hardware
spyder-native-runtime local connectivity
spyder-native-runtime local performance
```

`fixture OP ROOT` is a developer-only CLI path. The socket protocol does not
accept a root path, command string, arguments, or mutations. A single ASCII
request `SPYDER/1 OP\n` (max 128 bytes before LF) produces a single UTF-8 JSON
line with `schema`, `ok` and `result` or `error`. No authentication claim beyond
Linux filesystem permissions and the systemd sandbox. The socket is owned by
`spyder` and mode 0600. Root is inherently privileged. No app-specific trust or
permission system is established. Max four connections, service deadline five
seconds, 32 MiB memory cap. Unit files are not enabled in the overlay.

Use the provided binary smoke and Rust tests on a VM/runner before any integration.
`null` means unavailable/not observed; an empty array means the directory was
read successfully and no matching entries found. Node presence cannot certify
GPU acceleration, camera, charging, radio functionality or sensor quality.
CPU tick values are counters; use deltas from same boot, not instant percentages.
The read-only `processes` field contains at most 12 top RSS entries, not commands
or a process-control API. Hardware attributes are kernel strings, not calibrated
measurements. No passwords or chain keys are accepted by this protocol.

The existing Qt/QML client speaks a different protocol and remains unchanged.
Do not remove legacy services until the new UI adapter and control parity pass.
Wi-Fi, Bluetooth, mixer, brightness, input setup and graphics activation are NOT
ported to Rust in this increment. No custom scheduler, driver or power policy
is applied; Linux remains responsible for memory, scheduling and thermal safety.
