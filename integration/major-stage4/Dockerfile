# Context is assembled by the CI script. Base is Foundation 029's validated smoke image.
ARG BASE_IMAGE=spyder-stage4-base:local
FROM ${BASE_IMAGE} AS candidate
RUN test "$(dpkg --print-architecture)" = arm64 && apt-get update && apt-get install -y --no-install-recommends libsdl2-2.0-0 libgl1 libsodium23 curl ca-certificates && rm -rf /var/lib/apt/lists/*
COPY bin/ /opt/spyder-major-review/bin/
COPY REVIEW-ONLY.txt /opt/spyder-major-review/REVIEW-ONLY.txt
RUN set -eu; for b in /opt/spyder-major-review/bin/*; do test -x "$b"; ldd "$b" > /tmp/ldd.txt; if grep -q 'not found' /tmp/ldd.txt; then cat /tmp/ldd.txt; exit 1; fi; done; rm /tmp/ldd.txt; dpkg-query -W -f='${Package}\t${Version}\t${Architecture}\n' > /usr/local/lib/spyder/packages.tsv
# No service enabled; legacy shell and recovery unchanged. The preview is not a lock screen.
FROM candidate AS validate
RUN apt-get update && apt-get install -y --no-install-recommends xvfb xauth && rm -rf /var/lib/apt/lists/*
COPY fixture/ /tmp/fixture/
RUN set -eux; /opt/spyder-major-review/bin/spyder-native-runtime local capabilities; \
    /opt/spyder-major-review/bin/spyder-update-review verify /tmp/fixture/fixture.spu /tmp/fixture/policy.json 150 29; \
    /opt/spyder-major-review/bin/spyder-update-review simulate /tmp/fixture/fixture.spu /tmp/fixture/policy.json 150 29; \
    if /opt/spyder-major-review/bin/spyder-update-review verify /tmp/fixture/tampered.spu /tmp/fixture/policy.json 150 29; then exit 1; fi; \
    LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a /opt/spyder-major-review/bin/spyder-experience-preview --smoke /tmp/scenes; \
    printf 'MAJOR_STAGE4_ARM64_REVIEW_SMOKE_OK\n' > /tmp/major-smoke.txt
FROM candidate AS validated
COPY --from=validate /tmp/major-smoke.txt /opt/spyder-major-review/major-smoke.txt
FROM debian:trixie-slim AS packer
RUN apt-get update && apt-get install -y --no-install-recommends e2fsprogs python3 && rm -rf /var/lib/apt/lists/*
COPY --from=validated / /rootfs/
RUN set -eux; rm -f /rootfs/etc/hosts /rootfs/etc/hostname; printf 'spyder-starlte\n' > /rootfs/etc/hostname; printf '127.0.0.1 localhost\n127.0.1.1 spyder-starlte\n::1 localhost ip6-localhost ip6-loopback\n' > /rootfs/etc/hosts; chmod 0644 /rootfs/etc/hosts /rootfs/etc/hostname
COPY package.py /tmp/package.py
RUN python3 /tmp/package.py /rootfs /out
