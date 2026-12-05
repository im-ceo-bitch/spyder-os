#!/bin/sh
# Deliberate fallback for initial physical bring-up. No display/GPU performance claim.
set -eu
# Only a reviewed system image may select eglfs after real DRM/GPU validation.
profile=linuxfb
if [ -f /etc/spyder-graphics-profile ]; then
    IFS= read -r profile < /etc/spyder-graphics-profile || exit 1
fi
case "$profile" in
    linuxfb)
        if [ ! -c /dev/fb0 ] || [ ! -r /dev/fb0 ] || [ ! -w /dev/fb0 ]; then
            echo 'SPYDER_SHELL:FB_UNAVAILABLE' >&2; exit 3
        fi
        export QT_QPA_PLATFORM=linuxfb:fb=/dev/fb0 QT_QUICK_BACKEND=software
        ;;
    eglfs)
        # Never auto-enable acceleration on the presence of a node alone.
        found=0
        for node in /dev/dri/card*; do
            if [ -c "$node" ] && [ -r "$node" ] && [ -w "$node" ]; then found=1; break; fi
        done
        [ "$found" = 1 ] || { echo 'SPYDER_SHELL:DRM_UNAVAILABLE' >&2; exit 3; }
        export QT_QPA_PLATFORM=eglfs QT_QPA_EGLFS_INTEGRATION=eglfs_kms
        unset QT_QUICK_BACKEND
        ;;
    *) echo 'SPYDER_SHELL:INVALID_PROFILE' >&2; exit 2 ;;
esac
printf 'SPYDER_SHELL:EXEC %s\n' "$profile"
exec /usr/local/lib/spyder/spyder-shell
