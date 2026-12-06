/* SPDX-License-Identifier: MIT */
/* 022 developer bring-up: exact SYSTEM, writable runtime, checked after switch-root. */
#if !defined(SPYDER_HOST_TEST) && (!defined(__aarch64__) || !defined(__linux__))
#error "This diagnostic is for AArch64 Linux only"
#endif

typedef unsigned long word;
#ifdef SPYDER_HOST_TEST
static long call6(long nr, word a, word b, word c, word d, word e, word f);
#else
static long call6(long nr, word a, word b, word c, word d, word e, word f) {
    register word x0 __asm__("x0") = a;
    register word x1 __asm__("x1") = b;
    register word x2 __asm__("x2") = c;
    register word x3 __asm__("x3") = d;
    register word x4 __asm__("x4") = e;
    register word x5 __asm__("x5") = f;
    register long x8 __asm__("x8") = nr;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1), "r"(x2), "r"(x3), "r"(x4), "r"(x5), "r"(x8) : "memory", "cc");
    return (long)x0;
}
#endif
#define PTR(x) ((word)(x))
#define SYS_MKDIRAT 34
#define SYS_UNLINKAT 35
#define SYS_STATFS 43
#define AT_REMOVEDIR 0x200UL
#define TMPFS_MAGIC 0x01021994UL
#define EXT4_MAGIC 0xef53UL
#define PROC_MAGIC 0x9fa0UL
#define SYSFS_MAGIC 0x62656572UL
#define SYS_UMOUNT2 39
#define SYS_MOUNT 40
#define SYS_CHDIR 49
#define SYS_CHROOT 51
#define SYS_EXECVE 221
#define SYS_OPENAT 56
#define SYS_CLOSE 57
#define SYS_GETDENTS64 61
#define SYS_READ 63
#define SYS_WRITE 64
#define SYS_EXIT 93
#define SYS_NANOSLEEP 101
#define SYS_GETPID 172
#define O_DIRECTORY 00200000UL
#define AT_FDCWD ((word)-100L)
#define MS_RDONLY 1UL
#define MS_NOSUID 2UL
#define MS_NODEV 4UL
#define MS_NOEXEC 8UL
#define MS_MOVE 8192UL
#define MS_REC 16384UL
#define MS_PRIVATE (1UL << 18)
static long kmsg_fd = -1;
static long tty_fd = -1;
static void emit(const char *s) {
    word n = 0;
    while (s[n]) ++n;
    /* /dev/kmsg is optional; emit fixed diagnostic markers to kernel ring. */
    if (tty_fd >= 0 && n) (void)call6(SYS_WRITE, (word)tty_fd, PTR(s), n, 0, 0, 0);
    if (kmsg_fd >= 0 && n) (void)call6(SYS_WRITE, (word)kmsg_fd, PTR(s), n, 0, 0, 0);
    while (n) {
        long r = call6(SYS_WRITE, 1, PTR(s), n, 0, 0, 0);
        if (r == -4) continue; /* EINTR */
        if (r <= 0 || (word)r > n) return;
        s += r; n -= (word)r;
    }
}
static int mount_fs(const char *name, const char *path, word flags) {
    return call6(SYS_MOUNT, PTR(name), PTR(path), PTR(name), flags, 0, 0) == 0;
}
static int readable(const char *path) {
    char byte;
    long fd = call6(SYS_OPENAT, AT_FDCWD, PTR(path), 0, 0, 0, 0);
    if (fd < 0) return 0;
    long n = call6(SYS_READ, (word)fd, PTR(&byte), 1, 0, 0, 0);
    (void)call6(SYS_CLOSE, (word)fd, 0, 0, 0, 0, 0);
    return n == 1;
}
/* Report only class presence. No device identifiers, register access or disk I/O. */
static int class_has_entries(const char *path) {
    unsigned char buf[1024];
    long fd = call6(SYS_OPENAT, AT_FDCWD, PTR(path), O_DIRECTORY, 0, 0, 0);
    if (fd < 0) return 0;
    int found = 0;
    for (int batch = 0; batch < 16 && !found; ++batch) {
        long n = call6(SYS_GETDENTS64, (word)fd, PTR(buf), sizeof(buf), 0, 0, 0);
        if (n <= 0 || n > (long)sizeof(buf)) break;
        for (long pos = 0; pos + 20 <= n;) {
            unsigned int len = (unsigned int)buf[pos+16] | ((unsigned int)buf[pos+17] << 8);
            if (len < 20 || len > (word)(n-pos)) break;
            if (buf[pos+19] && buf[pos+19] != '.') { found = 1; break; }
            pos += len;
        }
    }
    (void)call6(SYS_CLOSE, (word)fd, 0, 0, 0, 0, 0);
    return found;
}
static int stage(const char *ok, const char *bad, int passed) {
    emit(passed ? ok : bad);
    return passed;
}
/* No device enumeration guesses or formatting. The root
 * path is explicit in the reviewed DT bootargs and defaults to disabled.
 * Supported paths are physical partition nodes, not arbitrary paths/symlinks.
 * The initial profile uses a dedicated ext4 volume, not Android userdata.
 */
