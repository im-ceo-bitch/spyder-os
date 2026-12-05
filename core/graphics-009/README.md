# Block 02 — Graphics & Motion Engine / 009

Additive Core engineering package for the supplied snapshot 286442639ccbcf657801fe85a8e9bfb3b77cede4 plus Platform 008. This is not a BOOT image. The existing Qt Quick renderer and FrameTrace are retained; no replacement GPU driver or standalone compositor is introduced. Scope is the motion runtime, safe backend eligibility, and measurement contract; hardware remains unverified.

## Motion

`motion/physics.js` is the normalized, critically damped motion model, with explicit velocity, hysteresis, bounds, interruption and reduced motion. `MotionDriver.qml` drives it via Qt's animation clock, no independent per-frame polling timer. `tools/stage_experience.py REPO NEW_OUTSIDE_DIRECTORY` produces an isolated copy of the actual Experience 003 tree, integrating the driver's drag and settle methods into GlassOverlay, retaining design tokens, route handling and presentation geometry. It checks exact SHA-256 of both affected upstream files and refuses drift. It does not modify the source repository. The future integrated shell must package the staged Experience tree as QML resources (including core-motion/ and relative directory imports) and load its entrypoint. Current production `system/ui/Main.qml` remains unchanged; Block 03 owns that wiring. Global gesture arbitration, app/process security and touch routing still need the integrated shell and physical tests.

## Renderer profiles (explicit, never silent auto-promotion)

- `linuxfb`: Qt software scene graph via `/dev/fb0`, opaque effect fallback. First physical bring-up.
- `drm-software`: Qt LinuxFB with `QT_QPA_FB_DRM=1`; software rendering on DRM dumb buffers, possible page flips/vsync. Requires actual supported dumb buffers.
- `eglfs`: Qt EGLFS/KMS + OpenGL RHI, with Mesa/Panfrost expected on starlte. A connected output and accessible render node are necessary, not sufficient. Actual context creation, driver identity, GPU rendering and touch remain unverified. The launcher does not force atomic KMS, device permissions or clock policies. A software Mesa renderer may still be selected by the stack, so EGLFS alone does not count as acceleration proof.

`python3 tools/graphics_profile.py --profile linuxfb` prints inventory and eligibility. `--launch` execs the fixed installed shell path as the calling service user, never root by design of the existing service. Only in the final integrated image should the launch service be wired to this tool; Block 008 service remains unchanged. Its software flag `--spyder-opaque-effects` is honored by staged Experience; do not treat it as working in the original Main.qml. No changes to system profiles, kernel, permissions or partitions are performed by this package. No automatic fallback on launch failure; recover through reviewed service configuration.

## Verification

From repo root:
```
node --test core/graphics-009/tests/motion.test.js
python3 -m unittest discover -s core/graphics-009/tests -v
# On Qt 6.5+ machine with QtTest QML module and plugins:
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software qmltestrunner -input core/graphics-009/tests/tst_motion.qml
python3 core/graphics-009/tools/stage_experience.py . /tmp/spyder-experience-009
```
Qt test was prepared, not executed here. Python/Node tests cover fixtures and the staged source adaptation, not frame presentation. No Qt SDK, Docker or ARM64 runtime available here.

## Physical acceptance contract

Once kernel + rootfs boots: run inventory as spyder service user; test LinuxFB, then DRM software, then EGLFS explicitly on isolated engineering image. Capture actual GL renderer/driver (reject llvmpipe/softpipe or other CPU rendering as GPU proof), connected display, physical touch routing and modeset/presentation evidence. Reuse existing `spyder-shell --frame-trace <new-file>` 60 s workload, analyze via `frame_metrics.py`; test sustained swipe/scroll/open/close using actual integrated shell in Block 03/06. The existing trace only measures Qt frameSwapped signals, not hardware present timestamps or input-to-photon latency. Require separate physical timing instrumentation and actual panel 60 Hz evidence. Record P50/P95/P99, boundary gaps, estimated missed refreshes, RAM and thermal before/after; matched baseline. Target 60 Hz / 16.67 ms budget, >=59.5 average proxy FPS, P99 <=20 ms, <=1% estimated missed refreshes, max gap <=100 ms. Do not mark release pass on fixture or proxy alone. Do not claim RAM improvement before matched measurements.

Qt reference: https://doc.qt.io/qt-6.5/embedded-linux.html ; https://doc.qt.io/qt-6/embedded-linux.html ; https://doc.qt.io/qt-6/qtquick-visualcanvas-scenegraph.html .
