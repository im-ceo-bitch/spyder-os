attribute vec2 a_pos;
uniform vec2 u_view;
void main(){gl_Position=vec4(a_pos.x/u_view.x*2.0-1.0,1.0-a_pos.y/u_view.y*2.0,0.0,1.0);}
