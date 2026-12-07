# Context is assembled by the CI script. Base is Foundation 029's validated smoke image.
ARG BASE_IMAGE=spyder-stage4-base:local
FROM ${BASE_IMAGE} AS candidate
RUN test "$(dpkg --print-architecture)" = arm64 && apt-get update && apt-get install -y --no-install-recommends libsdl2-2.0-0 libgl1 libgles2 libegl1 libgbm1 libsodium23 curl ca-certificates kmod util-linux && rm -rf /var/lib/apt/lists/*
COPY bin/ /opt/spyder-major-review/bin/
COPY REVIEW-ONLY.txt /opt/spyder-major-review/REVIEW-ONLY.txt
RUN set -eu; for b in /opt/spyder-major-review/bin/*; do test -x "$b"; ldd "$b" > /tmp/ldd.txt; if grep -q 'not found' /tmp/ldd.txt; then cat /tmp/ldd.txt; exit 1; fi; done; rm /tmp/ldd.txt; dpkg-query -W -f='${Package}\t${Version}\t${Architecture}\n' > /usr/local/lib/spyder/packages.tsv
# Activate the read-only Rust runtime and select the native review shell when device gates pass.
COPY overlay/ /tmp/activation/
RUN set -eux; install -Dm755 /opt/spyder-major-review/bin/spyder-native-runtime /usr/local/lib/spyder/native/spyder-native-runtime; \
    install -Dm644 /tmp/activation/spyder-native-runtime.socket /etc/systemd/system/spyder-native-runtime.socket; \
    install -Dm644 /tmp/activation/spyder-native-runtime-template.service /etc/systemd/system/spyder-native-runtime@.service; \
    install -Dm644 /tmp/activation/activation.conf /etc/systemd/system/spyder-shell.service.d/activation.conf; \
    install -Dm644 /tmp/activation/spyder-shell-mode /etc/spyder-shell-mode; \
    mkdir -p /etc/systemd/system/sockets.target.wants; ln -s ../spyder-native-runtime.socket /etc/systemd/system/sockets.target.wants/spyder-native-runtime.socket; \
    install -Dm644 /tmp/activation/spyder-device-lifecycle.service /etc/systemd/system/spyder-device-lifecycle.service; \
    install -Dm755 /tmp/activation/spyder-resume.sh /usr/lib/systemd/system-sleep/spyder-resume; \
    install -Dm644 /tmp/activation/sleep-015.conf /etc/systemd/sleep.conf.d/99-spyder-review.conf; \
    install -Dm755 /tmp/activation/sleep-015.sh /usr/local/lib/spyder/sleep-015.sh; \
    install -d -m0700 /var/lib/spyder-sleep-015; \
    install -Dm644 /tmp/activation/logind-spyder.conf /etc/systemd/logind.conf.d/90-spyder-device.conf; \
    install -Dm644 /tmp/activation/idle-seconds /etc/spyder-device/idle-seconds; \
    install -Dm644 /tmp/activation/lifecycle-shell.conf /etc/systemd/system/spyder-shell.service.d/lifecycle.conf; \
    sed -i '/^[[:space:]]*WatchdogSec=/d; /^[[:space:]]*NotifyAccess=/d' /etc/systemd/system/spyder-shell.service.d/performance.conf; \
    install -Dm644 /tmp/activation/zz-spyder-supervisor.conf /etc/systemd/system/spyder-shell.service.d/zz-spyder-supervisor.conf; \
    install -Dm644 /tmp/activation/input-report-timer.conf /etc/systemd/system/spyder-input-report.timer.d/lifecycle.conf; \
    mkdir -p /etc/systemd/system/multi-user.target.wants; ln -s ../spyder-device-lifecycle.service /etc/systemd/system/multi-user.target.wants/spyder-device-lifecycle.service; \
    install -Dm644 /tmp/activation/journal-hardware.conf /etc/systemd/journald.conf.d/99-spyder-hardware.conf; \
    install -d -m2755 /var/log/journal; \
    install -Dm755 /tmp/activation/hardware-evidence.sh /usr/local/lib/spyder/hardware-evidence.sh; \
    install -Dm644 /tmp/activation/hardware-evidence.service /etc/systemd/system/spyder-hardware-evidence.service; \
    ln -s ../spyder-hardware-evidence.service /etc/systemd/system/multi-user.target.wants/spyder-hardware-evidence.service; \
    install -Dm755 /tmp/activation/usb-diagnostics.sh /usr/local/lib/spyder/usb-diagnostics.sh; \
    install -Dm644 /tmp/activation/usb-diagnostics.service /etc/systemd/system/spyder-usb-diagnostics.service; \
    install -Dm755 /tmp/activation/usb-diagnostics-report.sh /usr/local/lib/spyder/usb-diagnostics-report.sh; \
    install -Dm644 /tmp/activation/usb-diagnostics-report.service /etc/systemd/system/spyder-usb-diagnostics-report.service; \
    printf 'engineering-read-only\n' > /etc/spyder-device/usb-diagnostics-enabled; \
    ln -s ../spyder-usb-diagnostics-report.service /etc/systemd/system/multi-user.target.wants/spyder-usb-diagnostics-report.service; \
    ln -s ../spyder-usb-diagnostics.service /etc/systemd/system/multi-user.target.wants/spyder-usb-diagnostics.service; \
    install -Dm644 /tmp/activation/spyder-update-template.service /etc/systemd/system/spyder-update@.service; \
    install -Dm755 /tmp/activation/update-review.sh /usr/local/lib/spyder/update-review.sh; \
    install -d -m0700 /etc/spyder-update /var/lib/spyder-update /var/lib/spyder-update/staging; \
    test ! -e /etc/spyder-update/config.json; \
    test ! -e /etc/spyder-device/suspend-approved && test ! -e /etc/spyder-device/poweroff-approved && test ! -e /etc/spyder-device/reboot-approved; \
    rm -f /etc/systemd/system/multi-user.target.wants/spyder-boot-smoke.service; \
    ln -sfn /dev/null /etc/systemd/system/spyder-boot-smoke.service; \
    sh /tmp/activation/verify-shell-config.sh; \
    rm -rf /tmp/activation
# This is still a review-only image; the lock preview is NOT authentication.
FROM candidate AS validate
RUN apt-get update && apt-get install -y --no-install-recommends xvfb xauth && rm -rf /var/lib/apt/lists/*
COPY fixture/ /tmp/fixture/
COPY ipc-smoke.py /tmp/ipc-smoke.py
RUN set -eux; /opt/spyder-major-review/bin/spyder-native-runtime local capabilities; \
    /opt/spyder-major-review/bin/spyder-update-review verify /tmp/fixture/fixture.spu /tmp/fixture/policy.json 150 29; \
    /opt/spyder-major-review/bin/spyder-update-review simulate /tmp/fixture/fixture.spu /tmp/fixture/policy.json 150 29; \
    if /opt/spyder-major-review/bin/spyder-update-review verify /tmp/fixture/tampered.spu /tmp/fixture/policy.json 150 29; then exit 1; fi; \
    LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a /opt/spyder-major-review/bin/spyder-experience-preview --smoke /tmp/scenes; \
    python3 /tmp/ipc-smoke.py; \
    LIBGL_ALWAYS_SOFTWARE=1 SDL_VIDEO_X11_FORCE_EGL=1 xvfb-run -a /opt/spyder-major-review/bin/spyder-native-shell --smoke /tmp/native-scenes; \
    /opt/spyder-major-review/bin/spyder-device-lifecycle --probe; \
    printf 'ACTIVATION_002_CONTAINER_PROBE_OK\n' > /tmp/device-smoke.txt; \
    printf 'ACTIVATION_001_REVIEW_SMOKE_OK\n' > /tmp/activation-smoke.txt; \
    printf 'MAJOR_STAGE4_ARM64_REVIEW_SMOKE_OK\n' > /tmp/major-smoke.txt
FROM candidate AS validated
COPY --from=validate /tmp/major-smoke.txt /opt/spyder-major-review/major-smoke.txt
COPY --from=validate /tmp/activation-smoke.txt /opt/spyder-major-review/activation-smoke.txt
COPY --from=validate /tmp/device-smoke.txt /opt/spyder-major-review/device-smoke.txt
FROM debian:trixie-slim AS packer
RUN apt-get update && apt-get install -y --no-install-recommends e2fsprogs python3 && rm -rf /var/lib/apt/lists/*
COPY --from=validated / /rootfs/
RUN set -eux; rm -f /rootfs/etc/hosts /rootfs/etc/hostname; printf 'spyder-starlte\n' > /rootfs/etc/hostname; printf '127.0.0.1 localhost\n127.0.1.1 spyder-starlte\n::1 localhost ip6-localhost ip6-loopback\n' > /rootfs/etc/hosts; chmod 0644 /rootfs/etc/hosts /rootfs/etc/hostname
COPY package.py /tmp/package.py
RUN python3 /tmp/package.py /rootfs /out
