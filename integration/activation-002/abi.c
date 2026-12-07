#include <linux/input.h>
#include <linux/fb.h>
#include <stddef.h>
_Static_assert(sizeof(struct input_event)==24,"64-bit evdev ABI");
_Static_assert(offsetof(struct input_event,type)==16,"evdev type");
_Static_assert(offsetof(struct input_event,code)==18,"evdev code");
_Static_assert(offsetof(struct input_event,value)==20,"evdev value");
_Static_assert(EVIOCGABS(ABS_MT_POSITION_X)==0x80184575UL,"EVIOCGABS X");
_Static_assert(sizeof(struct fb_var_screeninfo)==160,"fb var ABI");
_Static_assert(sizeof(struct fb_fix_screeninfo)==80,"fb fix ABI");
_Static_assert(offsetof(struct fb_fix_screeninfo,line_length)==48,"fb stride");
_Static_assert(offsetof(struct fb_fix_screeninfo,smem_len)==24,"fb memory");
_Static_assert(offsetof(struct fb_fix_screeninfo,type)==28,"fb type");
_Static_assert(offsetof(struct fb_fix_screeninfo,visual)==36,"fb visual");
_Static_assert(KEY_POWER==116 && KEY_VOLUMEUP==115 && KEY_VOLUMEDOWN==114 && KEY_CAMERA==212,"starlte keys");
int main(void){return 0;}
