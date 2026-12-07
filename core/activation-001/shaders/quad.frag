#ifdef GL_ES
precision mediump float;
#endif
varying mediump vec2 v_local;
varying mediump vec2 v_screen;
uniform int u_mode;
uniform vec4 u_color;
uniform vec2 u_size;
uniform float u_radius;
uniform sampler2D u_tex;
uniform vec2 u_step;
uniform vec2 u_tilt;
uniform int u_wall;
float coverage(){
    if(u_radius<=0.0)return 1.0;
    float r=min(u_radius,min(u_size.x,u_size.y)*0.5);
    vec2 q=abs((v_local-0.5)*u_size)-(u_size*0.5-r);
    float d=length(max(q,0.0))+min(max(q.x,q.y),0.0)-r;
    return 1.0-smoothstep(-0.6,0.6,d);
}
vec3 wallpaper(vec2 p){
    vec2 a=p-vec2(0.83,0.62)-u_tilt*0.025;
    vec2 b=p-vec2(0.19,0.96)-u_tilt*0.065;
    a.y*=1.5;b.y*=1.5;
    float orb=1.0-smoothstep(0.14,0.59,length(a));
    float front=1.0-smoothstep(0.23,0.63,length(b));
    float ring=pow(0.5+0.5*cos(length(a)*75.0),12.0)*orb*0.10;
    vec3 dark=vec3(0.025,0.029,0.042);
    vec3 mid=vec3(0.25,0.29,0.36);
    vec3 fg=vec3(0.12,0.14,0.19);
    if(u_wall==1){dark=vec3(0.24,0.26,0.31);mid=vec3(0.52,0.56,0.65);fg=vec3(0.29,0.34,0.44);}
    if(u_wall==2){dark=vec3(0.045,0.015,0.026);mid=vec3(0.52,0.10,0.20);fg=vec3(0.17,0.055,0.11);}
    return mix(mix(dark,mid,orb)+ring*mid,fg,front);
}
void main(){
    vec2 uv=vec2(v_screen.x,1.0-v_screen.y);
    if(u_mode==3){gl_FragColor=texture2D(u_tex,uv);return;}
    if(u_mode==4){
        // Normalized, separable nine-tap Gaussian; clamp-to-edge set on texture.
        vec4 c=texture2D(u_tex,uv)*0.227027;
        c+=(texture2D(u_tex,uv+u_step*1.0)+texture2D(u_tex,uv-u_step*1.0))*0.1945946;
        c+=(texture2D(u_tex,uv+u_step*2.0)+texture2D(u_tex,uv-u_step*2.0))*0.1216216;
        c+=(texture2D(u_tex,uv+u_step*3.0)+texture2D(u_tex,uv-u_step*3.0))*0.054054;
        c+=(texture2D(u_tex,uv+u_step*4.0)+texture2D(u_tex,uv-u_step*4.0))*0.016216;
        gl_FragColor=c;return;
    }
    float cov=coverage();
    if(u_mode==2){gl_FragColor=vec4(wallpaper(v_local),cov);return;}
    if(u_mode==1){vec3 bg=texture2D(u_tex,uv).rgb;gl_FragColor=vec4(mix(bg,u_color.rgb,u_color.a),cov);return;}
    gl_FragColor=vec4(u_color.rgb,u_color.a*cov);
}
