#!/usr/bin/env bash
set -euo pipefail
/usr/bin/python3 integration/major-stage4/audit.py
/usr/bin/python3 core/rust-stage1/tools/audit.py --check-candidate
/usr/bin/python3 integration/foundation-029/release.py preflight
/usr/bin/python3 core/rust-stage3/tools/audit.py
/usr/bin/python3 security/rust-stage2/tools/audit.py
/usr/bin/python3 security/rust-stage2/tools/reference_check.py
git diff --exit-code -- security/rust-stage2/tests/reference-vector.json
