#!/usr/bin/env bash
set -euo pipefail
mkdir "$RUNNER_TEMP/major-review"
/usr/bin/python3 core/rust-stage1/tools/smoke.py core/rust-stage1/target/release/spyder-native-runtime
/usr/bin/python3 updates/rust-stage4/tools/smoke.py updates/rust-stage4/target/release/spyder-update-review
/usr/bin/python3 -m unittest discover -s updates/release-009/tests -p "test_*.py"
/usr/bin/python3 -m unittest discover -s integration/hardware-011/tests -p "test_*.py"
/usr/bin/python3 -m unittest discover -s integration/hardware-012/tests -p "test_*.py"
/usr/bin/python3 -m unittest discover -s integration/display-013/tests -p "test_*.py"
/usr/bin/python3 -m unittest discover -s integration/cpu-014/tests -p "test_*.py"
/usr/bin/python3 -m unittest discover -s integration/sleep-015/tests -p "test_*.py"
/usr/bin/python3 updates/release-009/tests/smoke_rust.py updates/rust-stage4/target/release/spyder-update-review > "$RUNNER_TEMP/major-review/ota-009-smoke.txt"
xvfb-run -a /usr/bin/python3 core/rust-stage3/tools/check_shaders.py > "$RUNNER_TEMP/major-review/shader-validation.json"
xvfb-run -a core/rust-stage3/target/release/spyder-experience-preview --smoke "$RUNNER_TEMP/major-review/scenes" > "$RUNNER_TEMP/major-review/graphics-smoke.txt"
SDL_VIDEO_X11_FORCE_EGL=1 xvfb-run -a core/activation-001/target/release/spyder-native-shell --smoke "$RUNNER_TEMP/major-review/activation-scenes" > "$RUNNER_TEMP/major-review/activation-graphics-smoke.txt"
mkdir "$RUNNER_TEMP/major-review/bin"
cp core/rust-stage1/target/release/spyder-native-runtime core/rust-stage3/target/release/spyder-experience-preview updates/rust-stage4/target/release/spyder-update-review "$RUNNER_TEMP/major-review/bin/"
cp core/activation-001/target/release/spyder-native-shell core/activation-001/target/release/spyder-shell-supervisor "$RUNNER_TEMP/major-review/bin/"
cp core/activation-001/target/release/spyder-framebuffer-shell core/activation-002/target/release/spyder-device-lifecycle "$RUNNER_TEMP/major-review/bin/"
cp integration/activation-002/collect-device-evidence.sh "$RUNNER_TEMP/major-review/"
cp integration/activation-002/README.ru.md "$RUNNER_TEMP/major-review/DEVICE-ACCEPTANCE.ru.md"
cp integration/hardware-004/README.ru.md "$RUNNER_TEMP/major-review/HARDWARE-004.ru.md"
cp integration/major-stage4/REVIEW-ONLY.txt "$RUNNER_TEMP/major-review/"
/usr/bin/python3 integration/major-stage4/audit.py > "$RUNNER_TEMP/major-review/source-audit.json"
(cd "$RUNNER_TEMP/major-review" && sha256sum bin/* > SHA256SUMS)
