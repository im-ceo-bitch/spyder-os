#!/usr/bin/env python3
"""Independent OpenGL shader/readback test; does not compile or run the Rust backend."""
import ctypes as C
import ctypes.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sdl = C.CDLL(ctypes.util.find_library('SDL2-2.0') or 'libSDL2-2.0.so.0')
gl = C.CDLL(ctypes.util.find_library('GL') or 'libGL.so.1')
I, U, F, P, S = C.c_int, C.c_uint, C.c_float, C.c_void_p, C.c_char_p

def bind(lib, name, restype, *args):
    fn = getattr(lib, name)
    fn.restype, fn.argtypes = restype, args
    return fn

def g(name, restype, *args):
    return bind(gl, 'gl'+name, restype, *args)

init = bind(sdl,'SDL_Init',I,U)
attribute = bind(sdl,'SDL_GL_SetAttribute',I,I,I)
window = bind(sdl,'SDL_CreateWindow',P,S,I,I,I,I,U)
context = bind(sdl,'SDL_GL_CreateContext',P,P)
error = bind(sdl,'SDL_GetError',S)
destroy = bind(sdl,'SDL_DestroyWindow',None,P)
delctx = bind(sdl,'SDL_GL_DeleteContext',None,P)
quit_sdl = bind(sdl,'SDL_Quit',None)
create_shader = g('CreateShader',U,U)
source = g('ShaderSource',None,U,I,C.POINTER(S),C.POINTER(I))
compile_shader = g('CompileShader',None,U)
shader_iv = g('GetShaderiv',None,U,U,C.POINTER(I))
shader_log = g('GetShaderInfoLog',None,U,I,C.POINTER(I),P)
create_program = g('CreateProgram',U)
attach = g('AttachShader',None,U,U)
attr = g('BindAttribLocation',None,U,U,S)
link = g('LinkProgram',None,U)
program_iv = g('GetProgramiv',None,U,U,C.POINTER(I))
program_log = g('GetProgramInfoLog',None,U,I,C.POINTER(I),P)
use = g('UseProgram',None,U)
loc = g('GetUniformLocation',I,U,S)
u1i = g('Uniform1i',None,I,I)
u1f = g('Uniform1f',None,I,F)
u2 = g('Uniform2f',None,I,F,F)
u4 = g('Uniform4f',None,I,F,F,F,F)
texgen = g('GenTextures',None,I,C.POINTER(U))
texbind = g('BindTexture',None,U,U)
texparam = g('TexParameteri',None,U,U,I)
teximage = g('TexImage2D',None,U,I,I,I,I,I,U,U,P)
fbgen = g('GenFramebuffers',None,I,C.POINTER(U))
fbbind = g('BindFramebuffer',None,U,U)
fbtex = g('FramebufferTexture2D',None,U,U,U,U,I)
fbstatus = g('CheckFramebufferStatus',U,U)
viewport = g('Viewport',None,I,I,I,I)
clearcolor = g('ClearColor',None,F,F,F,F)
clear = g('Clear',None,U)
vertex = g('VertexAttribPointer',None,U,I,U,C.c_ubyte,I,P)
enable_array = g('EnableVertexAttribArray',None,U)
disable_array = g('DisableVertexAttribArray',None,U)
draw = g('DrawArrays',None,U,I,I)
read = g('ReadPixels',None,I,I,I,I,U,U,P)
geterr = g('GetError',U)
getstr = g('GetString',S,U)
disable = g('Disable',None,U)
TEX, FB, RGBA, BYTE = 0x0DE1, 0x8D40, 0x1908, 0x1401
W,H = 360,720
QUAD = (F*8)(0,0,1,0,0,1,1,1)

def shader(kind, filename):
    s=create_shader(kind)
    code=S(b'#version 120\n'+(ROOT/'shaders'/filename).read_bytes())
    source(s,1,C.byref(code),None);compile_shader(s)
    ok=I();shader_iv(s,0x8B81,C.byref(ok))
    if not ok.value:
        buf=C.create_string_buffer(4096);shader_log(s,len(buf),None,buf)
        raise RuntimeError(filename+': '+buf.value.decode())
    return s

