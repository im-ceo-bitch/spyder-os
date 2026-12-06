#!/bin/sh
# Output is a review-only directory, not a disk image or an installation script.
set -eu
[ "$#" = 2 ] || { echo 'Usage: package.sh COMPILED_BINARY NEW_OUTPUT_DIR' >&2; exit 2; }
base=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ -f "$1" ] && [ -x "$1" ] && [ ! -e "$2" ] || exit 2
bin=$(realpath "$1")
mkdir "$2"
install -Dm755 "$bin" "$2/rootfs-overlay/usr/local/lib/spyder/native/spyder-native-runtime"
for f in "$base"/systemd/*; do install -Dm644 "$f" "$2/rootfs-overlay/etc/systemd/system/$(basename "$f")"; done
cp "$base/docs/INTEGRATION.md" "$2/README.md"
cat > "$2/review-status.json" <<'JSON'
{"schema":1,"stage":"major-stage1","artifact":"uninstalled-runtime-overlay","physical_verified":false,"flash_allowed":false,"default_runtime_replaced":false}
JSON
(cd "$2"; find rootfs-overlay -type f -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
