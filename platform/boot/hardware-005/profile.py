#!/usr/bin/env python3
from pathlib import Path
import sys, re, os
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
# Two distinct boot candidates; never conflate CPUFreq with verified suspend.
VARIANT=os.environ.get('SPYDER_HW_VARIANT','005')
if VARIANT not in ('005','006','007','013','014','015'): raise ValueError('Unknown hardware variant')
NAME={'005':'hardware-005-touch-power-review','006':'hardware-006-cpufreq-review','007':'hardware-007-gpu-review','013':'hardware-013-display-review','014':'hardware-014-cpu-power-review','015':'hardware-015-system-sleep-review'}[VARIANT]
for key in ('S9P_ACPM',):
    DISABLED.remove(key); REQUIRED.append(key)
REQUIRED += ['POWER_RESET','POWER_RESET_SYSCON','POWER_RESET_SYSCON_POWEROFF']
if VARIANT in ('006','014'):
    for key in ('CPU_FREQ','ARM_S9P_CPUFREQ'):
        DISABLED.remove(key); REQUIRED.append(key)
    REQUIRED += ['CPU_FREQ_GOV_SCHEDUTIL','CPU_FREQ_DEFAULT_GOV_SCHEDUTIL']
    DISABLED += ['CPU_FREQ_DEFAULT_GOV_PERFORMANCE','CPU_FREQ_DEFAULT_GOV_POWERSAVE']
if VARIANT=='014':
    DISABLED.remove('CPU_IDLE'); REQUIRED += ['CPU_IDLE','CPU_IDLE_GOV_MENU','NO_HZ_IDLE','CPU_FREQ_GOV_USERSPACE','CPU_FREQ_DEFAULT_GOV_USERSPACE']
    REQUIRED.remove('CPU_FREQ_DEFAULT_GOV_SCHEDUTIL'); DISABLED += ['CPU_FREQ_DEFAULT_GOV_SCHEDUTIL','CPU_IDLE_GOV_TEO']
    DISABLED += ['ARM_PSCI_CPUIDLE','ARM_PSCI_CPUIDLE_DOMAIN','SUSPEND','HIBERNATION']
if VARIANT not in ('014','015'):
    DISABLED += ['SUSPEND','HIBERNATION','PM_AUTOSLEEP','PM_WAKELOCKS']
if VARIANT=='015':
    REQUIRED += ['SUSPEND','PM','PM_SLEEP','PM_DEBUG','PM_SLEEP_DEBUG']
    DISABLED += ['HIBERNATION','ARM_PSCI_CPUIDLE','ARM_PSCI_CPUIDLE_DOMAIN','PM_AUTOSLEEP','PM_WAKELOCKS','PM_TEST_SUSPEND']
if VARIANT=='007':
    DISABLED.remove('DRM_PANFROST'); REQUIRED += ['DRM_PANFROST','PM_DEVFREQ','DEVFREQ_GOV_SIMPLE_ONDEMAND']
if VARIANT=='013':
    DISABLED.remove('DRM_S9P_DECON'); REQUIRED += ['DRM_S9P_DECON','DRM_GEM_DMA_HELPER','DRM_KMS_HELPER','DRM_CLIENT_SETUP','DRM_CLIENT_DEFAULT_FBDEV']
# Keep PSCI suspend/CPUIdle unavailable pending M3 resume fix. ACPM is enabled
# to recover the touchscreen; its bounded/reviewed donor code is patched in the worktree.
BOOTARGS=('console=tty0 loglevel=7 nokaslr '+('maxcpus=8 ' if VARIANT=='006' else 'maxcpus=4 nr_cpus=4 ' if VARIANT=='014' else 'maxcpus=1 ')+
 ('' if VARIANT=='014' else 'cpuidle.off=1 ')+ ('mem_sleep_default=s2idle ' if VARIANT=='015' else '')+ 'clk_ignore_unused pd_ignore_unused s3c2410_wdt.tmr_atboot=1 s3c2410_wdt.tmr_margin=60 panic=10 spyder.root=/dev/sda18')

