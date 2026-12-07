attribute vec2 a_pos;
attribute vec2 a_uv;
uniform vec2 u_view;
varying mediump vec2 v_uv;
void main(){v_uv=a_uv;gl_Position=vec4(a_pos.x/u_view.x*2.0-1.0,1.0-a_pos.y/u_view.y*2.0,0.0,1.0);}
