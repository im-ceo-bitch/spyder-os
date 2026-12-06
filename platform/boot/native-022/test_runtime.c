#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <setjmp.h>
#define SPYDER_HOST_TEST
#include "init.c"
static jmp_buf finish;
static int fault, seq, ro_seen, marker_seen, rw_seen, switched, run_seen, tmp_seen, vartmp_seen, probes, oom_seen, executed;
static const char *content;
static long call6(long nr,word a,word b,word c,word d,word e,word f) {
    (void)e;(void)f;
    const char *x=(const char*)a,*y=(const char*)b,*z=(const char*)c;
    switch(nr){
    case SYS_OPENAT:
        if(!strcmp(y,"/proc/cmdline")) {content=fault==1?"spyder.root=/dev/sda19":"spyder.root=/dev/sda18";return 5;}
        if(!strcmp(y,"/newroot/etc/spyder-rootfs-id")) {content=fault==2?"ANDROID":"SPYDER_FOUNDATION_ROOTFS_V1\n";marker_seen++;return 5;}
        if(!strcmp(y,"/proc/self/oom_score_adj")){assert(switched&&c==1);oom_seen++;return fault==6?-30:5;}
        assert(0);break;
    case SYS_READ: assert(a==5);memcpy((void*)b,content,strlen(content));return strlen(content);
    case SYS_CLOSE: return 0;
    case SYS_WRITE:return c;
    case SYS_MOUNT:
        if(d==(MS_REC|MS_PRIVATE))return 0;
        if(d==MS_MOVE){if(!strcmp(x,"/newroot")){assert(rw_seen);seq=1;}return 0;}
        if(!strcmp(z,"ext4")){
            assert(!strcmp(x,"/dev/sda18")&&!strcmp(y,"/newroot"));
            if(d&MS_RDONLY){ro_seen++;return 0;}
            assert(ro_seen&&marker_seen==1);rw_seen++;return fault==3?-30:0;
        }
        assert(switched&&!strcmp(z,"tmpfs")&&!(d&MS_RDONLY));
        if(!strcmp(y,"/run")){run_seen++;return fault==7?-30:0;}
        if(!strcmp(y,"/tmp")){tmp_seen++;return 0;}
        if(!strcmp(y,"/var/tmp")){vartmp_seen++;return 0;}
        assert(0);break;
    case SYS_UMOUNT2:assert(!strcmp(x,"/newroot"));return 0;
    case SYS_CHDIR:return 0;
    case SYS_CHROOT:assert(seq);switched=1;return 0;
    case SYS_STATFS:{assert(switched);struct fs_info *st=(void*)b;memset(st,0,sizeof(*st));
        st->type=!strcmp(x,"/")?EXT4_MAGIC:!strcmp(x,"/proc")?PROC_MAGIC:!strcmp(x,"/sys")?SYSFS_MAGIC:TMPFS_MAGIC;
        if((fault==4&&!strcmp(x,"/"))||(fault==5&&!strcmp(x,"/proc"))||(fault==8&&!strcmp(x,"/run")))st->flags=1;return 0;}
    case SYS_MKDIRAT:if(!strcmp(y,"/newroot"))return 0;assert(switched);probes++;return fault==9&&!strcmp(y,"/run/.spyder022-probe")?-30:0;
    case SYS_UNLINKAT:assert(switched&&c==AT_REMOVEDIR);return 0;
    case SYS_EXECVE:assert(!strcmp(x,"/sbin/init")&&marker_seen==2&&switched&&run_seen&&tmp_seen&&vartmp_seen&&oom_seen&&probes==4);executed=1;longjmp(finish,1);
    case SYS_NANOSLEEP:longjmp(finish,2);
    default:assert(0);
    }
    return -1;
}
int main(void){for(fault=0;fault<=9;fault++){
    seq=ro_seen=marker_seen=rw_seen=switched=run_seen=tmp_seen=vartmp_seen=probes=oom_seen=executed=0;
    if(!setjmp(finish))root_bridge();
    assert(executed==(fault==0));if(fault==1)assert(!ro_seen&&!rw_seen);if(fault==2)assert(ro_seen&&!rw_seen);
    printf("PASS scenario %d\n",fault);
}return 0;}
