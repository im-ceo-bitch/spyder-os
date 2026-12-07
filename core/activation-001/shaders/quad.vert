attribute vec2 a_pos;
uniform vec4 u_rect;
uniform vec2 u_view;
varying mediump vec2 v_local;
varying mediump vec2 v_screen;
void main(){
    v_local=a_pos;
    v_screen=(u_rect.xy+a_pos*u_rect.zw)/u_view;
    gl_Position=vec4(v_screen.x*2.0-1.0,1.0-v_screen.y*2.0,0.0,1.0);
}