#include "root_arg.h"
static int root_arg(char *path, word cap) {
    char buf[4096];
    long fd = call6(SYS_OPENAT, AT_FDCWD, PTR("/proc/cmdline"), 0, 0, 0, 0);
    if (fd < 0) return -1;
    long n = call6(SYS_READ, (word)fd, PTR(buf), sizeof(buf)-1, 0, 0, 0);
    (void)call6(SYS_CLOSE, (word)fd, 0, 0, 0, 0, 0);
    if (n < 0 || n >= (long)sizeof(buf)-1) return -1;
    buf[n] = 0;
    return parse_root_arg(buf,path,cap);
}
static int check_marker(void) {
    char b[64];
    long fd = call6(SYS_OPENAT, AT_FDCWD, PTR("/newroot/etc/spyder-rootfs-id"), 0400000UL, 0, 0, 0); /* O_NOFOLLOW */
    if (fd < 0) return 0;
    long n = call6(SYS_READ, (word)fd, PTR(b), sizeof(b)-1, 0, 0, 0);
    (void)call6(SYS_CLOSE, (word)fd, 0, 0, 0, 0, 0);
    if (n < 0 || n >= (long)sizeof(b)-1) return 0;
    b[n] = 0;
    return n == (long)(sizeof("SPYDER_FOUNDATION_ROOTFS_V1\n") - 1) && same(b,"SPYDER_FOUNDATION_ROOTFS_V1\n");
}
static void hold(void) __attribute__((noreturn));
static void hold(void) {
    const long interval[2] = {60, 0};
    for (;;) (void)call6(SYS_NANOSLEEP, PTR(interval), 0, 0, 0, 0, 0);
}
static int move_mount(const char *from, const char *to) {
    return call6(SYS_MOUNT, PTR(from), PTR(to), 0, MS_MOVE, 0, 0) == 0;
}
/* Linux AArch64 statfs layout: f_flags is the 11th 64-bit slot. */
struct fs_info { word type, bsize, blocks, bfree, bavail, files, ffree, fsid,
    namelen, frsize, flags, spare[4]; };
