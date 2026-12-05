# Foundation Experience 010 — Block 03

Source baseline: GitHub archive `spyder-os-main 2.zip`, commit `286442639ccbcf657801fe85a8e9bfb3b77cede4`; cumulative Blocks 01 (008) and 02 (009). New files only. The ZIP is a source update, not an installation image. No partitions touched.

## UI
- Foundation home has exactly Settings and System; all former app catalog source files remain intact, not installed in the new shell closure.
- Shared Experience 003 Tokens, AppTile, ActionPill, OverlayRow, LockSurface and GlassOverlay; Core 009 stage injects the existing MotionDriver. Application and settings page transitions use the same driver. Default LinuxFB uses opaque materials; GPU effects explicitly opt in via the existing eglfs profile, subject to hardware validation.
- Status bar shows host clock and real battery snapshot; system dashboard reads existing Monitor/HAL. Missing readings remain unavailable. Hardware toggles disabled until Block 04, not simulated. Appearance and motion preferences apply to this session (persistence not implemented). Settings includes search and in-app Qt virtual keyboard; lock screen is a clearly labeled presentation preview and cannot secure the device. Recent entries are navigation history, not background OS tasks. No Android/Google or external apps.
- Edge zone: top downward swipe opens Control; left edge opens side panel at Home, or drives back transition in an application; left-edge back in nested settings page returns to its index. Bottom upward gesture goes Home; long, slow release opens recent panel. Explicit Back/Home/Recent controls available. No global system gesture claim. Splash is a short visual layer once GUI is running, not a bootloader splash.

## Integration
From cumulative source tree:
```
python3 experience/foundation-010/tools/stage_foundation.py . /tmp/spyder-foundation-010
```
Stage outside repo; refuses conflicting upstream main.cpp, CMake, Platform rootfs recipe, launcher, Core motion or Experience 003 guarded entry/overlay. Original files are unchanged. For a compatible ARM64 builder, run from repo root:
```
docker buildx build --platform linux/arm64 -f experience/foundation-010/Dockerfile --target smoke --progress=plain .
docker buildx build --platform linux/arm64 -f experience/foundation-010/Dockerfile --target artifacts --output type=local,dest=./foundation-010-artifacts .
```
Smoke and artifacts are deliberately separate; release acceptance requires both. New recipe stages Qt UI, installs QML dependencies including virtual keyboard and effects, preserves original systemd sandbox, HAL, and image packer. Staged C++ defaults to external installed FoundationMain.qml; old embedded `Main.qml` is retained ONLY for the old frame trace workload. Existing frame-trace output does not measure the new shell. No shared CI changes. The recipe depends on Debian packages and an ARM64 builder; image build and smoke are NOT executed here.

## Testing
```
node --test experience/foundation-010/tests/navigation.test.js
SPYDER_TEST_REPO="$PWD" python3 experience/foundation-010/tests/test_stage.py
```
Qt tests (require actual Qt 6 SDK and QML modules): stage to a temporary directory, copy `tests/tst_foundation.qml` to `tmp/tests/`, copy/symlink staged tree as `tmp/stage/`, then `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software qmltestrunner -input tmp/tests`. For release, execute physical touch, nested page back, overlay cancellation, keyboard, orientation and sleep tests on starlte. Use baseline and actual Foundation workload for frame metrics, not the old card benchmark alone.

## Remaining acceptance
No Qt6 development SDK, Docker, ARM64 graphical rootfs build or physical display available in this environment. Source/staging tests do not validate QML runtime, frame rate, memory, authentication, input devices or boot. Block 04 owns full settings and diagnostics with actual authorized system APIs; Block 05 owns actual performance/power; Block 06 must build complete rootfs, test boot and verify recovery. `flash_allowed:false`.