# The hardware DTS still uses the same I2C/PMIC and UFS addresses as BSP002.
def derive(text):
    sys.path.insert(0,str(REPO/'boot/starlte'))
    import importlib.util
    spec=importlib.util.spec_from_file_location('base_dts',REPO/'boot/starlte/derive-bsp-dts.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    t=m.derive(text,'hardware')
    for marker in ({'007':('DECON',),'013':('GPU',)}.get(VARIANT,('GPU','DECON'))):
        old=f'status = "okay"; /* {marker}-STATUS */'; assert t.count(old)==1
        t=t.replace(old,f'status = "disabled"; /* {marker}-STATUS */')
    for anchor in (() if VARIANT=='007' else ('label = "G3D";', 'clock-output-names = "g3d";')):
        assert t.count(anchor)==1; t=t.replace(anchor,anchor+'\n\t\tstatus = "disabled";')
    # No optional read-only register dump before clocks are enabled.
    t,n=re.subn(r'(?ms)^\s*s9p,dump-registers\s*=.*?;','',t)
    if n!=1: raise ValueError('clock dump anchor drift')
    # Restore only the donor's existing USB gate/PHY configuration; no new register guesses.
    # Keep GPU, PCIe, CPUFreq and deep sleep unchanged for isolation.
    old='label = "Camera";\n\t\t\tlinux,code = <KEY_CAMERA>;'
    if t.count(old)!=1: raise ValueError('Bixby DTS anchor drift')
    t=t.replace(old,'label = "Bixby";\n\t\t\tlinux,code = <703>;')
    # The generic Exynos binding is legacy mask-only (full write of 0x5200).
    # Explicit mask/value clears only PS_HOLD DATA[8], preserving other bits.
    # This is a candidate correction, not physical proof of power-off.
    if VARIANT=='007':
        # Restrict the experimental render node to the donor's lowest OPP.
        for hz in (455000000,572000000):
            t,n=re.subn(r'(?m)^\s*opp-'+str(hz)+r'\s*\{[^{}]*\};', '',t)
            if n!=1: raise ValueError('GPU OPP anchor drift')
    if VARIANT=='014':
        for cpu in range(4,8):
            t += f'\n&cpu{cpu} {{ status = "disabled"; }};\n'
        for cpu in range(8):
            t += f'\n&cpu{cpu} {{ /delete-property/ cpu-idle-states; }};\n'
    if VARIANT=='015':
        # Single boot CPU, no advertised PSCI idle states. Existing donor power-key wakeup-source retained.
        t,n=re.subn(r'bootargs = "[^"\n]+";', 'bootargs = "'+BOOTARGS+'";',t)
        if n!=1: raise ValueError("Sleep015 bootargs anchor drift")
        for cpu in range(1,8):
            t += f'\n&cpu{cpu} {{ status = "disabled"; }};\n'
        for cpu in range(8):
            t += f'\n&cpu{cpu} {{ /delete-property/ cpu-idle-states; }};\n'
    t += '\n&poweroff {\n\tmask = <0x100>;\n\tvalue = <0>;\n};\n'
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
    power=[v for v in nodes.values() if b'syscon-poweroff' in v.get('compatible',b'').split(b'\0')]
    if len(power)!=1 or any(power[0].get(k)!=v.to_bytes(4,'big') for k,v in {'offset':0x330c,'mask':0x100,'value':0}.items()): raise ValueError('PS_HOLD mask/value mismatch')
    if VARIANT=='007':
        gpu_path=next(k for k,v in nodes.items() if b'arm,mali-bifrost' in v.get('compatible',b'').split(b'\0'))
        opps=[v for k,v in nodes.items() if k.startswith(gpu_path+'/') and 'opp-hz' in v]
        if len(opps)!=1 or opps[0]['opp-hz']!=(260000000).to_bytes(8,'big'): raise ValueError('GPU OPP ceiling mismatch')
    if VARIANT=='014':
        cpus=[v for k,v in nodes.items() if k.startswith('/cpus/cpu@') and v.get('device_type')==b'cpu\0']
        if len(cpus)!=8: raise ValueError('Unexpected CPU topology')
        little=[v for v in cpus if v.get('compatible')==b'arm,cortex-a55\0']
        big=[v for v in cpus if v.get('compatible')==b'samsung,mongoose-m3\0']
        if len(little)!=4 or len(big)!=4 or any(v.get('status',b'okay\0')!=b'okay\0' for v in little) or any(v.get('status')!=b'disabled\0' for v in big) or any('cpu-idle-states' in v for v in cpus): raise ValueError('CPU014 isolation mismatch')
    if VARIANT=='015':
        cpus=[v for k,v in nodes.items() if k.startswith('/cpus/cpu@') and v.get('device_type')==b'cpu\0']
        enabled=[v for v in cpus if v.get('status',b'okay\0')==b'okay\0']
        if len(cpus)!=8 or len(enabled)!=1 or enabled[0].get('compatible')!=b'arm,cortex-a55\0' or any('cpu-idle-states' in v for v in cpus): raise ValueError('Sleep015 CPU isolation mismatch')
        key=nodes['/gpio-keys/power-key']
        if 'wakeup-source' not in key or key.get('linux,code')!=(116).to_bytes(4,'big'): raise ValueError('Sleep015 Power wake source missing')
        if b'mem_sleep_default=s2idle' not in nodes['/chosen']['bootargs'].split(b' '): raise ValueError('Sleep015 boot default mismatch')
    gates=nodes['/clock-gates']
    for reg in (0x1a242064,0x1100206c,0x11002008):
        if reg.to_bytes(4,'big') not in gates['s9p,gate-registers']: raise ValueError('USB gate missing')
    if bytes.fromhex('1406070400000001') not in gates['s9p,or-registers']: raise ValueError('USB PHY control missing')
    if nodes['/']['compatible']!=b'samsung,starlte\0samsung,exynos9810\0': raise ValueError('Wrong board')
    for compat,wanted in [('samsung,exynos9810-ufs',b'okay\0'),('samsung,s6sy761',b'okay\0'),('arm,mali-bifrost',b'okay\0' if VARIANT=='007' else b'disabled\0'),('samsung,exynos9810-decon',b'okay\0' if VARIANT=='013' else b'disabled\0'),('samsung,exynos9810-pcie',b'disabled\0'),('samsung,exynos9810-g3d-clock',b'okay\0' if VARIANT=='007' else b'disabled\0'),('samsung,exynos9810-g3d-pd',b'okay\0' if VARIANT=='007' else b'disabled\0'),('simple-framebuffer',b'okay\0'),('snps,dwc3',b'okay\0')]:
        values=[v.get('status',b'okay\0') for v in nodes.values() if compat.encode() in v.get('compatible',b'').split(b'\0')]
        if values!=[wanted]: raise ValueError(f'DT gate {compat}: {values!r}')
if __name__=='__main__':
    action=sys.argv[1]
    if action=='derive': Path(sys.argv[3]).write_text(derive(Path(sys.argv[2]).read_text()))
    elif action=='name': print(NAME)
    elif action=='required': print(' '.join(REQUIRED))
    elif action=='disabled': print(' '.join(DISABLED))
    elif action=='verify': verify_config(Path(sys.argv[2])); verify_dtb(Path(sys.argv[3]).read_bytes())
    else: raise SystemExit('Unknown action')