_Static_assert(sizeof(struct fs_info)==120, "statfs ABI");
static int fs_writable(const char *path, word magic) {
    struct fs_info info;
    return call6(SYS_STATFS,PTR(path),PTR(&info),0,0,0,0)==0 &&
        info.type==magic && !(info.flags & MS_RDONLY);
}
static int probe_dir(const char *path) {
    if (call6(SYS_MKDIRAT,AT_FDCWD,PTR(path),0700,0,0,0)!=0) return 0;
    return call6(SYS_UNLINKAT,AT_FDCWD,PTR(path),AT_REMOVEDIR,0,0,0)==0;
}
static int volatile_mount(const char *path,const char *opts,const char *probe) {
    return call6(SYS_MOUNT,PTR("tmpfs"),PTR(path),PTR("tmpfs"),MS_NOSUID|MS_NODEV,PTR(opts),0)==0 &&
        fs_writable(path,TMPFS_MAGIC) && probe_dir(probe);
}
static void root_bridge(void) {
    char device[64];
    int requested = root_arg(device,sizeof(device));
    if (requested == 0) { emit("SPYDER_ROOT:NOT_CONFIGURED\n"); return; }
    if (requested < 0 || !same(device,"/dev/sda18")) { emit("SPYDER_ROOT:INVALID_ARGUMENT\n"); return; }
    (void)call6(SYS_MKDIRAT, AT_FDCWD, PTR("/newroot"), 0755, 0, 0, 0);
    const long interval[2] = {1,0};
    int mounted = 0;
    for (int i = 0; i < 15; ++i) {
        if (call6(SYS_MOUNT, PTR(device), PTR("/newroot"), PTR("ext4"), MS_RDONLY|MS_NOSUID|MS_NODEV, PTR("noload"), 0) == 0) { mounted=1; break; }
        (void)call6(SYS_NANOSLEEP, PTR(interval),0,0,0,0,0);
    }
    if (!mounted) { emit("SPYDER_ROOT:MOUNT_FAIL\n"); return; }
    if (!check_marker()) {
        emit("SPYDER_ROOT:MARKER_FAIL\n");
        (void)call6(SYS_UMOUNT2, PTR("/newroot"), 0,0,0,0,0);
        return;
    }
    /* Marker checks identity only; trusted, offline-verified image required. */
    emit("SPYDER_ROOT:VERIFIED_MARKER_RO\n");
    if (call6(SYS_MOUNT,0,PTR("/"),0,MS_REC|MS_PRIVATE,0,0) != 0) { emit("SPYDER_ROOT:PRIVATE_FAIL\n"); return; }
    /* Development-only writable SYSTEM, after read-only identity verification. */
    if (call6(SYS_UMOUNT2,PTR("/newroot"),0,0,0,0,0) != 0 ||
        call6(SYS_MOUNT,PTR(device),PTR("/newroot"),PTR("ext4"),MS_NOSUID|MS_NODEV,0,0) != 0) {
        emit("SPYDER022:ROOT_RW_MOUNT_FAIL\n"); hold();
    }
    if (!check_marker()) { emit("SPYDER022:ROOT_RW_MARKER_FAIL\n"); hold(); }
    emit("SPYDER022:ROOT_RW_MOUNTED\n");
    /* Move pseudo-filesystems and overmount the initramfs. Once the first
     * move succeeds, do not resume the old init after an error. */
    if (!move_mount("/proc","/newroot/proc") || !move_mount("/sys","/newroot/sys") || !move_mount("/dev","/newroot/dev")) {
        emit("SPYDER_ROOT:MOVE_FAIL\n"); hold();
    }
    if (call6(SYS_CHDIR,PTR("/newroot"),0,0,0,0,0) || !move_mount("/newroot","/") ||
        call6(SYS_CHROOT,PTR("."),0,0,0,0,0) || call6(SYS_CHDIR,PTR("/"),0,0,0,0,0)) {
        emit("SPYDER_ROOT:SWITCH_FAIL\n"); hold();
    }
    /* Prepare and test mounts in the final root. */
    if (!fs_writable("/",EXT4_MAGIC) || !probe_dir("/.spyder022-probe")) {
        emit("SPYDER022:ROOT_WRITE_FAIL\n"); hold();
    }
    if (!fs_writable("/proc",PROC_MAGIC) || !fs_writable("/sys",SYSFS_MAGIC)) {
        emit("SPYDER022:PSEUDO_RW_FAIL\n"); hold();
    }
    long oom = call6(SYS_OPENAT,AT_FDCWD,PTR("/proc/self/oom_score_adj"),1,0,0,0);
    if (oom < 0) { emit("SPYDER022:OOM_OPEN_FAIL\n"); hold(); }
    (void)call6(SYS_CLOSE,(word)oom,0,0,0,0,0);
    if (!volatile_mount("/run","mode=0755,size=64M","/run/.spyder022-probe")) {
        emit("SPYDER022:RUN_FAIL\n"); hold();
    }
    emit("SPYDER022:RUN_RW_OK\n");
    if (!volatile_mount("/tmp","mode=1777,size=128M","/tmp/.spyder022-probe") ||
        !volatile_mount("/var/tmp","mode=1777,size=64M","/var/tmp/.spyder022-probe")) {
        emit("SPYDER022:TEMP_FAIL\n"); hold();
    }
    emit("SPYDER022:POST_SWITCH_RW_OK\n");
    emit("SPYDER_ROOT:EXEC_INIT\n");
    if (tty_fd >= 0) (void)call6(SYS_CLOSE,(word)tty_fd,0,0,0,0,0);
    if (kmsg_fd >= 0) (void)call6(SYS_CLOSE,(word)kmsg_fd,0,0,0,0,0);
    tty_fd = kmsg_fd = -1;
    const char *argv[] = {"/sbin/init", 0};
    const char *env[] = {"PATH=/usr/sbin:/usr/bin:/sbin:/bin", "HOME=/", "TERM=linux", 0};
    (void)call6(SYS_EXECVE,PTR(argv[0]),PTR(argv),PTR(env),0,0,0);
    emit("SPYDER_ROOT:EXEC_FAIL\n"); hold();
}

