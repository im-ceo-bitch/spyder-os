#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "root_arg.h"
static void test(const char *cmd, int expect, const char *path) {
    char buf[512], out[64] = {0};
    assert(strlen(cmd) < sizeof buf);
    strcpy(buf, cmd);
    assert(parse_root_arg(buf,out,sizeof out) == expect);
    if (expect == 1) assert(same(out,path));
}
int main(void) {
    test("console=tty0", 0, "");
    test("spyder.root=/dev/mmcblk0p1", 1, "/dev/mmcblk0p1");
    test("quiet spyder.root=/dev/sda12 panic=0\n",1,"/dev/sda12");
    test("spyder.root=/dev/mmcblk12p123",1,"/dev/mmcblk12p123");
    test("spyder.root=/dev/sda",-1,"");
    test("spyder.root=/dev/sda0",-1,"");
    test("spyder.root=/dev/sdaa1",-1,"");
    test("spyder.root=/dev/mmcblk0",-1,"");
    test("spyder.root=/dev/mmcblk0p0",-1,"");
    test("spyder.root=/dev/../dev/sda1",-1,"");
    test("spyder.root=/dev/sda1;reboot",-1,"");
    test("spyder.root=/dev/sda1 spyder.root=/dev/sdb1",-1,"");
    test("spyder.root=",-1,"");
    test("xspyder.root=/dev/sda1",0,"");
    puts("14 parser cases passed");
}
