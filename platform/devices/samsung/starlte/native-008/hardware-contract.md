# Platform 008 -> Core / Experience handoff
Target: starlte, SM-G960F, Exynos 9810, revision 26. Previous physical proof is uniLoader framebuffer at 1440x2960 only. The 008 artifact uses the exact prior BSP Image.

| Area | BSP compile-time indication | Physical requirement |
|---|---|---|
| Graphics | `CONFIG_DRM_PANFROST=y`, `CONFIG_DRM_S9P_DECON=y`, `CONFIG_DRM_EXYNOS_BOOTFB=y`, `CONFIG_DRM_FBDEV_EMULATION=y` | enumerate and test DRM modes, vblank, framebuffer, Panfrost render node, actual Mesa userspace; no guaranteed 60 FPS |
| Touch | `CONFIG_INPUT_EVDEV=y`, `CONFIG_TOUCHSCREEN_S6SY761=y` | validate multitouch, coordinates, latency and wake |
| UFS | `CONFIG_SCSI_UFS_EXYNOS9810=y`, `CONFIG_EXT4_FS=y` | read-only probe and confirm specific dedicated rootfs device before writes |
| USB | `CONFIG_USB_DWC3_GADGET=y`, `CONFIG_USB_CONFIGFS_ACM=y`, `CONFIG_CONFIGFS_FS=y` | physical UDC enumeration and bounded authenticated diagnostic transport; no ADB assumption |
| CPU and PM | `CONFIG_CPU_FREQ=y`, `CONFIG_CPU_IDLE=y`, `CONFIG_SUSPEND=y`, `CONFIG_THERMAL=y` | actual cpufreq, cpuidle, thermal zones, safe suspend/resume and charging |
| Network | `CONFIG_BRCMFMAC=y` | PCIe, firmware/regulatory database, actual association and wake |
| Audio/BT | `CONFIG_SND=m`, `CONFIG_BT=m` | matching modules, firmware, device test |

Consumer contract: dynamically probe devices; presence != verified functionality. Missing data must be unavailable rather than synthetic. Rootfs service starts existing Shell only, LinuxFB is explicitly software. No interfaces or compositor code in other teams' paths changed.
