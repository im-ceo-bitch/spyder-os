# ARM64 Foundation root filesystem recipe, separate from the Samsung BOOT image.
# Build with Docker Buildx --platform linux/arm64. Does not access block devices.
FROM debian:trixie-slim AS compiler
RUN test "$(dpkg --print-architecture)" = arm64 && apt-get update && apt-get install -y --no-install-recommends \
    cargo rustc g++ cmake ninja-build python3 qt6-base-dev qt6-declarative-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY Cargo.toml Cargo.lock ./
COPY src/ src/
COPY tests/ tests/
COPY system/ui/ system/ui/
COPY experience/ experience/
COPY core/graphics-009/ core/graphics-009/
COPY core/performance-012/ core/performance-012/
COPY platform/boot/native-008/rootfs/ platform/boot/native-008/rootfs/
COPY platform/devices/samsung/starlte/input-025/ platform/devices/samsung/starlte/input-025/
COPY core/graphics-026/ core/graphics-026/
COPY core/connectivity-027/ core/connectivity-027/
COPY core/hardware-028/ core/hardware-028/
RUN python3 core/hardware-028/stage_hardware.py /src /tmp/foundation
RUN cargo test --locked --all-targets && cargo build --locked --release && \
    cmake -S /tmp/foundation/ui -B /tmp/ui -G Ninja -DCMAKE_BUILD_TYPE=Release && cmake --build /tmp/ui && \
    install -Dm755 target/release/spyder-system /out/spyder-system && install -Dm755 /tmp/ui/spyder-shell /out/spyder-shell && \
    cp -a /tmp/foundation/hardware-028 /out/hardware-028 && cp -a /tmp/foundation/connectivity-027 /out/connectivity-027 && cp -a /tmp/foundation/graphics-026 /out/graphics-026 && cp -a /tmp/foundation/input-025 /out/input-025 && cp -a /tmp/foundation/experience /out/experience && cp -a /tmp/foundation/device-api /out/device-api && cp /tmp/foundation/spyder-shell-performance.conf /out/spyder-shell-performance.conf && install -Dm755 /tmp/foundation/launch-shell.sh /out/launch-shell.sh
