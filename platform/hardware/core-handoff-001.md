# Platform → Core Engineering: BSP 002 capability report

Target: SM-G960F / starlte, Exynos 9810, hardware revision 26. Source evidence: starlte-bsp-review-only.zip (kernel.config, starlte.dtb review), spyder-bsp-002-boot-check.zip and BLOCK 00. Kernel 7.1.0-spyder-bsp-review-g8cd9520d35a6+.

These are compile-time observations, not device capabilities validated on the physical phone. Generic QEMU virt reached Early Runtime PASS; its hardware markers were UNOBSERVED. There are no measured physical frame times, GPU latency, power consumption or suspend results for this BSP.

| Interface | BSP evidence | Device acceptance required |
|---|---|---|
| Mali-G72 | CONFIG_DRM_PANFROST=y; /soc@0/gpu@17500000 enabled | Probe, render node, Mesa/Panfrost userspace compatibility, GPU faults and runtime PM |
| Display | CONFIG_DRM=y, CONFIG_DRM_KMS_HELPER=y; /soc@0/decon@16030000 enabled | Actual connector modes, atomic properties, page-flip/vblank events and timestamps; verify 60 Hz |
| Sharing & sync | CONFIG_DMA_SHARED_BUFFER=y, CONFIG_SYNC_FILE=y | Verify actual DMA-BUF import/export, format/modifier support and fences; do not assume explicit sync or zero-copy works |
| Input | CONFIG_INPUT_EVDEV=y, CONFIG_TOUCHSCREEN_S6SY761=y; touchscreen@48 present | Validate coordinates, event timestamps, multitouch and wake behaviour |
| CPU/power | CONFIG_CPU_FREQ=y, CONFIG_CPU_IDLE=y, CONFIG_PM=y, CONFIG_SUSPEND=y, CONFIG_THERMAL=y | Verify cpufreq/cpuidle policies, thermal zones, suspend and wake; no fixed frequency claims |
| Storage / USB | CONFIG_SCSI_UFSHCD=y, CONFIG_SCSI_UFS_EXYNOS=y, CONFIG_USB_DWC3=y | Read-only UFS probe, USB enumeration, power and recovery connectivity |
| Wi-Fi | CONFIG_BRCMFMAC=y; PCIe node disabled; regulatory.db missing in QEMU | Verify firmware and regulatory data, enable only after review |
| Audio / Bluetooth | CONFIG_SND=m, CONFIG_BT=m; no module payload in review artifact | Driver and module packaging, audio route/codec, Bluetooth and vibrator remain unvalidated |

Core may design against standard Linux DRM/KMS, render nodes, evdev, DMA-BUF and sysfs as **candidate** interfaces. Probe dynamically and handle absence. Do not hard-code card numbers, atomic modesetting support, display formats, zero-copy, GPU clocks or thermal limits before physical verification. No shared API, compositor or resource-policy change is proposed in this release.
