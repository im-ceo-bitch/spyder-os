include!(concat!(env!("OUT_DIR"),"/font_metrics.rs"));
pub const WIDTH:i32=1024;
pub const HEIGHT:i32=448;
pub const ALPHA:&[u8]=include_bytes!(concat!(env!("OUT_DIR"),"/font.alpha"));
fn index(c:char)->usize { CHARS.chars().position(|x|x==c).unwrap_or(31) }
pub fn width(text:&str,size:f32)->f32 {text.chars().take(120).map(|c|ADV[index(c)]*size/48.0).sum()}
pub fn vertices(text:&str,x:f32,y:f32,size:f32,out:&mut Vec<f32>){
    out.clear(); let scale=size/48.0; let mut pen=x;
    for c in text.chars().take(120){
        let i=index(c); let a=pen-5.0*scale; let b=y-7.0*scale; let d=64.0*scale;
        let u=(i%16) as f32*64.0/WIDTH as f32;let v=(i/16) as f32*64.0/HEIGHT as f32;
        let u2=u+64.0/WIDTH as f32;let v2=v+64.0/HEIGHT as f32;
        out.extend_from_slice(&[a,b,u,v,a+d,b,u2,v,a+d,b+d,u2,v2,a,b,u,v,a+d,b+d,u2,v2,a,b+d,u,v2]);
        pen+=ADV[i]*scale;
    }
}
#[cfg(test)]mod tests{use super::*;#[test]fn atlas_and_layout(){assert_eq!(ALPHA.len(),(WIDTH*HEIGHT) as usize);assert!(width("Wi-Fi",20.0)>0.0);let mut v=vec![];vertices("Ab",0.0,0.0,20.0,&mut v);assert_eq!(v.len(),48);assert!(v.iter().all(|x|x.is_finite()));}}
