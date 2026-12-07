//! Bounded separable box blur of the base scene, not the already-composited overlays.
pub fn blur(src:&[[u8;4]],w:usize,h:usize)->Vec<[u8;4]>{
    assert!(w>0&&h>0&&w<=360&&h<=720&&src.len()==w*h);
    let (bw,bh)=((w+3)/4,(h+3)/4);
    let mut small=vec![[0;4];bw*bh];
    for y in 0..bh{for x in 0..bw{let mut s=[0u32;3];let mut n=0;
        for yy in y*4..((y+1)*4).min(h){for xx in x*4..((x+1)*4).min(w){for c in 0..3{s[c]+=src[yy*w+xx][c] as u32;}n+=1;}}
        small[y*bw+x]=[(s[0]/n) as u8,(s[1]/n) as u8,(s[2]/n) as u8,255];
    }}
    fn pass(src:&[[u8;4]],w:usize,h:usize,horizontal:bool)->Vec<[u8;4]>{let mut out=vec![[0;4];w*h];
        for y in 0..h{for x in 0..w{let mut s=[0u32;3];for d in -3isize..=3{let xx=if horizontal{(x as isize+d).clamp(0,w as isize-1) as usize}else{x};let yy=if horizontal{y}else{(y as isize+d).clamp(0,h as isize-1) as usize};for c in 0..3{s[c]+=src[yy*w+xx][c] as u32;}}out[y*w+x]=[(s[0]/7) as u8,(s[1]/7) as u8,(s[2]/7) as u8,255];}}out}
    pass(&pass(&small,bw,bh,true),bw,bh,false)
}
pub fn pixel(src:&[[u8;4]],w:usize,x:usize,y:usize)->[u8;4]{src[(y/4)*((w+3)/4)+x/4]}
#[cfg(test)]mod tests{use super::*;
 #[test]fn constant(){let a=vec![[21,37,99,255];15];assert_eq!(blur(&a,3,5),vec![[21,37,99,255];2]);}
 #[test]fn softens_edge(){let mut a=vec![[0,0,0,255];32*8];for y in 0..8{for x in 16..32{a[y*32+x]=[255;4];}}let b=blur(&a,32,8);let v=pixel(&b,32,15,3)[0];assert!(v>0&&v<255);assert!(pixel(&b,32,0,0)[0]<v);}
}
