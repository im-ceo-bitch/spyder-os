precision mediump float;
uniform vec4 u_color;
uniform sampler2D u_tex;
varying mediump vec2 v_uv;
void main(){gl_FragColor=vec4(u_color.rgb,u_color.a*texture2D(u_tex,v_uv).a);}
