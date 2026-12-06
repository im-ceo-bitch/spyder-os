#include <SDL2/SDL.h>
#include <stddef.h>
_Static_assert(sizeof(SDL_Event)==56,"event size");
_Static_assert(_Alignof(SDL_Event)<=8,"event alignment");
_Static_assert(offsetof(SDL_MouseMotionEvent,x)==20 && offsetof(SDL_MouseMotionEvent,y)==24 && offsetof(SDL_MouseMotionEvent,which)==12,"motion layout");
_Static_assert(offsetof(SDL_MouseButtonEvent,x)==20 && offsetof(SDL_MouseButtonEvent,y)==24 && offsetof(SDL_MouseButtonEvent,button)==16 && offsetof(SDL_MouseButtonEvent,which)==12,"button layout");
_Static_assert(offsetof(SDL_TouchFingerEvent,fingerId)==16 && offsetof(SDL_TouchFingerEvent,x)==24 && offsetof(SDL_TouchFingerEvent,y)==28,"touch layout");
_Static_assert(offsetof(SDL_KeyboardEvent,keysym)+offsetof(SDL_Keysym,sym)==20,"key layout");
_Static_assert(offsetof(SDL_WindowEvent,event)==12,"window layout");
_Static_assert(SDL_FINGERDOWN==0x700 && SDL_FINGERUP==0x701 && SDL_FINGERMOTION==0x702,"touch event IDs");
int main(void){return 0;}
