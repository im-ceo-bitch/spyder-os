# Proposed system interfaces — not implemented or approved

Core Engineering:
- Session v1: authoritative locked/unlocked/unknown, auth available/pending; async requestAuthentication() intent. Only Core can emit successful unlock. Unknown/disconnected must not reveal protected UI. Never expose secret material to QML. Reject stale results and revoke app session on lock.
- Power v1: optional validated battery percentage, visible/active/suspend state; event-driven updates. No polling hardware in QML. Existing monitor snapshot v1 may be adapted by the existing host, after agreement.
- Isolation v1: available/actual mode/pending/error and asynchronous requestIsolation(); mode success only after system acknowledgement. No optimistic claim of protection.
- Motion v1: compositor-owned gesture/transition hooks and performance traces. Experience supplies timing and layout tokens only. Confirm screen locking and global gesture ownership, modal focus, keyboard and touch routing.
- Acceptance: on SM-G960F at 60 Hz, record frame-time distribution, missed presentation deadlines, P95/P99, touch latency, memory and thermal conditions, matched baseline. 16.67 ms budget per refresh; no FPS claim until measured.

Platform Engineering:
- Expose verified hardware capabilities through Core (battery, radio availability, suspend/wake and actual lock security). No UI direct sysfs writes, privilege escalations, firmware or boot modifications.
- Confirm display scaling, cutouts/safe insets, resume behavior and hardware-backed authentication support. If missing, report unsupported; no mock production security.

Version policy: all proposed APIs v1 are requests, not dependencies for the standalone preview. Existing production interfaces must not be changed by this patch.