__attribute__((noreturn, used)) void spyder_early_main(void) {
    if (call6(SYS_GETPID, 0, 0, 0, 0, 0, 0) != 1) {
        emit("SPYDER_EARLY:REFUSED_NOT_PID1\n");
        (void)call6(SYS_EXIT, 2, 0, 0, 0, 0, 0);
        __builtin_unreachable();
    }
    emit("SPYDER_EARLY:BEGIN v022\n");
    const word ro = MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC;
    const word rw_api = MS_NOSUID | MS_NODEV | MS_NOEXEC;
    int proc = mount_fs("proc", "/proc", rw_api);
    int sys = mount_fs("sysfs", "/sys", rw_api);
    int dev = mount_fs("devtmpfs", "/dev", MS_NOSUID | MS_NOEXEC);
    if (dev) tty_fd = call6(SYS_OPENAT, AT_FDCWD, PTR("/dev/tty0"), 1, 0, 0, 0);
    if (dev) kmsg_fd = call6(SYS_OPENAT, AT_FDCWD, PTR("/dev/kmsg"), 1, 0, 0, 0);
    emit("SPYDER022:PID1_ALIVE\n");
    if (kmsg_fd >= 0) emit("SPYDER_DIAG:KMSG_READY\n");
    else emit("SPYDER_DIAG:KMSG_UNAVAILABLE\n");
    /* Read-only pstore mount; never unlink or export raw records. */
    if (sys && mount_fs("pstore", "/sys/fs/pstore", ro)) {
        emit("SPYDER_DIAG:PSTORE_MOUNTED\n");
        stage("SPYDER_DIAG:PSTORE_RECORDS_PRESENT\n", "SPYDER_DIAG:PSTORE_RECORDS_UNOBSERVED\n", class_has_entries("/sys/fs/pstore"));
    } else emit("SPYDER_DIAG:PSTORE_UNAVAILABLE\n");
    int a = stage("SPYDER_EARLY:PROC_OK\n", "SPYDER_EARLY:PROC_FAIL\n", proc && readable("/proc/meminfo"));
    int b = stage("SPYDER_EARLY:SYS_OK\n", "SPYDER_EARLY:SYS_FAIL\n", sys && readable("/sys/devices/system/cpu/online"));
    int c = stage("SPYDER_EARLY:DEV_OK\n", "SPYDER_EARLY:DEV_FAIL\n", dev && readable("/dev/zero"));
    /* Class presence is not a driver functional test. Never open device nodes. */
    if (b) {
        stage("SPYDER_HW:BLOCK_PRESENT\n", "SPYDER_HW:BLOCK_UNOBSERVED\n", class_has_entries("/sys/class/block"));
        stage("SPYDER_HW:DRM_PRESENT\n", "SPYDER_HW:DRM_UNOBSERVED\n", class_has_entries("/sys/class/drm"));
        stage("SPYDER_HW:INPUT_PRESENT\n", "SPYDER_HW:INPUT_UNOBSERVED\n", class_has_entries("/sys/class/input"));
        stage("SPYDER_HW:POWER_PRESENT\n", "SPYDER_HW:POWER_UNOBSERVED\n", class_has_entries("/sys/class/power_supply"));
        stage("SPYDER_HW:THERMAL_PRESENT\n", "SPYDER_HW:THERMAL_UNOBSERVED\n", class_has_entries("/sys/class/thermal"));
        stage("SPYDER_HW:USB_PRESENT\n", "SPYDER_HW:USB_UNOBSERVED\n", class_has_entries("/sys/bus/usb/devices"));
        stage("SPYDER_HW:NET_PRESENT\n", "SPYDER_HW:NET_UNOBSERVED\n", class_has_entries("/sys/class/net"));
    }
    /* Only the exact configured SYSTEM is eligible for the developer mount. */
    emit(a && b && c ? "SPYDER_EARLY:PASS\n" : "SPYDER_EARLY:FAIL\n");
    if (a && b && c) root_bridge();
    emit("SPYDER_EARLY:HOLD\n");
    hold();
}
