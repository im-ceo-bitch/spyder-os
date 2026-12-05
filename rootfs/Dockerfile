# ARM64 laboratory image only. Never use this image on a phone.
FROM debian:trixie-slim AS compiler
RUN apt-get update && apt-get install -y --no-install-recommends \
    cargo rustc g++ cmake ninja-build qt6-base-dev qt6-declarative-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY Cargo.toml Cargo.lock ./
COPY src/ src/
COPY tests/ tests/
COPY system/ui/ system/ui/
RUN cargo test --locked --all-targets && cargo build --locked --release \
    && cmake -S system/ui -B /tmp/ui -G Ninja -DCMAKE_BUILD_TYPE=Release \
    && cmake --build /tmp/ui \
    && install -Dm755 target/release/spyder-system /out/spyder-system \
    && install -Dm755 /tmp/ui/spyder-shell /out/spyder-shell

FROM debian:trixie-slim AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    systemd systemd-sysv udev initramfs-tools linux-image-arm64 zstd \
    python3 libqt6quick6 libqt6quickcontrols2-6 libqt6qml6 \
    qml6-module-qtquick qml6-module-qtquick-controls qml6-module-qtquick-layouts \
    qml6-module-qtquick-window qml6-module-qtqml-workerscript qml6-module-qtquick-templates \
    fonts-dejavu-core libgl1-mesa-dri \
    && rm -rf /var/lib/apt/lists/*
COPY --from=compiler /out/ /usr/local/lib/spyder/
COPY performance/ /usr/local/lib/spyder/performance/
COPY rootfs/spyder-boot-smoke.py /usr/local/lib/spyder/boot-smoke.py
COPY rootfs/spyder-boot-smoke.service /etc/systemd/system/spyder-boot-smoke.service
RUN set -eux; \
    useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin spyder; \
    passwd -l root; \
    mkdir -p /etc/systemd/system/multi-user.target.wants; \
    ln -s /etc/systemd/system/spyder-boot-smoke.service /etc/systemd/system/multi-user.target.wants/spyder-boot-smoke.service; \
    ln -sf /lib/systemd/system/multi-user.target /etc/systemd/system/default.target; \
    ln -sf /dev/null /etc/systemd/system/serial-getty@ttyAMA0.service; \
    printf 'LABEL=spyder-root / ext4 defaults 0 1\n' > /etc/fstab; \
    printf 'spyder-virt\n' > /etc/hostname; \
    printf '127.0.0.1 localhost spyder-virt\n' > /etc/hosts; \
    printf 'MODULES=most\nCOMPRESS=gzip\n' > /etc/initramfs-tools/conf.d/spyder; \
    printf 'virtio_mmio\nvirtio_blk\next4\n' >> /etc/initramfs-tools/modules; \
    update-initramfs -u -k all; \
    : > /etc/machine-id; \
    rm -f /var/lib/dbus/machine-id; \
    dpkg-query -W -f='${Package}\t${Version}\t${Architecture}\n' > /usr/local/lib/spyder/packages.tsv

FROM debian:trixie-slim AS packer
RUN apt-get update && apt-get install -y --no-install-recommends e2fsprogs python3 xz-utils zstd \
    && rm -rf /var/lib/apt/lists/*
COPY --from=runtime / /rootfs/
COPY rootfs/package-virt.py /tmp/package-virt.py
RUN python3 /tmp/package-virt.py /rootfs /out
FROM scratch AS artifacts
COPY --from=packer /out/ /