FROM debian:trixie-slim AS runtime
RUN test "$(dpkg --print-architecture)" = arm64 && apt-get update && apt-get install -y --no-install-recommends \
    systemd systemd-sysv udev dbus python3 libqt6quick6 libqt6quickcontrols2-6 libqt6qml6 qt6-qpa-plugins \
    qml6-module-qtquick qml6-module-qtquick-controls qml6-module-qtquick-layouts qml6-module-qtquick-window \
    qml6-module-qtqml-workerscript qml6-module-qtquick-templates qml6-module-qtquick-effects qt6-virtualkeyboard-plugin fonts-dejavu-core \
    libegl1 libgles2 libegl-mesa0 libgl1-mesa-dri libinput10 network-manager wpasupplicant bluez python3-dbus wireless-regdb alsa-utils && rm -rf /var/lib/apt/lists/*
COPY --from=compiler /out/ /usr/local/lib/spyder/
COPY core/hardware-028/system/spyder-hardware-028.socket /etc/systemd/system/
COPY core/hardware-028/system/spyder-hardware-028-template.service /etc/systemd/system/spyder-hardware-028@.service
COPY core/connectivity-027/system/spyder-connectivity.socket /etc/systemd/system/
COPY core/connectivity-027/system/spyder-connectivity-template.service /etc/systemd/system/spyder-connectivity@.service
COPY core/connectivity-027/system/90-spyder-connectivity.conf /etc/NetworkManager/conf.d/90-spyder-connectivity.conf
COPY experience/foundation-011/system/spyder-hardware.service experience/foundation-011/system/spyder-hardware.socket /etc/systemd/system/
COPY platform/boot/native-008/rootfs/spyder-shell.service /etc/systemd/system/spyder-shell.service
COPY platform/boot/native-008/rootfs/spyder-hardware-report.py /usr/local/lib/spyder/spyder-hardware-report.py
RUN set -eux; groupadd -f audio; groupadd -f video; groupadd -f render; groupadd -f input; useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin spyder; \
    install -Dm644 /usr/local/lib/spyder/spyder-shell-performance.conf /etc/systemd/system/spyder-shell.service.d/performance.conf; \
    rm /usr/local/lib/spyder/spyder-shell-performance.conf; \
    install -Dm644 /usr/local/lib/spyder/input-025/99-spyder-touch-025.rules /etc/udev/rules.d/99-spyder-touch-025.rules; \
    install -Dm644 /usr/local/lib/spyder/input-025/spyder-input-report.service /etc/systemd/system/spyder-input-report.service; \
    install -Dm644 /usr/local/lib/spyder/input-025/spyder-input-report.timer /etc/systemd/system/spyder-input-report.timer; \
    mkdir -p /etc/systemd/system/timers.target.wants; ln -s ../spyder-input-report.timer /etc/systemd/system/timers.target.wants/spyder-input-report.timer; \
    passwd -l root; mkdir -p /proc /sys /dev /run /etc/systemd/system/multi-user.target.wants /etc/systemd/journald.conf.d; \
    chmod 0755 /usr/local/lib/spyder/launch-shell.sh; \
    printf 'SPYDER_FOUNDATION_ROOTFS_V1\n' > /etc/spyder-rootfs-id; \
    printf 'tmpfs /tmp tmpfs nosuid,nodev,mode=1777 0 0\n' > /etc/fstab; \
    printf '[Journal]\nStorage=volatile\nRuntimeMaxUse=16M\nRuntimeMaxFileSize=4M\nForwardToConsole=no\n' > /etc/systemd/journald.conf.d/spyder.conf; \
    ln -sf /lib/systemd/system/multi-user.target /etc/systemd/system/default.target; \
    ln -s ../spyder-shell.service /etc/systemd/system/multi-user.target.wants/spyder-shell.service; \
    mkdir -p /etc/systemd/system/sockets.target.wants; ln -s ../spyder-hardware.socket /etc/systemd/system/sockets.target.wants/spyder-hardware.socket; \
    ln -s ../spyder-connectivity.socket /etc/systemd/system/sockets.target.wants/spyder-connectivity.socket; \
    ln -s ../spyder-hardware-028.socket /etc/systemd/system/sockets.target.wants/spyder-hardware-028.socket; \
    python3 -c "import dbus"; \
    ln -sf /dev/null /etc/systemd/system/getty@tty1.service; \
    ln -sf /dev/null /etc/systemd/system/systemd-remount-fs.service; \
    : > /etc/machine-id; rm -f /var/lib/dbus/machine-id; \
    dpkg-query -W -f='${Package}\t${Version}\t${Architecture}\n' > /usr/local/lib/spyder/packages.tsv
# Explicit target: buildx --target smoke to validate the actual default GUI and HAL offscreen.
FROM runtime AS smoke
RUN set -eux; install -d -m0700 -o spyder -g spyder /tmp/spyder-test; \
    runuser -u spyder -- env HOME=/tmp/spyder-test XDG_RUNTIME_DIR=/tmp/spyder-test QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software \
    /usr/local/lib/spyder/spyder-shell --self-test --spyder-opaque-effects; \
    runuser -u spyder -- env HOME=/tmp/spyder-test XDG_RUNTIME_DIR=/tmp/spyder-test QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software \
    /usr/local/lib/spyder/spyder-shell --self-test --spyder-opaque-effects --self-test-compact --self-test-light; rm -rf /tmp/spyder-test; printf 'FOUNDATION_029_ARM64_UI_SMOKE_OK\n' > /usr/local/lib/spyder/release-smoke.txt
FROM debian:trixie-slim AS packer
RUN apt-get update && apt-get install -y --no-install-recommends e2fsprogs python3 && rm -rf /var/lib/apt/lists/*
COPY --from=smoke / /rootfs/
# BuildKit supplies /etc/hosts and /etc/hostname in RUN containers; only write the exported root.
RUN set -eux; rm -f /rootfs/etc/hosts /rootfs/etc/hostname; \
    printf 'spyder-starlte\n' > /rootfs/etc/hostname; \
    printf '127.0.0.1 localhost\n127.0.1.1 spyder-starlte\n::1 localhost ip6-localhost ip6-loopback\n' > /rootfs/etc/hosts; \
    chmod 0644 /rootfs/etc/hosts /rootfs/etc/hostname
COPY platform/boot/native-008/rootfs/package.py /tmp/package.py
RUN python3 /tmp/package.py /rootfs /out
FROM scratch AS artifacts
COPY --from=packer /out/ /