def program(stem):
    p=create_program()
    attach(p,shader(0x8B31,stem+'.vert'));attach(p,shader(0x8B30,stem+'.frag'))
    attr(p,0,b'a_pos');link(p)
    ok=I();program_iv(p,0x8B82,C.byref(ok))
    if not ok.value:
        buf=C.create_string_buffer(4096);program_log(p,len(buf),None,buf)
        raise RuntimeError(buf.value.decode())
    return p

def target(w,h):
    tex,fb=U(),U();texgen(1,C.byref(tex));texbind(TEX,tex)
    for k,v in [(0x2801,0x2601),(0x2800,0x2601),(0x2802,0x812F),(0x2803,0x812F)]:texparam(TEX,k,v)
    teximage(TEX,0,RGBA,w,h,0,RGBA,BYTE,None)
    fbgen(1,C.byref(fb));fbbind(FB,fb);fbtex(FB,0x8CE0,TEX,tex,0)
    assert fbstatus(FB)==0x8CD5, 'incomplete framebuffer'
    fbbind(FB,0);texbind(TEX,0)
    return tex.value,fb.value,w,h

def begin(t):
    _,fb,w,h=t;fbbind(FB,fb);viewport(0,0,w,h);clearcolor(0,0,0,1);clear(0x4000);disable(0x0BE2)

def quad(p,mode,rect=(0,0,W,H),color=(1,1,1,1),tex=0,step=(0,0),tilt=(0,0),wall=0,radius=0):
    use(p)
    l=lambda name:loc(p,name.encode())
    u2(l('u_view'),W,H);u4(l('u_rect'),*rect);u2(l('u_size'),*rect[2:]);u1f(l('u_radius'),radius);u4(l('u_color'),*color)
    u1i(l('u_mode'),mode);u1i(l('u_tex'),0);u2(l('u_step'),*step);u2(l('u_tilt'),*tilt);u1i(l('u_wall'),wall)
    texbind(TEX,tex);enable_array(0);vertex(0,2,0x1406,0,0,QUAD);draw(5,0,4);disable_array(0);texbind(TEX,0)

def pixel(x,y):
    pix=(C.c_ubyte*4)();read(x,H-1-y,1,1,RGBA,BYTE,pix);return list(pix)

def main():
    if init(0x20):raise RuntimeError(error())
    win=ctx=None
    try:
        for a,v in [(17,2),(18,1),(5,1),(6,0),(7,0)]:assert attribute(a,v)==0,error()
        win=window(b'Spyder shader verification',0,0,W,H,2|8);assert win,error()
        ctx=context(win);assert ctx,error()
        p=program('quad');program('text')
        a=target(W,H);b=target(W//4,H//4);c=target(W//4,H//4);out=(0,0,W,H)
        begin(a);quad(p,0,(0,0,W//2,H),(0,0,0,1));quad(p,0,(W//2,0,W//2,H),(1,1,1,1))
        begin(b);quad(p,4,tex=a[0],step=(4/W,0))
        begin(c);quad(p,4,tex=b[0],step=(0,4/H))
        begin(out);quad(p,3,tex=a[0]);quad(p,1,(100,200,160,320),(0,0,0,0),tex=c[0])
        outside=pixel(176,100)[0];inside=pixel(176,360)[0]
        assert outside<5 and 10<inside<245,(outside,inside)
        begin(out);quad(p,2,wall=2);before=pixel(260,400)
        begin(out);quad(p,2,wall=2,tilt=(1,1));after=pixel(260,400)
        assert before!=after,(before,after)
        assert geterr()==0
        print(json.dumps({'shader_programs_linked':2,'blur_outside':outside,'blur_inside':inside,'parallax_before':before,'parallax_after':after,'renderer':getstr(0x1F01).decode(),'version':getstr(0x1F02).decode(),'physical_verified':False,'rust_executable_tested':False},indent=2))
    finally:
        if ctx:delctx(ctx)
        if win:destroy(win)
        quit_sdl()
if __name__=='__main__':main()
