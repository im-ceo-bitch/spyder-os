#!/usr/bin/env python3
from pathlib import Path
import sys, re
REPO=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(REPO/'tools'))
from bsp_kconfig import read_config, check
from review_kernel import parse_dtb
REQUIRED='ARM64 ARCH_EXYNOS OF BLK_DEV_INITRD DEVTMPFS PROC_FS SYSFS TMPFS INITRAMFS_COMPRESSION_GZIP PRINTK TTY VT VT_CONSOLE FB DRM DRM_EXYNOS_BOOTFB DRM_FBDEV_EMULATION FRAMEBUFFER_CONSOLE DRM_SYSFB_HELPER INPUT INPUT_EVDEV KEYBOARD_GPIO PINCTRL_EXYNOS EXYNOS_PMU DMA_CMA SCSI BLK_DEV_SD SCSI_UFSHCD SCSI_UFSHCD_PLATFORM SCSI_UFS_EXYNOS9810 I2C I2C_EXYNOS5 REGMAP_I2C REGMAP_IRQ MFD_MAX77705 CHARGER_MAX77705 BATTERY_MAX17042 POWER_SUPPLY INPUT_TOUCHSCREEN TOUCHSCREEN_S6SY761 WATCHDOG S3C2410_WATCHDOG PSTORE PSTORE_RAM PSTORE_CONSOLE EXT4_FS ARM64_VA_BITS_48 ARM64_PA_BITS_48'.split()
DISABLED='RANDOMIZE_BASE EFI ARM64_VA_BITS_52 ARM64_PA_BITS_52 DRM_SIMPLEDRM DRM_PANFROST DRM_S9P_DECON S9P_ACPM ARM_S9P_CPUFREQ CPU_FREQ CPU_IDLE PCIE_EXYNOS9810 BRCMFMAC BRCMFMAC_PCIE USB_DWC3_HOST USB_DWC3_DUAL_ROLE USB_CONFIGFS_MASS_STORAGE SCSI_UFS_CRYPTO DEVMEM CMDLINE_FORCE INITRAMFS_FORCE'.split()
REQUIRED += 'USB USB_GADGET USB_DWC3 USB_DWC3_GADGET GENERIC_PHY PHY_EXYNOS5_USBDRD CONFIGFS_FS USB_CONFIGFS USB_CONFIGFS_ACM'.split()
# DT simple-framebuffer is bound by DRM_EXYNOS_BOOTFB, not EFI/VESA sysfb.
# SYSFB_SIMPLEFB is not visible on this non-EFI arm64 target.
DISABLED += ['TYPEC', 'SYSFB_SIMPLEFB']
# The hardware DTS still uses the same I2C/PMIC and UFS addresses as BSP002.
def derive(text):
    sys.path.insert(0,str(REPO/'boot/starlte'))
    import importlib.util
    spec=importlib.util.spec_from_file_location('base_dts',REPO/'boot/starlte/derive-bsp-dts.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    t=m.derive(text,'hardware')
    for marker in ('GPU','DECON'):
        old=f'status = "okay"; /* {marker}-STATUS */'; assert t.count(old)==1
        t=t.replace(old,f'status = "disabled"; /* {marker}-STATUS */')
    for anchor in ('label = "G3D";', 'clock-output-names = "g3d";'):
        assert t.count(anchor)==1; t=t.replace(anchor,anchor+'\n\t\tstatus = "disabled";')
    # No optional read-only register dump before clocks are enabled.
    t,n=re.subn(r'(?ms)^\s*s9p,dump-registers\s*=.*?;','',t)
    if n!=1: raise ValueError('clock dump anchor drift')
    # Restore only the donor's existing USB gate/PHY configuration; no new register guesses.
    # Keep GPU, PCIe, CPUFreq and deep sleep unchanged for isolation.
    old='label = "Camera";\n\t\t\tlinux,code = <KEY_CAMERA>;'
    if t.count(old)!=1: raise ValueError('Bixby DTS anchor drift')
    t=t.replace(old,'label = "Bixby";\n\t\t\tlinux,code = <703>;')
    return t

def verify_config(path):
    state=read_config(path)
    failed=check(state,state,REQUIRED,DISABLED,[])
    if failed: raise ValueError('Minimal config gate: '+','.join(failed))

def verify_dtb(blob):
    nodes=parse_dtb(blob)
    if nodes['/clock-gates'].get('s9p,dump-registers',b'')!=b'': raise ValueError('Unsafe early register dump present')
    if nodes['/gpio-keys/wink-key']['linux,code'] != (703).to_bytes(4,'big'): raise ValueError('Bixby code mismatch')
    touch=[v for v in nodes.values() if b'samsung,s6sy761' in v.get('compatible',b'').split(b'\0')]
    if len(touch)!=1 or any(touch[0].get(k)!=(4096).to_bytes(4,'big') for k in ('touchscreen-size-x','touchscreen-size-y')) or touch[0].get('reg')!=(0x48).to_bytes(4,'big'): raise ValueError('Touch device geometry mismatch')
    gates=nodes['/clock-gates']
    for reg in (0x1a242064,0x1100206c,0x11002008):
        if reg.to_bytes(4,'big') not in gates['s9p,gate-registers']: raise ValueError('USB gate missing')
    if bytes.fromhex('1406070400000001') not in gates['s9p,or-registers']: raise ValueError('USB PHY control missing')
    if nodes['/']['compatible']!=b'samsung,starlte\0samsung,exynos9810\0': raise ValueError('Wrong board')
    for compat,wanted in [('samsung,exynos9810-ufs',b'okay\0'),('samsung,s6sy761',b'okay\0'),('arm,mali-bifrost',b'disabled\0'),('samsung,exynos9810-decon',b'disabled\0'),('samsung,exynos9810-pcie',b'disabled\0'),('samsung,exynos9810-g3d-clock',b'disabled\0'),('samsung,exynos9810-g3d-pd',b'disabled\0'),('simple-framebuffer',b'okay\0'),('snps,dwc3',b'okay\0')]:
        values=[v.get('status',b'okay\0') for v in nodes.values() if compat.encode() in v.get('compatible',b'').split(b'\0')]
        if values!=[wanted]: raise ValueError(f'DT gate {compat}: {values!r}')
if __name__=='__main__':
    action=sys.argv[1]
    if action=='derive': Path(sys.argv[3]).write_text(derive(Path(sys.argv[2]).read_text()))
    elif action=='required': print(' '.join(REQUIRED))
    elif action=='disabled': print(' '.join(DISABLED))
    elif action=='verify': verify_config(Path(sys.argv[2])); verify_dtb(Path(sys.argv[3]).read_bytes())
    else: raise SystemExit('Unknown action')
